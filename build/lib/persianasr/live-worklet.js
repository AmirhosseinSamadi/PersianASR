/* Stateful windowed-sinc low-pass resampler. One continuous sample clock per session. */
class LivePCM extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this.rate = sampleRate;
    this.maximum = Math.floor(options.processorOptions.maxSeconds * 16000);
    this.ring = new Float32Array(256);
    this.inputFrames = 0; this.outputFrames = 0; this.used = 0;
    this.batch = new Int16Array(1600); this.active = true; this.startedAt = null;
    this.half = 32;
    const gcd = (a, b) => b ? gcd(b, a % b) : a;
    this.phases = 16000 / gcd(this.rate, 16000);
    this.filters = [];
    const cutoff = Math.min(1, 16000 / this.rate) * 0.9;
    for (let p = 0; p < this.phases; p++) {
      const weights = new Float64Array(65), fraction = p / this.phases;
      let sum = 0;
      for (let j = -32; j <= 32; j++) {
        const x = j - fraction, t = cutoff * x;
        const sinc = Math.abs(t) < 1e-12 ? 1 : Math.sin(Math.PI * t) / (Math.PI * t);
        const window = Math.abs(x) <= 32 ? 0.5 + 0.5 * Math.cos(Math.PI * x / 32) : 0;
        weights[j + 32] = cutoff * sinc * window; sum += weights[j + 32];
      }
      for (let j = 0; j < weights.length; j++) weights[j] /= sum;
      this.filters.push(weights);
    }
    this.port.onmessage = e => { if (e.data === 'stop') this.finish(false); };
  }
  output(flush = false) {
    const count = Math.min(this.maximum, Math.floor(this.inputFrames * 16000 / this.rate));
    while (this.outputFrames < count) {
      const position = this.outputFrames * this.rate / 16000, center = Math.floor(position);
      if (!flush && center + this.half >= this.inputFrames) break;
      const phase = Math.round((position - center) * this.phases) % this.phases;
      const weights = this.filters[phase];
      let value = 0;
      for (let j = -32; j <= 32; j++) {
        const index = center + j;
        if (index >= 0 && index < this.inputFrames) value += this.ring[index % 256] * weights[j + 32];
      }
      value = Math.max(-1, Math.min(1, value));
      this.batch[this.used++] = Math.round(value * (value < 0 ? 32768 : 32767));
      this.outputFrames++;
      if (this.used === 1600) this.flush();
    }
  }
  flush() {
    if (!this.used) return;
    const pcm = this.batch.slice(0, this.used);
    this.port.postMessage({type: 'pcm', pcm, offset: this.outputFrames - this.used,
      captureEnd: this.startedAt + this.outputFrames / 16000}, [pcm.buffer]);
    this.used = 0;
  }
  finish(limited) {
    if (!this.active) return;
    this.output(true); this.flush(); this.active = false;
    this.port.postMessage({type: 'stopped', limited});
  }
  process(inputs) {
    if (!this.active) return false;
    const channels = inputs[0];
    if (!channels?.length) return true;
    if (this.startedAt === null) this.startedAt = currentTime;
    for (let i = 0; i < channels[0].length; i++) {
      let sample = 0;
      for (const channel of channels) sample += channel[i];
      this.ring[this.inputFrames % 256] = sample / channels.length;
      this.inputFrames++;
      this.output();
      if (this.outputFrames >= this.maximum) { this.finish(true); return false; }
    }
    return true;
  }
}
registerProcessor('live-pcm', LivePCM);
