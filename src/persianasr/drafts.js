/* Local draft rescue plus version-checked saves to this Studio server. */
class StudioDrafts {
  constructor(options) {
    this.api = options.api; this.changed = options.changed; this.status = options.status;
    this.regionJobs = new Set(); this.entries = new Map(); this.maxCharacters = 200000;
    try { this.storage = options.storage ?? globalThis.localStorage; } catch { this.storage = null; }
  }
  report(id, message, error = false, state = null) {
    const entry=this.entries.get(id);
    if(entry){if(state)entry.state=state;if(entry.conflict)entry.state='conflict';}
    this.status(id,message,error,entry?.state||state||'loading');
  }
  path(id) {return '/api/jobs/'+id+(this.regionJobs.has(id)?'/region-draft':'/draft');}
  async read(id) {const saved=await(await this.api(this.path(id))).json();return this.regionJobs.has(id)?{...saved,segment_texts:saved.region_texts}:saved;}
  body(id,value) {if(!this.regionJobs.has(id))return value;const {segment_texts,...rest}=value;return {...rest,region_texts:segment_texts};}
  key(id) { return (this.regionJobs.has(id)?'persianasr:region-draft:v1:':'persianasr:draft:') + id; }
  cached(id) {
    try {
      const raw = this.storage?.getItem(this.key(id));
      if (!raw || raw.length > this.maxCharacters * 12 + 4096) return null;
      const value = JSON.parse(raw);
      if (value.schema !== 1 || typeof value.text !== 'string' || value.text.length > this.maxCharacters ||
          !Number.isSafeInteger(value.revision) || value.revision < 0) return null;
      if (value.segment_texts != null && (typeof value.segment_texts !== 'object' || Array.isArray(value.segment_texts) ||
          Object.values(value.segment_texts).some(x => typeof x !== 'string'))) return null;
      if (value.title != null && (typeof value.title !== 'string' || value.title.length > 200)) return null;
      return value;
    } catch { return null; }
  }
  rescue(id, entry) {
    if (!entry.dirty) return;
    try {
      if (!this.storage) throw new Error();
      entry.rescueFailed=false;this.storage.setItem(this.key(id), JSON.stringify({schema: 1, text: entry.text, revision: entry.revision,
        title: entry.title, segment_texts: entry.segment_texts}));
    } catch { entry.rescueFailed=true;this.report(id, 'ذخیرهٔ موقت مرورگر در دسترس نیست؛ تا تأیید ذخیرهٔ سرور صفحه را نبندید.', true); }
  }
  removeCache(id, expectedText, metadata) {
    try {
      if (expectedText !== undefined && this.cached(id)?.text !== expectedText) return;
      if (metadata) {const cached=this.cached(id);if((cached?.title??null)!==(metadata.title??null) || JSON.stringify(cached?.segment_texts??null)!==JSON.stringify(metadata.segment_texts??null))return;}
      this.storage?.removeItem(this.key(id));
    } catch {}
  }
  async load(id, initial) {
    if (this.entries.has(id)) { this.changed(id, this.entries.get(id), true); return; }
    const cached = this.cached(id);
    const entry = {text: cached?.text ?? initial, initial, revision: cached?.revision ?? 0,
      title: cached?.title ?? null, segment_texts: cached?.segment_texts ?? null,
      dirty: !!cached, ready: false, generation: 0, saving: null, state:cached?'unsaved':'loading', conflict:false};
    this.entries.set(id, entry); this.changed(id, entry, true);
    try {
      const saved = await this.read(id);
      if (entry.ready || this.entries.get(id) !== entry) return;
      if (!Number.isSafeInteger(saved.revision) || saved.revision < 0 ||
          (saved.text !== null && typeof saved.text !== 'string')) throw new Error('پاسخ پیش‌نویس معتبر نیست.');
      entry.ready = true;
      entry.updated_at = saved.updated_at;
      if (!entry.dirty) {
        entry.text = saved.text ?? initial; entry.revision = saved.revision;
        entry.title = saved.title ?? null; entry.segment_texts = saved.segment_texts ?? null;
        this.changed(id, entry, true); this.report(id, saved.revision ? 'پیش‌نویس ذخیره‌شده بازیابی شد.' : 'آمادهٔ ویرایش', false, saved.revision?'saved':'clean');
      } else if (entry.revision !== saved.revision) {
        entry.conflict=true;
        this.report(id, 'پیش‌نویس محلی بازیابی شد؛ نسخهٔ سرور تغییر کرده است. پیش از ذخیره، نسخه‌ها را بررسی کنید.', true);
      } else {
        this.report(id, 'ویرایش ذخیره‌نشده از مرورگر بازیابی شد.', false); this.schedule(id);
      }
    } catch (e) { this.report(id, 'بازیابی پیش‌نویس ممکن نشد؛ متن فعلی حفظ شد. ' + e.message, true,e.network?'offline':'failed'); }
  }
  edit(id, text, segmentTexts = null) {
    const entry = this.entries.get(id);
    if (!entry) return;
    if (text.length > this.maxCharacters) { this.report(id, 'متن از سقف پیش‌نویس طولانی‌تر است؛ خروجی بگیرید.', true); return; }
    entry.text = text; entry.segment_texts = segmentTexts; entry.generation++; entry.dirty = true;
    this.rescue(id, entry); this.changed(id, entry, false);
    this.report(id, 'در انتظار ذخیرهٔ پیش‌نویس…', false, 'unsaved'); this.schedule(id);
  }
  title(id, title) {
    const entry = this.entries.get(id); if (!entry || title.length > 200) return;
    entry.title = title; entry.generation++; entry.dirty = true;
    this.rescue(id, entry); this.changed(id, entry, false);
    this.report(id, 'در انتظار ذخیرهٔ عنوان…', false, 'unsaved'); this.schedule(id);
  }
  schedule(id) {
    const entry = this.entries.get(id); if (!entry || entry.conflict || entry.composing) return;
    clearTimeout(entry.timer); entry.timer = setTimeout(() => this.save(id), 600);
  }
  async save(id) {
    const entry = this.entries.get(id);
    if(entry?.composing){this.report(id,'ترکیب متن هنوز پایان نیافته است؛ ذخیره پس از تأیید متن انجام می‌شود.',false,'unsaved');return false;}
    if (!entry || !entry.dirty) return true;
    if(entry.conflict){this.report(id,'تعارض نسخه‌ها؛ ابتدا نسخهٔ ذخیره‌شده را بررسی کنید. متن محلی حفظ شده است.',true,'conflict');return false;}
    if (!entry.ready) {
      try {
        const saved = await this.read(id);
        if (this.entries.get(id) !== entry) return false;
        if (!Number.isSafeInteger(saved.revision) || saved.revision < 0) throw new Error('پاسخ معتبر نیست.');
        entry.ready = true;
        if (saved.revision !== entry.revision) { entry.conflict=true;this.report(id, 'نسخهٔ سرور تغییر کرده است؛ متن فعلی حفظ شد. نسخه‌ها را بررسی کنید.', true); return false; }
      } catch (e) { this.report(id, 'ارتباط با پیش‌نویس سرور برقرار نشد؛ متن محلی حفظ شده است.', true,e.network?'offline':'failed'); return false; }
    }
    if (entry.saving) { entry.again = true; return entry.saving; }
    clearTimeout(entry.timer);
    const text = entry.text, title = entry.title, segment_texts = entry.segment_texts, generation = entry.generation;
    this.report(id,'در حال ذخیرهٔ پیش‌نویس…',false,'saving');
    entry.saving = (async () => {
      try {
        const saved = await (await this.api(this.path(id), {method: 'PUT',
          headers: {'Content-Type': 'application/json'}, body: JSON.stringify(this.body(id,{text, title, segment_texts, revision: entry.revision}))})).json();
        if (this.entries.get(id) !== entry) return false;
        if (!Number.isSafeInteger(saved.revision) || saved.revision !== entry.revision + 1)
          throw new Error('نسخهٔ ذخیره‌شده معتبر نیست.');
        entry.revision = saved.revision;
        entry.updated_at = saved.updated_at;
        if (entry.generation === generation) { entry.dirty = false; this.removeCache(id, text, {title, segment_texts}); }
        else { this.rescue(id, entry); entry.again = true; }
        this.changed(id, entry, false);
        this.report(id, entry.dirty ? 'در انتظار ذخیرهٔ تغییر تازه…' : 'پیش‌نویس روی همین رایانه ذخیره شد.', false, entry.dirty?'unsaved':'saved');
        return true;
      } catch (e) {
        if (this.entries.get(id) !== entry) return false;
        entry.conflict=e.status===409;this.rescue(id, entry);
        this.report(id, e.status === 409 ? 'تداخل نسخه‌ها؛ متن شما حفظ شد. نسخهٔ ذخیره‌شده را بررسی کنید.' : 'ذخیره نشد؛ متن محلی حفظ شده است. ' + e.message, true, e.status===409?'conflict':e.network?'offline':'failed');
        return false;
      } finally {
        entry.saving = null;
        if (entry.again && entry.dirty) { entry.again = false; this.schedule(id); }
      }
    })();
    return entry.saving;
  }
  async inspect(id) {
    const entry=this.entries.get(id);if(!entry)return null;
    try {
      const saved=await this.read(id);
      if(this.entries.get(id)!==entry)return null;
      if(!Number.isSafeInteger(saved.revision)||saved.revision<0||(saved.text!==null&&typeof saved.text!=='string'))throw new Error('پاسخ پیش‌نویس معتبر نیست.');
      entry.remote=saved;return saved;
    }catch(e){this.report(id,'نسخهٔ ذخیره‌شده دریافت نشد؛ متن محلی حفظ شده است.',true);return null;}
  }
  composition(id, active) {
    const entry=this.entries.get(id);if(!entry)return;
    entry.composing=active;
    if(active){clearTimeout(entry.timer);entry.generation++;entry.dirty=true;this.report(id,'در حال ترکیب متن؛ تغییر هنوز ذخیره نشده است.',false,'unsaved');}
    else if(entry.dirty)this.schedule(id);
  }
  async restore(id, expectedRevision) {
    const entry = this.entries.get(id); if (!entry || entry.saving) return;
    const generation = entry.generation;
    try {
      const saved = await this.read(id);
      if (this.entries.get(id) !== entry || entry.generation !== generation) {
        this.report(id, 'ویرایش تازه انجام شده است؛ متن فعلی حفظ شد.', true); return;
      }
      if (!Number.isSafeInteger(saved.revision) || saved.revision < 0 ||
          (saved.text !== null && typeof saved.text !== 'string')) throw new Error('پاسخ معتبر نیست.');
      if(expectedRevision!==undefined && saved.revision!==expectedRevision){this.report(id,'نسخهٔ ذخیره‌شده دوباره تغییر کرده است؛ ابتدا آن را مجدداً بررسی کنید.',true);return;}
      this.removeCache(id, entry.text, entry);
      clearTimeout(entry.timer); entry.text = saved.text ?? entry.initial; entry.revision = saved.revision;
      entry.title = saved.title ?? null; entry.segment_texts = saved.segment_texts ?? null;
      entry.updated_at = saved.updated_at;
      entry.dirty = false; entry.ready = true; entry.generation++;entry.conflict=false;entry.remote=null;
      this.changed(id, entry, true); this.report(id, 'نسخهٔ ذخیره‌شده بازیابی شد.', false,'saved');
    } catch (e) { this.report(id, 'بازیابی انجام نشد؛ ویرایش فعلی حفظ شد. ' + e.message, true); }
  }
  pending() { return [...this.entries.values()].some(e => e.dirty || e.saving); }
  flushLocal() { for (const [id, entry] of this.entries) this.rescue(id, entry); }
  forget(id) { const entry = this.entries.get(id); clearTimeout(entry?.timer); this.entries.delete(id); this.removeCache(id); }
}
