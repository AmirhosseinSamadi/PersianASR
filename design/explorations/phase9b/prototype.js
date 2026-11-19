/* Isolated design fixture. No APIs, storage, production scripts or real transcripts. */
(() => {
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const audio = $('#demo-audio'), rows = $$('.segment'), editors = $$('.editor');
  const duration = 144;
  const stamp = value => {
    const seconds = Math.max(0, Math.floor(value || 0));
    return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
  };
  const fa = n => n.toLocaleString('fa-IR');
  let selected = 0, editing = false, timer;
  function notify(message) { $('.toast').textContent = message; clearTimeout(timer); timer = setTimeout(() => $('.toast').textContent = '', 5000); }
  function resize(editor) { editor.style.height = 'auto'; editor.style.height = `${editor.scrollHeight + 2}px`; }
  function select(index) {
    selected = index;
    rows.forEach((row, i) => {
      row.classList.toggle('selected', i === index);
      row.querySelector('.select-segment').setAttribute('aria-pressed', String(i === index));
      const note = row.querySelector('.selection-note');
      if (note) note.textContent = i === index ? 'انتخاب‌شده' : 'متن قابل ویرایش';
    });
    $$('.selected-number').forEach(el => el.textContent = fa(index + 1));
  }
  rows.forEach((row, i) => {
    const button = row.querySelector('.select-segment'), editor = row.querySelector('.editor');
    button.addEventListener('click', () => { select(i); audio.currentTime = i * 24; update(); });
    button.addEventListener('keydown', event => {
      if (!['ArrowUp', 'ArrowDown', 'Home', 'End'].includes(event.key)) return;
      event.preventDefault();
      const visible = rows.map((r, index) => r.hidden ? -1 : index).filter(index => index >= 0);
      const next = event.key === 'Home' ? visible[0] : event.key === 'End' ? visible.at(-1) : visible[Math.max(0, Math.min(visible.length - 1, visible.indexOf(i) + (event.key === 'ArrowDown' ? 1 : -1)))];
      select(next); rows[next].querySelector('.select-segment').focus();
    });
    editor.addEventListener('focus', () => { editing = true; select(i); });
    editor.addEventListener('blur', () => { editing = false; filter(); });
    editor.addEventListener('input', () => { resize(editor); dirty(); filter(); });
    editor.addEventListener('compositionstart', () => editor.dataset.composing = 'true');
    editor.addEventListener('compositionend', () => { delete editor.dataset.composing; dirty(); filter(); });
    resize(editor);
  });
  function dirty() {
    $('.save').textContent = 'ویرایش موقت · با بستن صفحه از بین می‌رود';
    $('.save').classList.add('dirty');
  }
  $('.session-title').addEventListener('input', dirty);
  const fold = text => text.normalize('NFKC').replace(/ي/g, 'ی').replace(/ك/g, 'ک').toLocaleLowerCase();
  function filter() {
    const query = fold($('#search').value.trim());
    let visible = 0;
    rows.forEach(row => {
      const editor = row.querySelector('.editor');
      row.hidden = !!query && !fold(editor.value).includes(query) && editor !== document.activeElement && !editor.dataset.composing;
      if (!row.hidden) visible++;
    });
    $('.count').textContent = query ? `${fa(visible)} از ${fa(rows.length)} بخش` : `${fa(rows.length)} بخش · زمان تقریبی`;
    $('#search-feedback').textContent = `${fa(visible)} بخش در دسترس است.`;
    $('.no-results').hidden = visible > 0;
  }
  $('#search').addEventListener('input', filter);
  function update() {
    const t = audio.currentTime || 0;
    $$('.clock-current').forEach(el => el.textContent = stamp(t));
    $$('.seek').forEach(el => { el.value = t; el.setAttribute('aria-valuetext', `${stamp(t)} از 02:24`); });
    $$('.playhead').forEach(el => el.style.left = `${t / duration * 100}%`);
    $$('.play').forEach(button => { button.textContent = audio.paused ? '▶ پخش' : 'Ⅱ مکث'; button.setAttribute('aria-label', audio.paused ? 'پخش صدای آزمایشی' : 'مکث صدای آزمایشی'); });
    rows.forEach((row, i) => {
      const active = !audio.paused && i * 24 <= t && t < (i + 1) * 24;
      row.classList.toggle('playing', active);
      if (active) row.setAttribute('aria-current', 'true'); else row.removeAttribute('aria-current');
    });
    if (!audio.paused && !editing) select(Math.min(5, Math.floor(t / 24)));
  }
  async function play() {
    if (!audio.paused) audio.pause();
    else try { await audio.play(); } catch { notify('پخش ممکن نشد. فایل tone.wav را از پوشهٔ نمونه بررسی کنید.'); }
    update();
  }
  $$('.play').forEach(button => button.addEventListener('click', play));
  $$('.seek').forEach(input => input.addEventListener('input', () => { audio.currentTime = Number(input.value); update(); }));
  $$('.back').forEach(button => button.addEventListener('click', () => { audio.currentTime = Math.max(0, audio.currentTime - 5); update(); }));
  $$('.forward').forEach(button => button.addEventListener('click', () => { audio.currentTime = Math.min(duration, audio.currentTime + 5); update(); }));
  $$('.rate').forEach(select => select.addEventListener('change', () => { audio.playbackRate = Number(select.value); }));
  ['timeupdate', 'play', 'pause', 'ended', 'loadedmetadata', 'seeked'].forEach(name => audio.addEventListener(name, update));
  $('#transcript').addEventListener('keydown', event => { if (event.ctrlKey && event.key === 'Enter') { event.preventDefault(); play(); } });
  function text() { return editors.map(editor => editor.value).join('\n\n'); }
  let returnFocus;
  function open(id, trigger) { returnFocus = trigger; $(id).showModal(); }
  $$('[data-dialog]').forEach(button => button.addEventListener('click', () => open(button.dataset.dialog, button)));
  $$('dialog').forEach(dialog => {
    dialog.querySelector('.close').addEventListener('click', () => dialog.close());
    dialog.addEventListener('close', () => returnFocus?.focus());
  });
  $('#copy').addEventListener('click', async event => {
    try { await navigator.clipboard.writeText(text()); notify('متن نمونه کپی شد.'); }
    catch { $('#copy-fallback').value = text(); open('#copy-dialog', event.currentTarget); $('#copy-fallback').focus(); $('#copy-fallback').select(); }
  });
  $$('[data-download]').forEach(button => button.addEventListener('click', () => {
    const format = button.dataset.download;
    const content = format === 'txt' ? text() : JSON.stringify({fixture:true, title:$('.session-title').value, segments:editors.map((editor,i) => ({start:i*24,end:(i+1)*24,text:editor.value}))}, null, 2);
    const url = URL.createObjectURL(new Blob([content], {type:format === 'txt' ? 'text/plain;charset=utf-8' : 'application/json;charset=utf-8'}));
    const link = document.createElement('a'); link.href = url; link.download = `persianasr-design-sample.${format}`; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000); notify('فایل نمونه آمادهٔ دریافت است؛ ذخیرهٔ جلسه انجام نشده است.');
  }));
  $$('.history-row').forEach(button => button.addEventListener('click', () => {
    $('#history-dialog').close(); notify('این فقط نمای سابقه است؛ جلسهٔ واقعی بارگیری نمی‌شود. ویرایش شما حفظ شد.');
  }));
  let width = window.innerWidth;
  window.addEventListener('resize', () => { if (window.innerWidth !== width) { width = window.innerWidth; editors.forEach(resize); } });
  select(selected); filter(); update();
})();
