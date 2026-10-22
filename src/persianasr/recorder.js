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
  async start(maxSeconds, maxBytes) {
    if (this.state !== 'idle') return;
    const serial = ++this.serial;
    this.setState('requesting');
    this.chunks = []; this.frames = 0; this.interrupted = false;
    try {
      if (!globalThis.isSecureContext || !navigator.mediaDevices?.getUserMedia || !globalThis.AudioWorkletNode)
        throw new Error('ضبط در این مرورگر در دسترس نیست؛ برنامه را از نشانی محلی در مرورگر جدید باز کن.');
      // Resume in the click gesture, before waiting for microphone permission.
      const context = new AudioContext(); this.context = context;
      await context.resume();
      if (serial !== this.serial) return;
      const stream = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false}});
      if (serial !== this.serial) { stream.getTracks().forEach(t => t.stop()); return; }
      this.stream = stream;
      const rate = context.sampleRate;
      const maxFrames = Math.floor(Math.min(maxSeconds * rate, (maxBytes - 44) / 2));
      if (rate < 8000 || rate > 192000 || maxFrames < 1) throw new Error('نرخ یا سقف ضبط با تنظیمات فعلی سازگار نیست.');
      await context.audioWorklet.addModule('/capture-worklet.js');
      if (serial !== this.serial) return;
      this.node = new AudioWorkletNode(context, 'pcm-capture', {processorOptions: {maxFrames}});
      this.source = context.createMediaStreamSource(stream);
      this.analyser = context.createAnalyser(); this.analyser.fftSize = 256;
      this.mute = context.createGain(); this.mute.gain.value = 0;
      this.source.connect(this.analyser); this.source.connect(this.node);
      this.node.connect(this.mute); this.mute.connect(context.destination);
      this.node.port.onmessage = event => {
        if (serial !== this.serial) return;
        const data = event.data;
        if (data.type === 'pcm') { this.chunks.push(data.pcm); this.frames += data.pcm.length; }
        if (data.type === 'stopped') this.finish(data.limited);
      };
      this.node.onprocessorerror = () => this.fail('ضبط صدا قطع شد؛ دوباره ضبط کن.');
      for (const track of stream.getTracks()) track.onended = () => { this.interrupted = true; this.stop(); };
      context.onstatechange = () => {
        if (context.state === 'suspended' && this.state === 'recording') {
          this.interrupted = true; this.fail('مرورگر ضبط را متوقف کرد؛ دوباره ضبط کن.');
        }
      };
      this.setState('recording');
      const values = new Float32Array(this.analyser.fftSize);
      this.tick = setInterval(() => {
        this.analyser.getFloatTimeDomainData(values);
        this.cb.level(Math.sqrt(values.reduce((n, v) => n + v * v, 0) / values.length));
        this.cb.time(this.frames / rate);
      }, 100);
    } catch (error) {
      if (serial !== this.serial) return;
      const messages = {NotAllowedError: 'اجازهٔ میکروفن داده نشد. دسترسی را در تنظیمات مرورگر فعال کن.', NotFoundError: 'میکروفنی پیدا نشد.', NotReadableError: 'میکروفن در دسترس نیست؛ اتصال یا برنامه‌های دیگر را بررسی کن.'};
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
    const rate = this.context.sampleRate, seconds = this.frames / rate, interrupted = this.interrupted;
    try {
      const wav = pcmWav(this.chunks, rate);
      this.cleanup(); this.chunks = []; this.setState('idle');
      this.cb.complete(wav, seconds, limited, interrupted);
    } catch (error) { this.fail(error.message); }
  }
  cleanup() {
    clearInterval(this.tick); clearTimeout(this.timeout);
    if (this.stream) for (const track of this.stream.getTracks()) { track.onended = null; track.stop(); }
    for (const node of [this.source, this.node, this.analyser, this.mute]) node?.disconnect();
    if (this.node) { this.node.port.onmessage = null; this.node.onprocessorerror = null; this.node.port.close(); }
    if (this.context) { this.context.onstatechange = null; this.context.close().catch(() => {}); }
    this.stream = this.context = this.source = this.node = this.analyser = this.mute = null;
    this.cb.level(0);
  }
  cancel() { ++this.serial; this.cleanup(); this.chunks = []; this.setState('idle'); }
  fail(message) { this.cancel(); this.cb.error(message); }
}
