/* D-only interaction fixture. No production imports, requests or persistence. */
(() => {
  const $ = selector => document.querySelector(selector);
  const rows = [...document.querySelectorAll('.d-segment')];
  const editors = rows.map(row => row.querySelector('.d-editor'));
  const original = editors.map(editor => editor.value);
  const audio = $('#d-audio'), reader = $('#d-reader');
  const fa = number => number.toLocaleString('fa-IR');
  let selected = 0, dirty = false, mode = 'clean', wholeInitialized = false, toastTimer;
  const composing = new Set();
  const stamp = value => {
    const ticks = Math.max(0, Math.round((value || 0) * 100));
    return `${String(Math.floor(ticks / 6000)).padStart(2, '0')}:${String(Math.floor(ticks / 100) % 60).padStart(2, '0')}${ticks % 100 ? '.' + String(ticks % 100).padStart(2, '0') : ''}`;
  };
  function notify(text) { $('.d-toast').textContent = text; clearTimeout(toastTimer); toastTimer = setTimeout(() => $('.d-toast').textContent = '', 5000); }
  function fit(editor) { editor.style.height = 'auto'; editor.style.height = editor.scrollHeight + 2 + 'px'; }
  function selectedCue(index) {
    selected = index;
    rows.forEach((row, i) => {
      row.classList.toggle('selected', index === i);
      row.querySelector('.d-time').setAttribute('aria-pressed', String(i === index));
      row.querySelector('.d-cue-state').textContent = row.classList.contains('playing') ? '▶ پخش' : i === index ? 'انتخاب‌شده' : '';
    });
    $('#d-selected').textContent = `بخش ${fa(index + 1)} از ${fa(rows.length)}`;
  }
  function showSave() {
    const states = {
      clean: dirty ? ['dirty', 'ویرایش موقت · ذخیره‌سازی غیرفعال'] : ['clean', 'ذخیره‌سازی غیرفعال · نمونهٔ طراحی'],
      offline: ['offline', 'نمونهٔ قطع ارتباط · ذخیره نشد؛ متن حفظ شد'],
      conflict: ['conflict', 'نمونهٔ تعارض · متن محلی حفظ شد'],
      unaligned: ['dirty', 'نمونهٔ ویرایش یکپارچه · هم‌ترازی نامشخص'],
      timing: ['dirty', 'نمونهٔ زمان نامعتبر · متن قابل ویرایش'],
      audio: ['audio', 'نمونهٔ خطای صدا · ویرایش متن در دسترس'],
      recovery: ['offline', 'نمونهٔ بازیابی · متن جلسه ناقص است'],
    };
    const [state, label] = states[mode]; $('#d-save').dataset.state = state; $('#d-save').textContent = label;
  }
  function markDirty() { dirty = true; showSave(); }
  const fold = text => text.normalize('NFKC').replace(/ي/g, 'ی').replace(/ك/g, 'ک').toLocaleLowerCase();
  function filter(explicit = false) {
    const query = fold($('#d-search').value.trim()); let count = 0;
    rows.forEach((row, i) => {
      const pinned = composing.has(i) || (!explicit && editors[i] === document.activeElement);
      row.hidden = !!query && !fold(editors[i].value).includes(query) && !pinned;
      if (!row.hidden) count++;
    });
    $('#d-search-count').textContent = query ? `${fa(count)} از ${fa(rows.length)} بخش` : `${fa(rows.length)} بخش`;
    $('#d-empty').hidden = count > 0 || mode === 'unaligned';
  }
  editors.forEach((editor, i) => {
    fit(editor);
    editor.addEventListener('focus', () => selectedCue(i));
    editor.addEventListener('input', event => { fit(editor); if (!event.isComposing && !composing.has(i)) markDirty(); filter(); });
    editor.addEventListener('blur', () => filter());
    editor.addEventListener('compositionstart', () => composing.add(i));
    editor.addEventListener('compositionend', () => { composing.delete(i); markDirty(); filter(); });
    const time = rows[i].querySelector('.d-time');
    time.addEventListener('click', () => { selectedCue(i); seek(Number(rows[i].dataset.start)); });
    time.addEventListener('keydown', event => {
      if (!['ArrowUp', 'ArrowDown', 'Home', 'End'].includes(event.key)) return;
      event.preventDefault();
      const visible = rows.map((row, n) => !row.hidden && !row.querySelector('.d-time').disabled ? n : -1).filter(n => n >= 0);
      const position = visible.indexOf(i);
      const index = event.key === 'Home' ? visible[0] : event.key === 'End' ? visible.at(-1) : visible[Math.max(0, Math.min(visible.length - 1, position + (event.key === 'ArrowDown' ? 1 : -1)))];
      if (index !== undefined) { selectedCue(index); rows[index].querySelector('.d-time').focus(); }
    });
  });
  $('#d-title').addEventListener('input', markDirty);
  $('#d-whole-text').addEventListener('input', () => { fit($('#d-whole-text')); markDirty(); });
  $('#d-search').addEventListener('input', () => filter(true));
  function seek(time) { audio.currentTime = Math.max(0, Math.min(144, time)); update(); }
  function update() {
    $('#d-clock').textContent = stamp(audio.currentTime);
    $('#d-seek').value = audio.currentTime;
    $('#d-seek').setAttribute('aria-valuetext', `${stamp(audio.currentTime)} از 02:24`);
    $('#d-play').textContent = audio.paused ? '▶ پخش' : 'Ⅱ مکث';
    $('#d-play').setAttribute('aria-label', audio.paused ? 'پخش صدای آزمایشی' : 'مکث صدای آزمایشی');
    rows.forEach((row, i) => {
      const active = mode !== 'timing' || i !== 0;
      const playing = active && !audio.paused && Number(row.dataset.start) <= audio.currentTime && audio.currentTime < Number(row.dataset.end);
      row.classList.toggle('playing', playing);
      if (playing) row.setAttribute('aria-current', 'true'); else row.removeAttribute('aria-current');
    });
    selectedCue(selected);
  }
  async function play() {
    if (mode === 'audio') return;
    if (!audio.paused) audio.pause();
    else try { await audio.play(); } catch { notify('پخش آغاز نشد؛ متن شما حفظ شده است.'); }
    update();
  }
  $('#d-play').addEventListener('click', play);
  $('#d-back').addEventListener('click', () => seek(audio.currentTime - 5));
  $('#d-forward').addEventListener('click', () => seek(audio.currentTime + 5));
  $('#d-seek').addEventListener('input', event => seek(Number(event.target.value)));
  $('#d-rate').addEventListener('change', event => audio.playbackRate = Number(event.target.value));
  ['loadedmetadata', 'timeupdate', 'seeked', 'play', 'pause', 'ended'].forEach(event => audio.addEventListener(event, update));
  reader.addEventListener('keydown', event => { if (event.ctrlKey && event.key === 'Enter') { event.preventDefault(); play(); } });
  const triggers = new WeakMap();
  function open(id, trigger) { triggers.set($('#' + id), trigger); $('#' + id).showModal(); }
  document.querySelectorAll('[data-dialog]').forEach(button => button.addEventListener('click', () => open(button.dataset.dialog, button)));
  document.querySelectorAll('dialog').forEach(dialog => {
    dialog.querySelector('.close').addEventListener('click', () => dialog.close());
    dialog.addEventListener('close', () => triggers.get(dialog)?.focus());
  });
  $('#d-jump-form').addEventListener('submit', event => {
    event.preventDefault();
    const raw = $('#d-jump').value.trim().replace(/[۰-۹٠-٩]/g, char => String(char.charCodeAt(0) >= 1776 ? char.charCodeAt(0) - 1776 : char.charCodeAt(0) - 1632));
    const match = /^(\d{1,3}):([0-5]\d)(?:\.(\d{1,2}))?$/.exec(raw);
    const seconds = match ? Number(match[1]) * 60 + Number(match[2]) + Number('0.' + (match[3] || '0')) : NaN;
    if (!Number.isFinite(seconds) || seconds > 144) { $('#d-jump-error').textContent = 'زمان معتبر بین 00:00 و 02:24 وارد کنید.'; $('#d-jump').setAttribute('aria-invalid', 'true'); return; }
    $('#d-jump-error').textContent = ''; $('#d-jump').removeAttribute('aria-invalid'); seek(seconds); $('#d-time-dialog').close();
    notify(`موقعیت پخش: ${stamp(seconds)} · زمان‌ها ساختگی‌اند.`);
  });
  function currentText() { return mode === 'unaligned' ? $('#d-whole-text').value : editors.map(editor => editor.value).join('\n\n'); }
  async function copy(trigger) {
    try { await navigator.clipboard.writeText(currentText()); notify('متن فعلی نمونه کپی شد.'); }
    catch { $('#d-copy-text').value = currentText(); open('d-copy-dialog', trigger); $('#d-copy-text').focus(); $('#d-copy-text').select(); }
  }
  $('#d-copy').addEventListener('click', event => copy(event.currentTarget));
  function download(format) {
    const content = format === 'txt' ? currentText() : JSON.stringify({fixture:true, mode, title:$('#d-title').value, text:currentText(), segment_texts:editors.map(editor => editor.value), original_intervals:rows.map(row => ({start:Number(row.dataset.start), end:Number(row.dataset.end)}))}, null, 2);
    const url = URL.createObjectURL(new Blob([content], {type:format === 'txt' ? 'text/plain;charset=utf-8' : 'application/json;charset=utf-8'}));
    const link = document.createElement('a'); link.href = url; link.download = `persianasr-design-d.${format}`; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  document.querySelectorAll('[data-download]').forEach(button => button.addEventListener('click', () => download(button.dataset.download)));
  $('#d-rescue').addEventListener('click', () => download('json'));
  document.querySelectorAll('.history-row').forEach(button => button.addEventListener('click', () => { $('#d-history').close(); notify('نمای سابقه متصل نیست؛ متن و عنوان فعلی حفظ شد.'); }));
  const states = {
    offline: ['نمونهٔ ذخیره نشدن', 'ارتباط برقرار نیست؛ متن و عنوان محلی حفظ شده‌اند. پیش از بستن صفحه نسخهٔ خود را دریافت کنید. ذخیره یا اتصال مجدد در این نمونه انجام نمی‌شود.'],
    conflict: ['نمونهٔ تعارض نسخه‌ها', 'نسخهٔ ذخیره‌شده تغییر کرده است؛ متن محلی جایگزین نشده است. می‌توانید نسخهٔ خود را دریافت و نمونهٔ فقط‌خواندنی را بررسی کنید.'],
    unaligned: ['نمونهٔ ویرایش یکپارچه', 'متن فعلی در ویرایشگر یکپارچه حفظ شده است. اتصال آن به زمان‌ها نامشخص است؛ ویرایش بخش‌ها فقط‌خواندنی و زیرنویس غیرفعال است.'],
    timing: ['نمونهٔ زمان نامعتبر', 'دکمهٔ زمان بخش اول غیرفعال است؛ متن آن قابل ویرایش می‌ماند. این نمونه هیچ زمان تازه‌ای برای آن حدس نمی‌زند.'],
    audio: ['نمونهٔ خطای پخش', 'صدای این نمونه در دسترس نیست. متن و عنوان برای ویرایش حفظ شده‌اند. پخش غیرفعال است؛ حالت عادی را از «حالت‌ها» برگردانید.'],
    recovery: ['نمونهٔ بازیابی · متن ناقص', 'در محصول: صوت حفظ‌شده از کامل‌بودن متن جداست. متن تأییدشده حفظ می‌شود؛ تلاش دوباره باید کار جداگانه بسازد. بازیابی، ادامهٔ بی‌وقفه و تغییر خودکار CPU در این نمونه متصل نیستند.'],
  };
  $('#d-saved-text').value = original.join('\n\n');
  $('#d-apply-state').addEventListener('click', () => {
    mode = $('#d-state').value; audio.pause();
    const notice = states[mode]; $('#d-notice').hidden = !notice;
    if (notice) { $('#d-notice-title').textContent = notice[0]; $('#d-notice-text').textContent = notice[1]; }
    $('#d-inspect').hidden = mode !== 'conflict';
    rows.forEach((row, i) => {
      row.querySelector('.d-time').disabled = mode === 'timing' && i === 0;
      row.querySelector('.d-time-note').hidden = !(mode === 'timing' && i === 0);
      editors[i].readOnly = mode === 'unaligned';
    });
    for (const control of document.querySelectorAll('.d-controls button,.d-controls select,#d-seek')) control.disabled = mode === 'audio';
    if (mode === 'unaligned' && !wholeInitialized) { $('#d-whole-text').value = editors.map(editor => editor.value).join('\n\n'); wholeInitialized = true; }
    $('#d-segments').hidden = mode === 'unaligned'; $('#d-whole').hidden = mode !== 'unaligned'; $('#d-search').disabled = mode === 'unaligned';
    if (mode === 'unaligned') fit($('#d-whole-text'));
    showSave(); filter(); update(); $('#d-states').close(); reader.scrollTop = 0;
  });
  let lastWidth = innerWidth;
  function visualViewportSize() {
    const visual = window.visualViewport;
    // Follow the visible viewport when the software keyboard resizes/pans it.
    // Leave pinch zoom under browser control.
    if (visual && Math.abs(visual.scale - 1) < .05) {
      document.documentElement.style.setProperty('--d-visual-height', visual.height + 'px');
      document.documentElement.style.setProperty('--d-visual-top', visual.offsetTop + 'px');
    } else {
      document.documentElement.style.removeProperty('--d-visual-height');
      document.documentElement.style.removeProperty('--d-visual-top');
    }
    if (innerWidth !== lastWidth) { editors.forEach(fit); if (wholeInitialized) fit($('#d-whole-text')); lastWidth = innerWidth; }
  }
  window.addEventListener('resize', visualViewportSize);
  window.visualViewport?.addEventListener('resize', visualViewportSize);
  window.visualViewport?.addEventListener('scroll', visualViewportSize);
  visualViewportSize(); selectedCue(0); showSave(); filter(); update();
})();
