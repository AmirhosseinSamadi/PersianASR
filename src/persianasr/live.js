/* Dedicated live capture lifecycle. Confirmed IDs survive disconnect; no automatic reconnect. */
class StudioLive {
  constructor(callbacks) {
    this.cb = callbacks; this.state = 'idle'; this.serial = 0; this.finals = new Map();
  }
  setState(value) { this.state = value; this.cb.state?.(value); }
  control(type) {
    if (this.socket?.readyState === 1 && this.sessionId)
      this.socket.send(JSON.stringify({version: '1.0', type, session_id: this.sessionId}));
  }
  async start(settings, token, deviceId = '') {
    if (this.state !== 'idle') return;
    const serial = ++this.serial;
    this.sessionId = null; this.serverSequence = 0; this.frameSequence = 0; this.samples = 0;
    this.previewState = null; this.latestInference = 0;
    this.recovery = null;
    this.finals = new Map(); this.latencies = []; this.renderDelays = []; this.startedMs = performance.now();
    this.captureStartedMs = null; this.stopRequestedMs = null;
    this.statistics = {time_to_first_partial_ms:null, time_to_first_final_ms:null, finalization_latency_ms:null,
      peak_queue_depth:0, rejected_frames:0, duplicate_segment_events:0};
    this.setState('connecting');
    try {
      if (!globalThis.isSecureContext || !navigator.mediaDevices?.getUserMedia || !globalThis.AudioWorkletNode)
        throw new Error('ضبط زنده در این مرورگر در دسترس نیست.');
      const context = new AudioContext(); this.context = context;
      await context.resume();
      if (serial !== this.serial) return;
      const url = new URL(settings.url);
      if (url.protocol !== 'ws:' || url.hostname !== '127.0.0.1') throw new Error('نشانی پردازشگر محلی معتبر نیست.');
      const socket = new WebSocket(url); this.socket = socket;
      this.timeout = setTimeout(() => this.fail('آماده‌سازی پردازشگر بیش از حد طول کشید.'), 120000);
      socket.onopen = () => {
        if (serial !== this.serial) return;
        socket.send(JSON.stringify({version: '1.0', type: 'session.start', token,
          sample_rate: 16000, format: 'pcm_s16le'}));
      };
      socket.onerror = () => { if (serial === this.serial) this.fail('اتصال زنده برقرار نشد؛ متن تأییدشده حفظ شده است.'); };
      socket.onclose = () => { if (serial === this.serial && this.state !== 'idle') this.fail('اتصال زنده قطع شد؛ متن تأییدشده حفظ شده است.'); };
      socket.onmessage = e => { if (serial === this.serial) this.receive(e.data, settings, deviceId, serial); };
    } catch (error) { if (serial === this.serial) this.fail(error.message); }
  }
  async receive(data, settings, deviceId, serial) {
    const receivedMs = performance.now();
    try {
      const event = JSON.parse(data);
      if (event.version !== '1.0' || !Number.isInteger(event.sequence) || event.sequence !== this.serverSequence + 1)
        throw new Error('ترتیب پیام‌های زنده معتبر نیست.');
      if (this.sessionId && event.session_id !== this.sessionId) throw new Error('شناسهٔ جلسه معتبر نیست.');
      this.serverSequence = event.sequence;
      if (event.type === 'session.ready') {
        if (this.sessionId) throw new Error('پیام شروع تکراری است.');
        this.sessionId = event.session_id; clearTimeout(this.timeout);
        this.heartbeat = setInterval(() => this.control('session.ping'), 2000);
        this.cb.ready?.(event);
        await this.capture(settings, deviceId, serial);
      } else if (event.type === 'session.deferred') {
        this.cb.partial?.(''); this.cb.deferred?.(event);
      } else if (event.type === 'session.unaligned') {
        this.cb.error?.('بخشی از متن زمان‌بندی معتبر ندارد؛ صوت و متن تشخیصی در سابقه حفظ می‌شوند.');
      } else if (event.type === 'transcript.final') {
        if (!this.finals.has(event.segment_id)) {
          this.finals.set(event.segment_id, event);
          this.rescue(); this.cb.final?.(event);
          if (event.utterance_id && this.previewState?.utterance_id === event.utterance_id) {
            this.previewState = null; this.cb.partial?.('');
          }
          this.latestInference = Math.max(this.latestInference || 0, event.source_inference?.request || 0);
        } else if (this.statistics) this.statistics.duplicate_segment_events++;
      } else if (event.type === 'transcript.partial') {
        if (event.utterance_id) {
          if (this.finals.has(event.utterance_id)) return;
          if ((event.source_inference?.request || 0) < (this.latestInference || 0)) return;
          if (this.previewState?.utterance_id === event.utterance_id && event.revision <= this.previewState.revision) return;
          this.previewState = {utterance_id:event.utterance_id, revision:event.revision};
          this.latestInference = event.source_inference?.request || this.latestInference || 0;
        }
        this.cb.partial?.(event.text);
      }
      else if (event.type === 'session.metrics') {
        this.statistics.peak_queue_depth = Math.max(this.statistics.peak_queue_depth, event.queue_depth || 0);
        this.cb.metrics?.(event);
      }
      else if (event.type === 'session.error') {
        this.statistics.rejected_frames += event.rejected_frames || 0;
        this.recovery = {code:event.code, job_id:event.job_id, recoverable:event.recoverable === true,
          recovery:event.recovery, accepted_frames:event.accepted_frames, rejected_frames:event.rejected_frames};
        this.cb.recovery?.(this.recovery);
        const message = 'پردازش زنده متوقف شد (' + event.code + '). متن تأییدشده حفظ شده است.';
        if (!this.sessionId) { this.fail(message); return; }
        this.cb.error?.(message);
        // Stop capture immediately; the server drains accepted audio before completion.
        this.releaseAudio(); this.setState('finishing');
        clearTimeout(this.timeout);
        this.timeout = setTimeout(() => this.fail('پایان جلسه تأیید نشد؛ وضعیت صوت و متن را در سابقه بررسی کنید.'), 120000);
      } else if (event.type === 'session.completed') {
        this.completed = event;
        this.statistics.peak_queue_depth = event.peak_queue_depth || this.statistics.peak_queue_depth;
        this.statistics.rejected_frames = event.rejected_frames || this.statistics.rejected_frames;
        if (this.stopRequestedMs !== null) requestAnimationFrame(() => {
          if (this.sessionId === event.session_id)
            this.statistics.finalization_latency_ms = performance.now() - this.stopRequestedMs;
        });
        this.cb.partial?.('');
        this.cleanup(); this.setState('finishing');
        const finishingSerial = this.serial;
        try { await this.cb.complete?.(event); }
        finally { if (this.serial === finishingSerial) this.setState('idle'); }
      }
      if (event.capture_end_ms != null && event.text) {
        // Same browser monotonic clock: include capture, transport, queue and render wait.
        requestAnimationFrame(() => {
          if (this.sessionId !== event.session_id) return;
          const latency = performance.now() - event.capture_end_ms;
          this.latencies.push(latency); if (this.latencies.length > 2000) this.latencies.shift();
          this.renderDelays ||= [];
          this.renderDelays.push(performance.now() - receivedMs);
          if (this.renderDelays.length > 2000) this.renderDelays.shift();
          if (event.type === 'transcript.partial' && this.statistics?.time_to_first_partial_ms === null && this.captureStartedMs !== null)
            this.statistics.time_to_first_partial_ms = performance.now() - this.captureStartedMs;
          if (event.type === 'transcript.final' && this.statistics?.time_to_first_final_ms === null && this.captureStartedMs !== null)
            this.statistics.time_to_first_final_ms = performance.now() - this.captureStartedMs;
          this.cb.latency?.({type: event.type, audio_end: event.audio_end,
            capture_to_render_ms: latency, receive_to_render_ms: performance.now() - receivedMs,
            session_id: event.session_id});
        });
      }
    } catch (error) { if (serial === this.serial) this.fail(error.message); }
  }
  async capture(settings, deviceId, serial) {
    this.setState('requesting');
    const audio = {channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false};
    if (deviceId) audio.deviceId = {exact: deviceId};
    const stream = await navigator.mediaDevices.getUserMedia({audio});
    if (serial !== this.serial) { stream.getTracks().forEach(t => t.stop()); return; }
    this.stream = stream;
    await this.context.audioWorklet.addModule('/live-worklet.js');
    if (serial !== this.serial) return;
    await this.context.resume();
    if (serial !== this.serial) return;
    if (this.context.state !== 'running') throw new Error('سامانهٔ صدا فعال نشد.');
    this.captureOrigin = performance.now() - this.context.currentTime * 1000;
    this.node = new AudioWorkletNode(this.context, 'live-pcm', {processorOptions: {maxSeconds: settings.max_seconds}});
    this.source = this.context.createMediaStreamSource(stream);
    this.mute = this.context.createGain(); this.mute.gain.value = 0;
    this.source.connect(this.node); this.node.connect(this.mute); this.mute.connect(this.context.destination);
    this.node.port.onmessage = e => {
      if (serial !== this.serial) return;
      if (e.data.type === 'pcm') this.sendPCM(e.data);
      else if (e.data.type === 'stopped') {
        clearTimeout(this.flushTimeout); this.releaseAudio();
        this.control('session.stop'); this.setState('finishing');
        this.timeout = setTimeout(() => this.fail('پایان پردازش هنوز تأیید نشده؛ سابقه را بررسی کنید.'), 120000);
      }
    };
    this.node.onprocessorerror = () => this.fail('دریافت صدای زنده قطع شد.');
    for (const track of stream.getTracks()) track.onended = () => this.stop();
    this.context.onstatechange = () => { if (this.context?.state !== 'running' && this.state === 'live') this.stop(); };
    this.setState('live');
  }
  sendPCM(data) {
    if (!['live', 'stopping'].includes(this.state)) return;
    if (this.socket?.readyState !== 1 || this.socket.bufferedAmount > 1024 * 100)
      return this.fail('ارسال صدا عقب افتاده است؛ جلسه متوقف شد و متن تأییدشده حفظ شده است.');
    if (data.offset !== this.samples || !data.pcm?.length || data.pcm.length > 1600)
      return this.fail('پیوستگی صدای میکروفن تأیید نشد.');
    const buffer = new ArrayBuffer(20 + data.pcm.length * 2), view = new DataView(buffer);
    view.setUint32(0, this.frameSequence++, true); view.setBigUint64(4, BigInt(data.offset), true);
    view.setFloat64(12, this.captureOrigin + data.captureEnd * 1000, true);
    data.pcm.forEach((sample, i) => view.setInt16(20 + i * 2, sample, true));
    this.samples += data.pcm.length; this.socket.send(buffer);
    if (this.captureStartedMs === null) this.captureStartedMs = this.captureOrigin + data.captureEnd * 1000 - this.samples / 16;
    this.cb.audio?.({seconds: this.samples / 16000, buffered_bytes: this.socket.bufferedAmount});
  }
  stop() {
    if (this.state !== 'live') { if (['connecting', 'requesting'].includes(this.state)) this.cancel(); return; }
    this.stopRequestedMs = performance.now();
    this.setState('stopping'); this.node.port.postMessage('stop');
    this.flushTimeout = setTimeout(() => this.fail('پایان ضبط زنده تأیید نشد.'), 2000);
  }
  rescue() {
    try { localStorage.setItem('persianasr:live:last', JSON.stringify({session_id: this.sessionId,
      segments: [...this.finals.values()]})); } catch { this.cb.error?.('ذخیرهٔ بازیابی مرورگر ممکن نشد؛ متن را دریافت کنید.'); }
  }
  metrics() {
    const sorted = [...(this.latencies || [])].sort((a,b) => a-b);
    const percentile = p => {
      if (!sorted.length) return null;
      const at=(sorted.length-1)*p, low=Math.floor(at);
      return sorted[low]+(sorted[Math.min(low+1,sorted.length-1)]-sorted[low])*(at-low);
    };
    return {schema_version:'browser-stream-metrics-1.0', session_id:this.sessionId,
      timing_scope:'browser AudioContext sample clock to requestAnimationFrame callback',
      ...this.statistics, processed_audio_seconds:this.completed?.processed_audio_seconds ?? null,
      streaming_rtf:this.completed?.audio_seconds ? this.completed.inference_seconds / this.completed.audio_seconds : null,
      latency_ms:{p50:percentile(.5),p95:percentile(.95),observations:sorted.length,values:this.latencies || []},
      receive_to_render_ms:{values:this.renderDelays || [], observations:this.renderDelays?.length || 0},
      execution:this.completed?.execution || null};
  }
  releaseAudio() {
    if (this.stream) for (const track of this.stream.getTracks()) { track.onended = null; track.stop(); }
    for (const node of [this.source, this.node, this.mute]) node?.disconnect();
    if (this.node) { this.node.port.onmessage = null; this.node.onprocessorerror = null; this.node.port.close(); }
    if (this.context) { this.context.onstatechange = null; this.context.close().catch(() => {}); }
    this.source = this.node = this.mute = this.stream = this.context = null;
  }
  cleanup() {
    ++this.serial; clearInterval(this.heartbeat); clearTimeout(this.timeout); clearTimeout(this.flushTimeout);
    this.releaseAudio();
    if (this.socket) { this.socket.onopen = this.socket.onmessage = this.socket.onclose = this.socket.onerror = null; this.socket.close(); }
    this.socket = null;
  }
  cancel() { this.control('session.cancel'); this.cleanup(); this.setState('idle'); }
  fail(message) { this.rescue(); this.cleanup(); this.setState('idle'); this.cb.error?.(message); }
}
