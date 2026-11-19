/* No compressed container, resampling, network access or speech recognition here. */
function pcmWav(chunks, rate) {
  const frames = chunks.reduce((n, chunk) => n + chunk.length, 0);
  if (!Number.isInteger(rate) || rate < 8000 || rate > 192000 || !frames || frames * 2 > 0xffffffff - 36)
    throw new Error('دادهٔ ضبط‌شده معتبر نیست.');
  const buffer = new ArrayBuffer(44 + frames * 2), view = new DataView(buffer);
  const ascii = (at, text) => [...text].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  ascii(0, 'RIFF'); view.setUint32(4, 36 + frames * 2, true); ascii(8, 'WAVE');
  ascii(12, 'fmt '); view.setUint32(16, 16, true); view.setUint16(20, 1, true);
  view.setUint16(22, 1, true); view.setUint32(24, rate, true); view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true); ascii(36, 'data');
  view.setUint32(40, frames * 2, true);
  let at = 44;
  for (const chunk of chunks) for (const sample of chunk) { view.setInt16(at, sample, true); at += 2; }
  return new Blob([buffer], {type: 'audio/wav'});
}
class StudioRecorder {
  constructor(callbacks) { this.cb = callbacks; this.state = 'idle'; this.serial = 0; }
  setState(state) { this.state = state; this.cb.state(state); }
  diagnostics(extra = {}) {
    // Opt-in callback only: no samples, track labels, device IDs or console logging.
    this.cb.diagnostics?.({state: this.state, permission: this.permission,
      explicitDevice: this.explicitDevice, context: this.context?.state,
      sampleRate: this.context?.sampleRate, track: this.track ? {
        enabled: this.track.enabled, muted: this.track.muted, state: this.track.readyState} : null,
      batches: this.batches, samples: this.frames, peak: this.peak,
      rms: this.frames ? Math.sqrt(this.squares / this.frames) : 0,
      digitalSilence: this.frames ? !this.hasSignal : null, ...extra});
  }
  async start(maxSeconds, maxBytes, deviceId = '', chunkBudget = null) {
    if (this.state !== 'idle') return;
    const serial = ++this.serial;
    this.setState('requesting');
    this.chunks = []; this.frames = 0; this.interrupted = false;
    this.hasSignal = false; this.level = 0; this.silenceNotified = false;
    this.batches = 0; this.peak = 0; this.squares = 0; this.lastPCM = Date.now();
    this.permission = 'requesting'; this.explicitDevice = !!deviceId;
    this.diagnostics();
    try {
      if (!globalThis.isSecureContext || !navigator.mediaDevices?.getUserMedia || !globalThis.AudioWorkletNode)
        throw new Error('ضبط در این مرورگر در دسترس نیست؛ برنامه را از نشانی محلی در مرورگر جدید باز کن.');
      // Resume in the click gesture, before waiting for microphone permission.
      const context = new AudioContext(); this.context = context;
      await context.resume();
      if (serial !== this.serial) return;
      const audio = {channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false};
      if (deviceId) audio.deviceId = {exact: deviceId};
      const stream = await navigator.mediaDevices.getUserMedia({audio});
      if (serial !== this.serial) { stream.getTracks().forEach(t => t.stop()); return; }
      this.stream = stream;
      this.permission = 'granted';
      const track = stream.getAudioTracks?.()[0] || stream.getTracks()[0];
      this.track = track;
      if (!track || track.readyState === 'ended' || track.enabled === false)
        throw new Error('ورودی میکروفن فعال نیست؛ اتصال و تنظیمات ورودی ویندوز را بررسی کن.');
      this.cb.device?.(track?.label || 'ورودی پیش‌فرض مرورگر');
      const rate = context.sampleRate;
      const plannedFrames = chunkBudget
        ? Math.max(30 * rate, Math.floor(chunkBudget.chunkSeconds * rate) * chunkBudget.maxChunks)
        : Infinity;
      const maxFrames = Math.floor(Math.min(maxSeconds * rate, (maxBytes - 44) / 2, plannedFrames));
      this.maxFrames = maxFrames; this.limitWarned = false;
      this.cb.limit?.({seconds:maxFrames/rate, sampleRate:rate, maxBytes});
      if (rate < 8000 || rate > 192000 || maxFrames < 1) throw new Error('نرخ یا سقف ضبط با تنظیمات فعلی سازگار نیست.');
      await context.audioWorklet.addModule('/capture-worklet.js');
      if (serial !== this.serial) return;
      // Permission prompts/device setup can suspend a context after the first resume.
      if (context.state !== 'running') await context.resume();
      if (serial !== this.serial) return;
      if (context.state !== 'running') throw new Error('سامانهٔ صدای مرورگر فعال نشد؛ صفحه را تازه کن و دوباره شروع ضبط را بزن.');
      if (track.readyState === 'ended') throw new Error('میکروفن هنگام آماده‌سازی قطع شد؛ اتصال را بررسی کن.');
      this.node = new AudioWorkletNode(context, 'pcm-capture', {processorOptions: {maxFrames}});
      this.source = context.createMediaStreamSource(stream);
      this.mute = context.createGain(); this.mute.gain.value = 0;
      this.source.connect(this.node);
      this.node.connect(this.mute); this.mute.connect(context.destination);
      this.node.port.onmessage = event => {
        if (serial !== this.serial) return;
        const data = event.data;
        if (data.type === 'pcm') {
          if (!data.pcm?.length) return;
          this.lastPCM = Date.now(); this.batches++;
          this.chunks.push(data.pcm); this.frames += data.pcm.length;
          let squares = 0;
          for (const sample of data.pcm) {
            if (sample !== 0) this.hasSignal = true;
            squares += (sample / 32768) ** 2;
            this.peak = Math.max(this.peak, Math.abs(sample / 32768));
          }
          this.squares += squares;
          this.level = data.pcm.length ? Math.sqrt(squares / data.pcm.length) : 0;
          const warningFrames=Math.min(rate*30,Math.max(rate,maxFrames*.1));
          if(!this.limitWarned&&this.frames>=maxFrames-warningFrames){
            this.limitWarned=true;
            this.cb.limitWarning?.({remainingSeconds:Math.max(0,(maxFrames-this.frames)/rate)});
          }
          if (this.hasSignal && this.silenceNotified) {
            this.silenceNotified = false; this.cb.silence?.(false);
          }
        }
        if (data.type === 'stopped') this.finish(data.limited);
      };
      this.node.onprocessorerror = () => this.fail('ضبط صدا قطع شد؛ دوباره ضبط کن.');
      for (const track of stream.getTracks()) track.onended = () => { this.interrupted = true; this.stop(); };
      context.onstatechange = () => {
        if (context.state !== 'running' && this.state === 'recording') {
          this.interrupted = true; this.fail('مرورگر ضبط را متوقف کرد؛ دوباره ضبط کن.');
        }
      };
      this.setState('recording');
      this.diagnostics();
      const began = Date.now();
      this.tick = setInterval(() => {
        if (Date.now() - began >= 3000) {
          if (!this.frames) { this.fail('داده‌ای از میکروفن دریافت نشد؛ ورودی صدا و اجازهٔ میکروفن را بررسی کن.'); return; }
          if (!this.hasSignal && !this.silenceNotified) {
            this.silenceNotified = true; this.cb.silence?.(true);
          }
        }
        if (this.frames && Date.now() - this.lastPCM >= 3000) {
          this.interrupted = true; this.stop();
          this.cb.error('دریافت صدا قطع شد؛ بخش ضبط‌شده را بررسی و اتصال میکروفن را کنترل کن.');
          return;
        }
        // Meter the actual PCM saved in the WAV; do not use a disconnected analyser branch.
        this.cb.level(this.level);
        this.cb.time(this.frames / rate);
        this.diagnostics();
      }, 100);
    } catch (error) {
      if (serial !== this.serial) return;
      if (error.name === 'NotAllowedError') this.permission = 'denied';
      const messages = {NotAllowedError: 'اجازهٔ میکروفن داده نشد. دسترسی را در تنظیمات مرورگر فعال کن.', NotFoundError: 'میکروفنی پیدا نشد.', OverconstrainedError: 'میکروفن انتخاب‌شده در دسترس نیست؛ فهرست ورودی‌ها را تازه کن و ورودی دیگری انتخاب کن.', NotReadableError: 'میکروفن در دسترس نیست؛ اتصال یا برنامه‌های دیگر را بررسی کن.'};
      this.fail(messages[error.name] || error.message);
    }
  }
  stop() {
    if (this.state === 'requesting') { this.cancel(); return; }
    if (this.state !== 'recording') return;
    this.setState('stopping');
    this.node.port.postMessage('stop');
    this.timeout = setTimeout(() => this.fail('پایان ضبط تأیید نشد؛ دوباره ضبط کن.'), 2000);
  }
  finish(limited) {
    if (!['recording', 'stopping'].includes(this.state)) return;
    if (!this.frames) { this.fail('هیچ نمونهٔ صوتی دریافت نشد؛ ورودی میکروفن و اجازهٔ مرورگر را بررسی کن.'); return; }
    const rate = this.context.sampleRate, seconds = this.frames / rate, interrupted = this.interrupted;
    try {
      const wav = pcmWav(this.chunks, rate);
      this.diagnostics({wavBytes: wav.size, interrupted});
      this.cleanup(); this.chunks = []; this.setState('idle');
      this.cb.complete(wav, seconds, limited, interrupted, {digitalSilence: !this.hasSignal});
    } catch { this.fail('ساخت فایل WAV انجام نشد؛ ضبط را دوباره انجام بده و محدودیت حافظهٔ مرورگر را بررسی کن.'); }
  }
  cleanup() {
    clearInterval(this.tick); clearTimeout(this.timeout);
    if (this.stream) for (const track of this.stream.getTracks()) { track.onended = null; track.stop(); }
    for (const node of [this.source, this.node, this.mute]) node?.disconnect();
    if (this.node) { this.node.port.onmessage = null; this.node.onprocessorerror = null; this.node.port.close(); }
    if (this.context) { this.context.onstatechange = null; this.context.close().catch(() => {}); }
    this.stream = this.context = this.source = this.node = this.mute = this.track = null;
    this.cb.level(0);
  }
  cancel() { ++this.serial; this.cleanup(); this.chunks = []; this.setState('idle'); }
  fail(message) { this.diagnostics({failure: true}); this.cancel(); this.cb.error(message); }
}
