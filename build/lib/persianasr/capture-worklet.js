/* Capture native-rate mono PCM. Audio never connects to audible output. */
class PCMCapture extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this.limit = options.processorOptions.maxFrames;
    this.frames = 0;
    this.buffer = new Int16Array(4096);
    this.used = 0;
    this.active = true;
    this.port.onmessage = event => {
      if (event.data === 'stop') this.finish(false);
    };
  }
  flush() {
    if (!this.used) return;
    const pcm = this.buffer.slice(0, this.used);
    this.port.postMessage({type: 'pcm', pcm}, [pcm.buffer]);
    this.used = 0;
  }
  finish(limited) {
    if (!this.active) return;
    this.active = false;
    this.flush();
    this.port.postMessage({type: 'stopped', limited});
  }
  process(inputs) {
    if (!this.active) return false;
    const channels = inputs[0];
    if (!channels?.length) return true;
    for (let i = 0; i < channels[0].length; i++) {
      if (this.frames >= this.limit) { this.finish(true); return false; }
      let value = 0;
      for (const channel of channels) value += channel[i];
      value = Math.max(-1, Math.min(1, value / channels.length));
      this.buffer[this.used++] = Math.round(value * (value < 0 ? 32768 : 32767));
      this.frames++;
      if (this.used === this.buffer.length) this.flush();
    }
    if (this.frames >= this.limit) { this.finish(true); return false; }
    return true;
  }
}
registerProcessor('pcm-capture', PCMCapture);
