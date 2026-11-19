/* Saved-session segment editor. Original results/timestamps are never mutated. */
(() => {
  const compact = text => String(text ?? '').replace(/\s/gu, '');
  const fold = text => String(text ?? '').normalize('NFKC').replace(/ي/gu, 'ی').replace(/ك/gu, 'ک').toLocaleLowerCase();
  function timing(result) {
    const segments = result.segments || [], duration = result.audio?.duration_seconds;
    const uncertain = (result.warnings || []).some(w => /segment alignment|(?:(?:uncertain|invalid|missing|incomplete).*(?:timing|timestamp))|(?:(?:timing|timestamp).*(?:uncertain|invalid|missing|incomplete))/iu.test(w));
    const issues = segments.map(s => {
      if (!Number.isFinite(s.start) || !Number.isFinite(s.end) || !Number.isFinite(duration)) return 'زمان‌بندی موجود نیست';
      if (s.start < 0 || s.end > duration || s.end <= s.start || Math.floor(s.end * 1000 + .5) <= Math.floor(s.start * 1000 + .5)) return 'بازهٔ زمانی نامعتبر یا بدون مدت';
      return uncertain ? 'زمان‌بندی نامطمئن' : null;
    });
    // Flag both participants; never pick an arbitrary active row in an overlap.
    let lastEnd=-Infinity,lastIndex=-1;
    segments.map((s,i)=>({...s,i})).filter(s=>Number.isFinite(s.start)&&Number.isFinite(s.end)&&s.end>s.start).sort((a,b)=>a.start-b.start).forEach(s=>{
      if(s.start<lastEnd)issues[s.i]=issues[lastIndex]='هم‌پوشانی زمان‌ها';
      if(s.end>lastEnd){lastEnd=s.end;lastIndex=s.i;}
    });
    for (let i = 1; i < segments.length; i++) if (segments[i].start < segments[i - 1].start) issues[i] = 'ترتیب زمانی نامعتبر';
    const complete = compact(segments.map(s => s.display_text).join('')) === compact(result.display_text);
    const supported = result.capabilities?.segment_timestamps === true;
    return {issues, exportable: supported && complete && segments.length > 0 && !issues.some(Boolean),
      reason: !supported || !segments.length ? 'زمان‌بندی بخش‌ها موجود نیست.' : !complete ? 'زمان‌بندی، تمام متن را پوشش نمی‌دهد.' : issues.find(Boolean) || '', complete};
  }
  const stamp = n => {
    if (!Number.isFinite(n) || n < 0) return '—';
    const ticks = Math.round(n * 100), hours = Math.floor(ticks / 360000);
    const minutes = Math.floor(ticks / 6000) % 60, seconds = Math.floor(ticks / 100) % 60;
    return (hours ? String(hours).padStart(2, '0') + ':' : '') +
      `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}.${String(ticks % 100).padStart(2, '0')}`;
  };

  class StudioWorkspace {
    constructor({get, edit, notify, composition}) {
      this.get = get; this.edit = edit; this.notify = notify;
      this.composition = composition;
      this.audio = get('result-player'); this.rows = []; this.selected = -1; this.active = -1; this.composing = new Set();
      get('transcript-search').addEventListener('input', () => this.filter(true));
      get('playback-rate').addEventListener('change', () => {this.audio.playbackRate = Number(get('playback-rate').value);});
      get('workspace-play').addEventListener('click', () => this.play());
      get('seek-back').addEventListener('click', () => this.skip(-5));
      get('seek-forward').addEventListener('click', () => this.skip(5));
      for (const event of ['timeupdate', 'seeked', 'loadedmetadata', 'play', 'pause', 'ended']) this.audio.addEventListener(event, () => {
        if(event==='loadedmetadata')this.audio.playbackRate=Number(get('playback-rate').value)||1;
        this.update();
      });
      get('segment-list').addEventListener('keydown', event => {
        if (event.ctrlKey && event.key === 'Enter') {event.preventDefault(); this.play();}
        if (event.target.tagName !== 'BUTTON' || !['ArrowUp', 'ArrowDown', 'Home', 'End'].includes(event.key)) return;
        const indexes = this.rows.map((r, i) => !r.row.hidden ? i : -1).filter(i => i >= 0);
        if (!indexes.length) return;
        event.preventDefault(); const position = indexes.indexOf(this.selected);
        const next = event.key === 'Home' ? 0 : event.key === 'End' ? indexes.length - 1 : Math.max(0, Math.min(indexes.length - 1, position + (event.key === 'ArrowDown' ? 1 : -1)));
        this.select(indexes[next], false); this.rows[this.selected].seek.focus();
      });
    }
    key(i) { return this.canonical ? this.result.segments[i].id : String(i); }
    join(texts) { return texts.join(this.canonical ? '' : ' '); }
    load(job) {
      if(this.composing.size && this.job)this.composition?.(this.job.id,false);
      this.job = job; this.canonical = false; this.result = job.result;
      const t=job.transcript;
      if(t?.schema_version==='persianasr-transcript-1.0' && t.raw_text===job.result.raw_text){
        let at=0,cp=0;const ids=new Set();
        const valid=t.regions.every(r=>{
          const okay=!ids.has(r.id)&&r.utf16_start===at&&r.raw_start===cp&&
            r.utf16_end===at+r.text.length&&r.raw_end===cp+[...r.text].length&&
            t.raw_text.slice(at,r.utf16_end)===r.text;
          ids.add(r.id);at=r.utf16_end;cp=r.raw_end;return okay;
        })&&at===t.raw_text.length;
        if(valid){
          this.canonical=true;
          this.result={...job.result,display_text:t.raw_text,warnings:[],segments:t.regions.map(r=>({
            ...r,raw_text:r.text,display_text:r.text,
            start:r.alignment==='aligned'?r.start:null,end:r.alignment==='aligned'?r.end:null}))};
        }
      }
      this.check = timing(this.result);
      if(this.canonical&&!this.check.exportable)this.check.reason='برخی بخش‌ها زمان‌بندی معتبر ندارند؛ زیرنویس کامل در دسترس نیست. بخش‌های زمان‌دار حفظ شده‌اند.';
      this.composing.clear();
      this.selected = -1; this.active = -1; this.texts = this.result.segments.map(s => s.edited_text ?? s.display_text);
      this.get('transcript-search').value = ''; this.render();
      this.get('whole-text-editor').open = !this.rows.length;
      this.get('timing-note').textContent = this.check.exportable
        ? 'همگام‌سازی در سطح بخش است؛ زمان‌ها برآورد مدل‌اند و دقت واژه‌ای تضمین نمی‌شود.' : this.check.reason;
    }
    apply(entry) {
      if (!this.result) return;
      // A same-job refresh/save must not rewrite a native IME composing field.
      if (this.composing.size) return;
      const segments = this.result.segments;
      const overlays = entry.segment_texts;
      const valid = overlays && Object.keys(overlays).length === segments.length && segments.every((s, i) => typeof overlays[this.key(i)] === 'string') && this.join(segments.map((s, i) => overlays[this.key(i)])) === entry.text;
      this.unaligned = !valid && entry.text !== this.result.display_text;
      this.texts = valid ? segments.map((s, i) => overlays[this.key(i)]) : segments.map(s => s.edited_text ?? s.display_text);
      this.rows.forEach((row, i) => {if (row.input.value !== this.texts[i]) row.input.value = this.texts[i]; row.input.readOnly = this.unaligned || entry.ready === false;});
      this.get('alignment-warning').classList.toggle('hidden', !this.unaligned);
      if(this.unaligned)this.get('whole-text-editor').open=true;
      this.get('align-segments').disabled = !segments.length;
      this.exports(); this.filter();
    }
    wholeText() {
      this.unaligned = this.get('editor').value !== this.result?.display_text;
      this.texts = this.result.segments.map(s=>s.edited_text??s.display_text);
      this.rows.forEach((r,i) => {r.input.readOnly = this.unaligned;if(r.input.value!==this.texts[i])r.input.value=this.texts[i];});
      this.get('alignment-warning').classList.toggle('hidden', !this.unaligned); this.exports();
    }
    exports() {
      for (const id of ['edited-srt', 'edited-vtt']) this.get(id).disabled = !this.check?.exportable || this.unaligned;
      this.get('subtitle-status').textContent = this.unaligned ? 'ویرایش یکپارچه به بخش‌ها متصل نیست؛ TXT در دسترس است، زیرنویس ویرایش‌شده غیرفعال است.' : this.check?.exportable ? 'زیرنویس از متن ذخیره‌شدهٔ بخش‌ها و زمان‌های اولیه ساخته می‌شود.' : this.check?.reason || '';
    }
    render() {
      const container = this.get('segment-list'); container.replaceChildren(); this.rows = [];
      const renderedJob=this.job;
      this.result.segments.forEach((s, i) => {
        const row = document.createElement('article'); row.className = 'transcript-segment'; row.dataset.index = i; row.dataset.regionId=this.key(i);
        const seek = document.createElement('button'); seek.type = 'button'; seek.className = 'segment-time'; seek.dir = 'ltr';
        seek.textContent = `${String(i + 1).padStart(2, '0')} · ${stamp(s.start)} → ${stamp(s.end)}`;
        seek.setAttribute('aria-label', `پخش بخش ${i + 1} از ${stamp(s.start)}`);
        seek.setAttribute('aria-pressed', 'false'); seek.addEventListener('click', () => this.select(i, true));
        const label = document.createElement('label'); label.textContent = `متن بخش ${(i + 1).toLocaleString('fa-IR')}`;
        const input = document.createElement('textarea'); input.id = `segment-edit-${i}`; label.htmlFor = input.id;
        input.rows = 2; input.dir = 'rtl'; input.spellcheck = false; input.value = this.texts[i];
        input.addEventListener('focus', () => this.select(i, false));
        const commit = () => {
          if(this.job!==renderedJob)return;
          const previous=this.texts[i];this.texts[i] = input.value;
          const texts = Object.fromEntries(this.texts.map((text, index) => [this.key(index), text]));
          if (this.edit(this.join(this.texts), texts) === false) {this.texts[i]=previous;input.value=previous;return;}
          this.filter();
        };
        input.addEventListener('compositionstart', () => {if(this.job!==renderedJob)return;this.composing.add(i);this.composition?.(renderedJob.id,true);});
        input.addEventListener('compositionend', () => {if(this.job!==renderedJob)return;this.composing.delete(i);this.composition?.(renderedJob.id,false);commit();});
        input.addEventListener('input', event => {if (!event?.isComposing && !this.composing.has(i) && this.texts[i] !== input.value) commit();});
        input.addEventListener('blur', () => this.filter());
        const note = document.createElement('p'); note.className = 'segment-note'; note.textContent = this.check.issues[i] || 'زمان اولیهٔ مدل · با ویرایش متن تغییر نمی‌کند';
        if (this.check.issues[i]) {row.classList.add('uncertain'); seek.disabled = true;}
        row.append(seek, label, input, note); container.append(row); this.rows.push({row, seek, input});
      });
      if (!this.rows.length) {const note = document.createElement('p'); note.textContent = 'بخش زمان‌دار موجود نیست؛ از ویرایش یکپارچه استفاده کنید.'; container.append(note);}
    }
    select(i, play) {
      if (!this.rows[i]) return;
      this.selected = i;
      this.rows.forEach((r, n) => {r.row.classList.toggle('selected', n === i); r.seek.setAttribute('aria-pressed', String(n === i));});
      if (play && !this.check.issues[i]) {
        if (!this.audio.getAttribute('src')) {this.notify('صدای اصلی هنوز آماده نیست؛ متن شما حفظ شده است.'); return;}
        this.audio.currentTime = this.result.segments[i].start; this.play(true); this.update();
      }
    }
    async play(force = false) {
      if (!this.audio.getAttribute('src')) {this.notify('صدا هنوز بارگیری نشده است.'); return;}
      if (!force && !this.audio.paused) this.audio.pause();
      else try {await this.audio.play();} catch {this.notify('پخش آغاز نشد؛ دکمهٔ پخش صوت را دوباره بزنید.');}
    }
    skip(delta) {if (Number.isFinite(this.audio.duration)) this.audio.currentTime = Math.max(0, Math.min(this.audio.duration, this.audio.currentTime + delta)); this.update();}
    update() {
      if (!this.result) return;
      const t = this.audio.currentTime;
      const index = this.audio.paused ? -1 : this.result.segments.findIndex((s, i) => !this.check.issues[i] && s.start <= t && t < s.end);
      this.get('workspace-play').textContent = this.audio.paused ? 'پخش صدا' : 'توقف پخش';
      this.get('playback-position').textContent = `${stamp(t)} / ${stamp(this.audio.duration)}`;
      if (index === this.active) return;
      this.active = index;
      this.rows.forEach((r, i) => {r.row.classList.toggle('playing', i === index); if (i === index) r.row.setAttribute('aria-current', 'true'); else r.row.removeAttribute('aria-current');});
      const row = this.rows[index]?.row;
      if (row && !row.hidden && this.get('follow-playback').checked && !this.audio.paused && !this.rows.some(r => r.input === document.activeElement))
        row.scrollIntoView({block: 'nearest', behavior: globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
    }
    filter(explicit = false) {
      const query = fold(this.get('transcript-search').value.trim()); let count = 0;
      this.rows.forEach((r, i) => {
        const protectedEdit = this.composing.has(i) || (!explicit && document.activeElement === r.input);
        r.row.hidden = !!query && !fold(this.texts[i]).includes(query) && !protectedEdit;
        if (!r.row.hidden) count++;
      });
      this.get('search-count').textContent = `${count.toLocaleString('fa-IR')} از ${this.rows.length.toLocaleString('fa-IR')} بخش`;
    }
  }
  globalThis.WorkspaceTiming = timing;
  globalThis.WorkspaceTimestamp = stamp;
  globalThis.StudioWorkspace = StudioWorkspace;
})();
