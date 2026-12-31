/* Deterministic DSP/lifecycle checks with fake browser devices; no microphone access. */
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const root = path.join(__dirname, '../src/persianasr');
const recorderSource = fs.readFileSync(path.join(root, 'recorder.js'), 'utf8');
const workletSource = fs.readFileSync(path.join(root, 'capture-worklet.js'), 'utf8');

function processor(limit) {
  let Type;
  const messages = [];
  vm.runInNewContext(workletSource, {
    AudioWorkletProcessor: class {constructor() {this.port = {postMessage: data => messages.push(data)};}},
    registerProcessor: (_, type) => Type = type,
  });
  return {node: new Type({processorOptions: {maxFrames: limit}}), messages};
}
function browser(getUserMedia = async stream => stream, options = {}) {
  let stopped = 0, closed = 0, constraints, ticker, elapsed = 0;
  const track = {enabled: true, muted: false, readyState: 'live', stop() {stopped++;}, onended: null};
  const stream = {getTracks: () => [track]};
  const states = [], errors = [], completed = [], levels = [], signals = [];
  const nodes = [];
  class Node {
    constructor() {this.port = {postMessage() {}, close() {}}; nodes.push(this);}
    connect() {} disconnect() {}
  }
  const sandbox = {
    Blob, setInterval: fn => {ticker = fn; return 1;}, clearInterval: () => {ticker = null;}, setTimeout, clearTimeout,
    Date: class extends Date {static now() {return elapsed;}},
    isSecureContext: true,
    navigator: {mediaDevices: {getUserMedia: options => {constraints = options; return getUserMedia(stream);}}},
    AudioContext: class {
      constructor() {this.state = 'suspended'; this.sampleRate = 48000; this.audioWorklet = {addModule: async () => {await options.module?.(this, track);}};}
      async resume() {this.state = options.suspended ? 'suspended' : 'running';} async close() {closed++; this.state = 'closed';}
      createMediaStreamSource() {return new Node();}
      createAnalyser() {const n = new Node(); n.getFloatTimeDomainData = values => values.fill(0); return n;}
      createGain() {const n = new Node(); n.gain = {value: 1}; return n;}
    },
    AudioWorkletNode: Node,
  };
  vm.createContext(sandbox);
  vm.runInContext(recorderSource + '\nthis.Recorder = StudioRecorder; this.wav = pcmWav;', sandbox);
  const recorder = new sandbox.Recorder({state: s => states.push(s), level: v => levels.push(v), silence: v => signals.push(v), time() {},
    limit: options.limit, limitWarning: options.limitWarning,
    diagnostics: options.diagnostics, error: e => errors.push(e), complete: (...args) => completed.push(args)});
  return {sandbox, recorder, track, nodes, states, errors, completed, levels, signals, constraints: () => constraints, tick: ms => {elapsed = ms; ticker?.();}, stopped: () => stopped, closed: () => closed};
}

test('worklet downmixes, clips and quantizes signed PCM; flushes a partial final batch', () => {
  const {node, messages} = processor(99);
  node.process([[new Float32Array([-2, -.5, .5, 2]), new Float32Array([-2, .5, .5, 2])]]);
  assert.equal(messages.length, 0);
  node.port.onmessage({data: 'stop'});
  assert.deepEqual(Array.from(messages[0].pcm), [-32768, 0, 16384, 32767]);
  assert.equal(messages[1].type, 'stopped');
  assert.equal(messages[1].limited, false);
  node.port.onmessage({data: 'stop'});
  assert.equal(messages.length, 2);
});
test('worklet enforces exact frame budget inside a quantum', () => {
  const {node, messages} = processor(3);
  assert.equal(node.process([[new Float32Array(128).fill(.5)]]), false);
  assert.equal(messages[0].pcm.length, 3);
  assert.equal(messages[1].limited, true);
});
test('worklet preserves all frames across batch and quantum boundaries', () => {
  const {node, messages} = processor(9000);
  for (let i = 0; i < 35; i++) node.process([[new Float32Array(128).fill(.25)]]);
  node.port.onmessage({data: 'stop'});
  const samples = messages.filter(x => x.type === 'pcm').flatMap(x => Array.from(x.pcm));
  assert.equal(samples.length, 4480);
  assert.ok(samples.every(x => x === 8192));
});
test('WAV has valid little endian headers, native rate and exact sample payload', async () => {
  const {sandbox} = browser();
  const blob = sandbox.wav([new Int16Array([-32768, 0]), new Int16Array([32767])], 44100);
  const bytes = Buffer.from(await blob.arrayBuffer());
  assert.equal(bytes.toString('ascii', 0, 4), 'RIFF');
  assert.equal(bytes.toString('ascii', 8, 16), 'WAVEfmt ');
  assert.equal(bytes.readUInt32LE(4), bytes.length - 8);
  assert.equal(bytes.readUInt16LE(20), 1);
  assert.equal(bytes.readUInt16LE(22), 1);
  assert.equal(bytes.readUInt32LE(24), 44100);
  assert.equal(bytes.readUInt32LE(28), 88200);
  assert.equal(bytes.readUInt16LE(32), 2);
  assert.equal(bytes.readUInt16LE(34), 16);
  assert.equal(bytes.readUInt32LE(40), 6);
  assert.deepEqual([bytes.readInt16LE(44), bytes.readInt16LE(46), bytes.readInt16LE(48)], [-32768, 0, 32767]);
});
test('WAV rejects empty captures and unsupported sample rates', () => {
  const {sandbox} = browser();
  assert.throws(() => sandbox.wav([], 48000));
  assert.throws(() => sandbox.wav([new Int16Array(1)], 384000));
});
test('permission denial releases context and returns idle with a localized error', async () => {
  const b = browser(async () => {throw Object.assign(new Error(), {name: 'NotAllowedError'});});
  await b.recorder.start(30, 1000000);
  assert.equal(b.recorder.state, 'idle');
  assert.equal(b.closed(), 1);
  assert.match(b.errors[0], /اجازه/);
});
test('cancel during a pending permission request stops the late microphone stream', async () => {
  let resolve;
  const b = browser(stream => new Promise(r => {resolve = () => r(stream);}));
  const pending = b.recorder.start(30, 1000000);
  await new Promise(r => setImmediate(r));
  b.recorder.stop(); resolve(); await pending;
  assert.equal(b.recorder.state, 'idle');
  assert.equal(b.stopped(), 1);
  assert.equal(b.closed(), 1);
  assert.equal(b.completed.length, 0);
});
test('stop waits for worklet flush, then releases microphone and exports WAV', async () => {
  const b = browser(stream => stream);
  await b.recorder.start(30, 1000000);
  const node = b.recorder.node;
  b.recorder.stop();
  assert.equal(b.recorder.state, 'stopping');
  node.port.onmessage({data: {type: 'pcm', pcm: new Int16Array(480)}});
  node.port.onmessage({data: {type: 'stopped', limited: false}});
  assert.equal(b.recorder.state, 'idle');
  assert.equal(b.completed[0][0].size, 1004);
  assert.equal(b.completed[0][1], .01);
  assert.equal(b.stopped(), 1);
  assert.equal(b.closed(), 1);
});
test('track removal marks partial recording interrupted, preventing automatic submission', async () => {
  const b = browser(stream => stream);
  await b.recorder.start(30, 1000000);
  const node = b.recorder.node;
  b.track.onended();
  node.port.onmessage({data: {type: 'pcm', pcm: new Int16Array(48)}});
  node.port.onmessage({data: {type: 'stopped', limited: false}});
  assert.equal(b.completed[0][3], true);
  assert.equal(b.stopped(), 1);
});
test('processor failure closes all resources and returns idle', async () => {
  const b = browser(stream => stream);
  await b.recorder.start(30, 1000000);
  b.recorder.node.onprocessorerror();
  assert.equal(b.recorder.state, 'idle');
  assert.equal(b.stopped(), 1);
  assert.equal(b.errors.length, 1);
});

function interfaceHarness(options = {}) {
  const html = fs.readFileSync(path.join(root, 'studio.html'), 'utf8');
  const nodes = new Map();
  function element() {
    const classes = new Set(), attributes = {}, children = [], events = {};
    return {value: '', checked: false, disabled: false, files: [], style: {}, children, events, dataset: {}, attributes,
      classList: {add: x => classes.add(x), remove: x => classes.delete(x),
        toggle(x, on) {if (on) classes.add(x); else classes.delete(x);}, contains: x => classes.has(x)},
      setAttribute: (k, v) => attributes[k] = v, removeAttribute: k => delete attributes[k],
      replaceChildren() {children.length = 0;}, append: (...items) => children.push(...items),
      addEventListener: (name, fn) => events[name] = fn, querySelectorAll: () => children,
      pause() {this.paused = true;}, focus() {this.focused = true;}, select() {this.selected = true;}, scrollIntoView() {this.scrolled = true;}, click() {},
    };
  }
  for (const match of html.matchAll(/id="([^"]+)"/g)) {
    assert.ok(!nodes.has(match[1]), 'duplicate id: ' + match[1]);
    nodes.set(match[1], element());
  }
  nodes.get('auto-transcribe').checked = options.autoTranscribe ?? false;
  const requests = [], windowEvents = {};
  let callbacks, fakeRecorder, active = options.active || null, jobStatus = options.status || 'done', infoReads = 0;
  let savedDraft = options.savedDraft || {text: null, revision: 0, updated_at: null};
  const response = body => ({ok: true, status: 200, json: async () => body, arrayBuffer: async () => new ArrayBuffer(44)});
  const sandbox = {
    Blob, File, URLSearchParams, setTimeout: options.setTimeout || setTimeout, clearTimeout,
    URL: {createObjectURL: () => 'blob:test', revokeObjectURL() {}},
    document: {getElementById: id => {assert.ok(nodes.has(id), 'missing id: ' + id); return nodes.get(id);},
      querySelector: () => ({content: 'test-token'}), createElement: element},
    window: {addEventListener(name, fn) {windowEvents[name] = fn;}, confirm: () => options.confirm === true},
    localStorage: options.storage,
    navigator: {clipboard: options.clipboard},
    StudioRecorder: class {constructor(cb) {callbacks = cb; fakeRecorder = this; this.state = 'idle';} cancel() {}},
    fetch: async (url, fetchOptions) => {
      requests.push({url, options: fetchOptions});
      if (url === '/api/info') {
        if (++infoReads === options.releaseActiveAfter) active = null;
        return response({...options.info,models: [{id: 'real', installed: true}],
        max_bytes: 1000000, max_seconds: 3600, chunk_seconds: 20, active_job_id: active,
        jobs: options.jobs || (options.history ? [{id: 'job-1', status: jobStatus, created_at: '2026-10-23T12:00:00Z'}] : [])});
      }
      if (url.endsWith('/recovery')&&options.checkpoints)return response(options.recovery||{retry_available:true});
      if (url.endsWith('/partial')&&options.partial)return response(options.partial);
      if (url.endsWith('/audio')) {
        if (options.failAudio) throw new Error('audio offline');
        return {...response({}), blob: async () => {
          if (options.audioGate) await options.audioGate(url);
          return new Blob([new ArrayBuffer(44)], {type: 'audio/wav'});
        }};
      }
      if (url.endsWith('/draft')) {
        if(fetchOptions?.method==='PUT'&&options.failDraftSave)return {ok:false,status:409,json:async()=>({error:'Draft changed in another tab; reload saved draft'})};
        if (fetchOptions?.method === 'PUT') savedDraft = {...JSON.parse(fetchOptions.body), revision: savedDraft.revision + 1};
        return response(savedDraft);
      }
      if (url.endsWith('/cancel')) {active = null; jobStatus = 'cancelled'; return response({});}
      if (fetchOptions?.method === 'DELETE') return response({deleted: true});
      if (url.startsWith('/api/jobs?')) {
        if (options.failUpload) throw new Error('offline');
        return response({id: 'job-1'});
      }
      return response({checkpoints:options.checkpoints,routing:options.routing,mode:options.mode,id: url.split('/')[3] || 'job-1', status: jobStatus, files: options.exportFiles || {}, result: {
        model: {simulated: options.simulated === true}, display_text: 'سلام دنیا', raw_text: 'سلام دنیا',
        warnings: [], segments: [], audio: {duration_seconds: 1}, processing: {duration_seconds: 2}, ...options.result}});
    },
  };
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(path.join(root, 'drafts.js'), 'utf8'), sandbox);
  vm.runInContext(fs.readFileSync(path.join(root, 'workspace.js'), 'utf8'), sandbox);
  vm.runInContext(fs.readFileSync(path.join(root, 'studio.js'), 'utf8'), sandbox);
  return {nodes, requests, windowEvents, options, state: value => {fakeRecorder.state=value;callbacks.state(value);}, complete: (...args) => callbacks.complete(...args)};
}
test('recording completion submits native WAV automatically and shows returned text', async () => {
  const ui = interfaceHarness({autoTranscribe: true});
  await new Promise(r => setImmediate(r));
  ui.complete(new Blob(['wav'], {type: 'audio/wav'}), 1, false, false);
  await new Promise(r => setImmediate(r));
  const posted = ui.requests.find(r => r.url.startsWith('/api/jobs?'));
  assert.ok(posted);
  assert.equal(posted.options.body.type, 'audio/wav');
  assert.equal(posted.options.headers['X-PersianASR-Token'], 'test-token');
  assert.match(posted.url, /mode=auto/);
  assert.equal(ui.nodes.get('editor').value, 'سلام دنیا');
  assert.equal(ui.nodes.get('result').classList.contains('hidden'), false);
  assert.equal(ui.nodes.get('start').disabled, false);
});
test('review-first and interrupted capture never auto-submit audio', async () => {
  for (const interrupted of [false, true]) {
    const ui = interfaceHarness();
    await new Promise(r => setImmediate(r));
    ui.nodes.get('auto-transcribe').checked = interrupted;
    ui.complete(new Blob(['wav']), 1, false, interrupted);
    await new Promise(r => setImmediate(r));
    assert.equal(ui.requests.some(r => r.url.startsWith('/api/jobs?')), false);
    assert.equal(ui.nodes.get('save-recording').classList.contains('hidden'), false);
  }
});


test('explicit microphone selection uses exact device identity; default stays a browser choice', async () => {
  const b = browser();
  await b.recorder.start(30, 1000000, 'usb-mic');
  assert.equal(b.constraints().audio.deviceId.exact, 'usb-mic');
  b.recorder.cancel();
  await b.recorder.start(30, 1000000);
  assert.equal('deviceId' in b.constraints().audio, false);
  b.recorder.cancel();
});

test('meter measures saved PCM and retains nonzero audio in the downloaded WAV', async () => {
  const b = browser();
  await b.recorder.start(30, 1000000);
  const node = b.recorder.node;
  node.port.onmessage({data: {type: 'pcm', pcm: new Int16Array([16384, -16384])}});
  b.tick(100);
  assert.equal(b.levels.at(-1), .5);
  b.recorder.stop();
  node.port.onmessage({data: {type: 'stopped', limited: false}});
  const bytes = Buffer.from(await b.completed[0][0].arrayBuffer());
  assert.equal(bytes.readInt16LE(44), 16384);
  assert.equal(bytes.readInt16LE(46), -16384);
  assert.equal(b.completed[0][4].digitalSilence, false);
});

test('digital silence is diagnosed, retained for inspection and distinguished from quiet audio', async () => {
  for (const value of [0, 1]) {
    const b = browser();
    await b.recorder.start(30, 1000000);
    const node = b.recorder.node;
    node.port.onmessage({data: {type: 'pcm', pcm: new Int16Array(480).fill(value)}});
    b.tick(3100);
    assert.equal(b.signals.includes(true), value === 0);
    b.recorder.stop();
    node.port.onmessage({data: {type: 'stopped', limited: false}});
    assert.equal(b.completed[0][4].digitalSilence, value === 0);
    assert.equal(b.completed[0][0].size, 1004);
  }
});

test('silence warning clears when a real PCM signal arrives', async () => {
  const b = browser();
  await b.recorder.start(30, 1000000);
  b.recorder.node.port.onmessage({data: {type: 'pcm', pcm: new Int16Array(48)}});
  b.tick(3100);
  b.recorder.node.port.onmessage({data: {type: 'pcm', pcm: new Int16Array([100])}});
  assert.deepEqual(b.signals, [true, false]);
  b.recorder.cancel();
});

test('missing worklet frames fail visibly and release microphone resources', async () => {
  const b = browser();
  await b.recorder.start(30, 1000000);
  b.tick(3100);
  assert.equal(b.recorder.state, 'idle');
  assert.equal(b.errors.length, 1);
  assert.equal(b.completed.length, 0);
  assert.equal(b.stopped(), 1);
  assert.equal(b.closed(), 1);
});

test('silent recording cannot auto-submit or enable manual transcription', async () => {
  const ui = interfaceHarness({autoTranscribe: true});
  await new Promise(r => setImmediate(r));
  ui.complete(new Blob(['wav']), 1, false, false, {digitalSilence: true});
  await new Promise(r => setImmediate(r));
  assert.equal(ui.requests.some(r => r.url.startsWith('/api/jobs?')), false);
  assert.equal(ui.nodes.get('start').disabled, true);
  assert.equal(ui.nodes.get('save-recording').classList.contains('hidden'), false);
  assert.match(ui.nodes.get('status').textContent, /میکروفن/);
  ui.complete(new Blob(['audible']), 1, false, false, {digitalSilence: false});
  await new Promise(r => setImmediate(r));
  assert.equal(ui.requests.some(r => r.url.startsWith('/api/jobs?')), true);
});


test('reloading Studio opens saved history and restores its durable draft', async () => {
  const ui = interfaceHarness({history: true, savedDraft: {text: 'متن بازیابی‌شده', revision: 2}});
  await new Promise(r => setImmediate(r));
  assert.equal(ui.nodes.get('editor').value, 'متن بازیابی‌شده');
  assert.equal(ui.nodes.get('result').classList.contains('hidden'), false);
  assert.equal(ui.requests.some(r => r.url === '/api/jobs/job-1/draft'), true);
});

test('editing in Studio sends a revision-checked draft instead of changing model exports', async () => {
  const ui = interfaceHarness({history: true});await new Promise(r => setImmediate(r));
  ui.nodes.get('editor').value = 'متن ویرایش‌شده';ui.nodes.get('editor').events.input();
  ui.nodes.get('save-draft').events.click();await new Promise(r => setImmediate(r));
  const saved = ui.requests.find(r => r.options?.method === 'PUT');
  assert.equal(saved.url, '/api/jobs/job-1/draft');
  assert.deepEqual(JSON.parse(saved.options.body), {text: 'متن ویرایش‌شده', revision: 0, title: null, segment_texts: null});
  assert.equal(saved.options.headers['X-PersianASR-Token'], 'test-token');
  assert.equal(ui.nodes.get('raw').textContent, 'سلام دنیا');
});

test('active work is reattached after reload and can be cancelled from the page', async () => {
  const ui = interfaceHarness({history: true, active: 'job-1', status: 'running'});
  await new Promise(r => setImmediate(r));
  assert.equal(ui.nodes.get('cancel-job').classList.contains('hidden'), false);
  await ui.nodes.get('cancel-job').events.click();await new Promise(r => setImmediate(r));
  assert.equal(ui.requests.some(r => r.url === '/api/jobs/job-1/cancel' && r.options.method === 'POST'), true);
  assert.match(ui.nodes.get('status').textContent, /لغو/);
  assert.equal(ui.nodes.get('retry-job').classList.contains('hidden'), false);
});

test('deleting history requires an explicit confirmation', async () => {
  for (const confirm of [false, true]) {
    const ui = interfaceHarness({history: true, confirm});await new Promise(r => setImmediate(r));
    await ui.nodes.get('delete-job').events.click();await new Promise(r => setImmediate(r));
    assert.equal(ui.requests.some(r => r.options?.method === 'DELETE'), confirm);
  }
});

test('context suspended during setup is resumed before recording; persistent suspension fails', async () => {
  const b = browser(undefined, {module: context => {context.state = 'suspended';}});
  await b.recorder.start(30, 1000000);
  assert.equal(b.recorder.context.state, 'running');
  b.recorder.cancel();
  const stuck = browser(undefined, {suspended: true});
  await stuck.recorder.start(30, 1000000);
  assert.equal(stuck.recorder.state, 'idle');
  assert.equal(stuck.stopped(), 1);
  assert.equal(stuck.closed(), 1);
  assert.match(stuck.errors[0], /مرورگر/);
});

test('device ending while the worklet loads never enters recording', async () => {
  const b = browser(undefined, {module: (_, track) => {track.readyState = 'ended';}});
  await b.recorder.start(30, 1000000);
  assert.equal(b.recorder.state, 'idle');
  assert.equal(b.states.includes('recording'), false);
  assert.equal(b.stopped(), 1);
});

test('cancel during worklet setup cannot revive a stale capture after a new start', async () => {
  let release, first = true;
  const b = browser(undefined, {module: async () => {
    if (first) {first = false; await new Promise(r => {release = r;});}
  }});
  const initial = b.recorder.start(30, 1000000);
  await new Promise(r => setImmediate(r));
  b.recorder.cancel();
  await b.recorder.start(30, 1000000);
  const node = b.recorder.node;
  release(); await initial;
  assert.equal(b.recorder.node, node);
  assert.equal(b.recorder.state, 'recording');
  b.recorder.cancel();
});

test('PCM stall after a signal stops capture and retains partial audio without auto-submit', async () => {
  const b = browser();await b.recorder.start(30, 1000000);
  const node = b.recorder.node;
  node.port.onmessage({data: {type: 'pcm', pcm: new Int16Array([100, -100])}});
  b.tick(3100);
  assert.equal(b.recorder.state, 'stopping');
  node.port.onmessage({data: {type: 'stopped', limited: false}});
  assert.equal(b.completed[0][3], true);
  assert.equal(b.completed[0][4].digitalSilence, false);
  assert.equal(b.stopped(), 1);
});

test('empty worklet batches are not samples and immediate stop reports no PCM distinctly', async () => {
  const b = browser();await b.recorder.start(30, 1000000);
  const node = b.recorder.node;
  node.port.onmessage({data: {type: 'pcm', pcm: new Int16Array()}});
  b.recorder.stop();node.port.onmessage({data: {type: 'stopped', limited: false}});
  assert.equal(b.completed.length, 0);
  assert.match(b.errors[0], /نمونه/);
  assert.equal(b.recorder.state, 'idle');
});

test('diagnostics summarize actual PCM without recording samples or device identifiers', async () => {
  const summaries = [];
  const b = browser(undefined, {diagnostics: data => summaries.push(data)});
  await b.recorder.start(30, 1000000, 'private-id');
  const node = b.recorder.node;
  node.port.onmessage({data: {type: 'pcm', pcm: new Int16Array([16384, -16384])}});
  b.recorder.stop();node.port.onmessage({data: {type: 'stopped', limited: false}});
  const d = summaries.at(-1);
  assert.equal(d.samples, 2);assert.equal(d.batches, 1);
  assert.equal(d.rms, .5);assert.equal(d.peak, .5);assert.equal(d.wavBytes, 48);
  assert.equal(d.permission, 'granted');assert.equal(d.track.state, 'live');
  assert.equal(JSON.stringify(summaries).includes('private-id'), false);
  assert.equal('pcm' in d, false);
});

test('uploaded file validation preserves the previous source and editor on unsupported input', async () => {
  const ui = interfaceHarness({history: true});await new Promise(r => setImmediate(r));
  ui.nodes.get('audio-file').files = [new File(['audio'], 'valid.wav')];
  ui.nodes.get('audio-file').events.change();
  const preview = ui.nodes.get('file-info').textContent;
  for (const file of [new File(['mp3'], 'wrong.mp3'), new File([], 'empty.wav')]) {
    ui.nodes.get('audio-file').files = [file];ui.nodes.get('audio-file').events.change();
    assert.equal(ui.nodes.get('file-info').textContent, preview);
    assert.equal(ui.nodes.get('editor').value, 'سلام دنیا');
    assert.match(ui.nodes.get('status').textContent, /حفظ/);
  }
});

test('upload network failure preserves the current editor, source preview and retry action', async () => {
  const ui = interfaceHarness({history: true, failUpload: true, autoTranscribe: true});await new Promise(r => setImmediate(r));
  ui.nodes.get('editor').value = 'ویرایش خصوصی';ui.nodes.get('editor').events.input();
  ui.complete(new Blob(['wav'], {type:'audio/wav'}), 1, false, false);
  await new Promise(r => setImmediate(r));
  assert.equal(ui.nodes.get('editor').value, 'ویرایش خصوصی');
  assert.equal(ui.nodes.get('result').classList.contains('hidden'), false);
  assert.equal(ui.nodes.get('source-preview').classList.contains('hidden'), false);
  assert.equal(ui.nodes.get('start').disabled, false);
  assert.match(ui.nodes.get('status').textContent, /حفظ/);
});

test('no device, busy device and stale device failures release resources with distinct guidance', async () => {
  for (const [name, message] of [['NotFoundError', /پیدا/], ['NotReadableError', /اتصال/], ['OverconstrainedError', /تازه/]]) {
    const b = browser(async () => {throw Object.assign(new Error(), {name});});
    await b.recorder.start(30, 1000000, 'stale');
    assert.equal(b.recorder.state, 'idle');assert.equal(b.closed(), 1);
    assert.match(b.errors[0], message);
  }
});

test('WAV assembly failure releases tracks and reports encoding rather than capture success', async () => {
  const b = browser();await b.recorder.start(30, 1000000);
  const node = b.recorder.node;
  node.port.onmessage({data:{type:'pcm',pcm:new Int16Array([200])}});
  b.sandbox.Blob = class {constructor() {throw new Error('allocation failed');}};
  b.recorder.stop();node.port.onmessage({data:{type:'stopped',limited:false}});
  assert.equal(b.completed.length, 0);assert.equal(b.stopped(), 1);
  assert.equal(b.recorder.state, 'idle');assert.match(b.errors[0], /WAV/);
});

test('terminal status keeps reconciling until model cleanup releases the active slot', async () => {
  const pending = [];
  const ui = interfaceHarness({history:true, active:'job-1', status:'cancelled',
    releaseActiveAfter:3, setTimeout:fn=>{pending.push(fn);return 1;}});
  await new Promise(r=>setImmediate(r));
  assert.equal(ui.nodes.get('retry-job').disabled, true);
  assert.equal(pending.length, 1);
  await pending.shift()();await new Promise(r=>setImmediate(r));
  assert.equal(ui.nodes.get('retry-job').disabled, false);
  assert.equal(ui.nodes.get('cancel-job').classList.contains('hidden'), true);
  assert.equal(pending.length, 0);
});

test('review-first is the default and does not start expensive inference', async () => {
  const html = fs.readFileSync(path.join(root, 'studio.html'), 'utf8');
  assert.doesNotMatch(html.match(/<input id="auto-transcribe"[^>]*>/)[0], /checked/);
  const ui = interfaceHarness();await new Promise(r => setImmediate(r));
  ui.complete(new Blob(['speech']), 2, false, false);
  await new Promise(r => setImmediate(r));
  assert.equal(ui.requests.some(r => r.url.startsWith('/api/jobs?')), false);
  assert.equal(ui.nodes.get('start').disabled, false);
  await ui.nodes.get('start').events.click();await new Promise(r => setImmediate(r));
  assert.equal(ui.requests.some(r => r.url.startsWith('/api/jobs?')), true);
});

test('single WAV drop shares picker validation and rejects multi-file replacement', async () => {
  const ui = interfaceHarness();await new Promise(r => setImmediate(r));
  const drop = files => ui.nodes.get('drop-zone').events.drop({preventDefault() {}, dataTransfer: {files}});
  const source = new File(['wave'], 'جلسه.wav');
  drop([source]);
  assert.match(ui.nodes.get('file-info').textContent, /جلسه.wav/);
  for (const files of [[new File(['bad'], 'bad.mp3')], [], [source, source]]) {
    drop(files);assert.match(ui.nodes.get('file-info').textContent, /جلسه.wav/);
  }
  await ui.nodes.get('start').events.click();await new Promise(r => setImmediate(r));
  assert.equal(ui.requests.find(r => r.url.startsWith('/api/jobs?')).options.body, source);
});

test('drop cannot replace input while a job owns the active slot', async () => {
  const ui = interfaceHarness({history: true, active: 'job-1', status: 'running', setTimeout:()=>1});
  await new Promise(r => setImmediate(r));
  ui.nodes.get('drop-zone').events.drop({preventDefault() {}, dataTransfer:{files:[new File(['wav'],'blocked.wav')]}});
  assert.equal(ui.nodes.get('file-info').textContent, undefined);
  assert.match(ui.nodes.get('status').textContent, /قابل تغییر نیست/);
  assert.equal(ui.nodes.get('start').disabled, true);
});

test('keyboard tabs expose the selected pane and settings navigation expands controls', async () => {
  const ui = interfaceHarness();await new Promise(r => setImmediate(r));
  const key = key => ({key,preventDefault() {}});
  ui.nodes.get('tab-upload').events.keydown(key('End'));
  assert.equal(ui.nodes.get('tab-record').attributes['aria-selected'], true);
  assert.equal(ui.nodes.get('upload-pane').classList.contains('hidden'), true);
  assert.equal(ui.nodes.get('tab-record').focused, true);
  ui.nodes.get('tab-record').events.keydown(key('Home'));
  assert.equal(ui.nodes.get('tab-upload').tabIndex, 0);
  assert.match(fs.readFileSync(path.join(root,'studio.html'),'utf8'),/<details id="settings"[^>]*><summary id="settings-link">/);
});

test('recording controls lock file selection and expose permission and stopping states', async () => {
  const ui = interfaceHarness();await new Promise(r => setImmediate(r));
  for (const state of ['requesting','recording','stopping']) {
    ui.state(state);
    assert.equal(ui.nodes.get('record-start').classList.contains('hidden'), true);
    assert.equal(ui.nodes.get('record-stop').classList.contains('hidden'), false);
    assert.equal(ui.nodes.get('audio-file').disabled, true);
  }
  assert.equal(ui.nodes.get('record-stop').disabled, true);
  ui.state('idle');assert.equal(ui.nodes.get('audio-file').disabled, false);
});

test('selected history is marked and reopening audio leaves the upload source separate', async () => {
  const ui = interfaceHarness({history: true});await new Promise(r => setImmediate(r));
  const selected = ui.nodes.get('history').children[0];
  assert.equal(selected.attributes['aria-current'], 'true');
  assert.match(selected.children[0].textContent, /گفتار/);
  assert.equal(ui.nodes.get('result-player').src, 'blob:test');
  assert.equal(ui.nodes.get('player').src, undefined);
  assert.equal(ui.nodes.get('start').disabled, true);
  assert.ok(ui.requests.some(r => r.url === '/api/jobs/job-1/audio'));
});

test('late audio from another job cannot replace the selected review audio', async () => {
  let release;
  const ui = interfaceHarness({jobs:[{id:'older',status:'done'},{id:'latest',status:'done'}],
    audioGate: url => url.includes('latest') ? new Promise(r => {release=r;}) : Promise.resolve()});
  await new Promise(r => setImmediate(r));
  ui.nodes.get('history').children[1].events.click();await new Promise(r => setImmediate(r));
  release();await new Promise(r => setImmediate(r));
  assert.equal(ui.nodes.get('history').children[1].attributes['aria-current'], 'true');
  assert.equal(ui.nodes.get('editor').value, 'سلام دنیا');
  assert.equal(ui.nodes.get('result-player').classList.contains('hidden'), false);
  assert.equal(ui.nodes.get('review').focused, true);
  assert.equal(ui.nodes.get('review').scrolled, true);
});

test('audio load failure offers recovery while keeping the transcript editable', async () => {
  const ui = interfaceHarness({history: true, failAudio: true});await new Promise(r => setImmediate(r));
  assert.equal(ui.nodes.get('reload-audio').classList.contains('hidden'), false);
  assert.equal(ui.nodes.get('editor').value, 'سلام دنیا');
  ui.options.failAudio = false;await ui.nodes.get('reload-audio').events.click();
  await new Promise(r => setImmediate(r));
  assert.equal(ui.nodes.get('result-player').classList.contains('hidden'), false);
});

test('exports disclose absent alignment and expose only backend-provided formats', async () => {
  const ui = interfaceHarness({history: true,exportFiles:{txt:'original.txt',json:'original.json'}});
  await new Promise(r => setImmediate(r));
  assert.equal(ui.nodes.get('downloads').children.length, 2);
  assert.match(ui.nodes.get('srt-help').textContent, /در دسترس نیست/);
  assert.equal(ui.nodes.get('downloads').children.some(b=>b.textContent.includes('SRT')), false);
  assert.match(ui.nodes.get('downloads').children[0].textContent, /اولیه/);
});

test('explicit save with no pending changes gives useful feedback', async () => {
  const ui = interfaceHarness({history: true});await new Promise(r => setImmediate(r));
  await ui.nodes.get('save-draft').events.click();
  assert.match(ui.nodes.get('draft-status').textContent, /ذخیره‌نشده‌ای ندارید/);
  assert.equal(ui.requests.some(r=>r.options?.method==='PUT'), false);
});

test('copy uses the edited transcript and preserves the simulated-result warning', async () => {
  for (const simulated of [false, true]) {
    const copied = [];
    const ui = interfaceHarness({history: true, simulated, clipboard: {
      writeText: async text => copied.push(text),
    }});
    await new Promise(r => setImmediate(r));
    const editor = ui.nodes.get('editor');
    editor.value = 'نسخهٔ ویرایش‌شدهٔ من';
    editor.events.input();
    assert.equal(ui.nodes.get('copy-text').disabled, false);
    await ui.nodes.get('copy-text').events.click();
    assert.deepEqual(copied, [
      (simulated ? '[SIMULATED — NOT SPEECH RECOGNITION]\n' : '') + editor.value,
    ]);
    assert.match(ui.nodes.get('copy-status').textContent, /کپی شد/);
    assert.equal(ui.nodes.get('raw').textContent, 'سلام دنیا');
  }
});

test('unavailable or rejected clipboard access selects the editor and explains manual copying', async () => {
  for (const clipboard of [undefined, {writeText: async () => {throw new Error('permission denied');}}]) {
    const ui = interfaceHarness({history: true, clipboard});
    await new Promise(r => setImmediate(r));
    ui.nodes.get('editor').value = 'متن محفوظ';
    await ui.nodes.get('copy-text').events.click();
    assert.equal(ui.nodes.get('editor').focused, true);
    assert.equal(ui.nodes.get('editor').selected, true);
    assert.equal(ui.nodes.get('editor').value, 'متن محفوظ');
    assert.match(ui.nodes.get('copy-status').textContent, /میان‌بر/);
    assert.doesNotMatch(ui.nodes.get('copy-status').textContent, /کپی شد/);
  }
});

test('library search matches Arabic keyboard variants and the displayed untitled name', async () => {
  const ui = interfaceHarness({jobs: [
    {id: 'job-1', title: 'ویرایشِ کوچک‌تر', status: 'done', created_at: '2026-10-23'},
    {id: 'job-2', status: 'done', created_at: '2026-10-24'},
  ]});
  await new Promise(r => setImmediate(r));
  const search = ui.nodes.get('history-search');
  for (const [query, id] of [['ويرايش كوچك تر', 'job-1'], ['گفتار', 'job-2']]) {
    search.value = query;
    search.events.input();
    assert.deepEqual(ui.nodes.get('history').children.map(b => b.dataset.jobId), [id]);
  }
});

test('journey follows input readiness, active processing and completed history', async () => {
  const assertStep = (ui, expected) => {
    ['journey-input', 'journey-process', 'journey-review'].forEach((id, index) => {
      const node = ui.nodes.get(id);
      assert.equal(node.classList.contains('active'), index === expected, id + ' active');
      assert.equal(node.classList.contains('complete'), index < expected, id + ' complete');
      assert.equal(node.attributes['aria-current'], index === expected ? 'step' : undefined, id + ' current');
    });
  };
  const input = interfaceHarness();
  await new Promise(r => setImmediate(r));
  assertStep(input, 0);
  assert.equal(input.nodes.get('copy-text').disabled, true);
  input.nodes.get('audio-file').files = [new File(['wave'], 'ready.wav')];
  input.nodes.get('audio-file').events.change();
  assertStep(input, 1);
  assert.equal(input.requests.some(r => r.url.startsWith('/api/jobs?')), false);

  const processing = interfaceHarness({history: true, active: 'job-1', status: 'running', setTimeout: () => 1});
  await new Promise(r => setImmediate(r));
  assertStep(processing, 1);
  assert.equal(processing.nodes.get('start').disabled, true);

  const completed = interfaceHarness({history: true});
  await new Promise(r => setImmediate(r));
  assertStep(completed, 2);
  assert.equal(completed.nodes.get('copy-text').disabled, false);
  const player = completed.nodes.get('result-player');
  player.paused = false;
  completed.nodes.get('new-session').events.click();
  assert.equal(player.paused, true);
  assertStep(completed, 0);
});


test('unsaved session title triggers unload protection until the shared draft save completes', async () => {
 const ui=interfaceHarness({history:true,setTimeout:()=>1});await new Promise(r=>setImmediate(r));
 ui.nodes.get('session-title').value='عنوان تازه';ui.nodes.get('session-title').events.input();
 let prevented=false;const event={preventDefault(){prevented=true;}};ui.windowEvents.beforeunload(event);
 assert.equal(prevented,true);assert.equal(event.returnValue,'');
 await ui.nodes.get('save-draft').events.click();prevented=false;ui.windowEvents.beforeunload({preventDefault(){prevented=true;}});
 assert.equal(prevented,false);
});

test('late result refresh cannot overwrite saved-workspace segment edits or original timings', async () => {
 const result={capabilities:{segment_timestamps:true},segments:[{start:0,end:.5,display_text:'سلام'},{start:.5,end:1,display_text:'دنیا'}]};
 const before=JSON.stringify(result);const ui=interfaceHarness({history:true,result,setTimeout:()=>1});await new Promise(r=>setImmediate(r));
 const input=ui.nodes.get('segment-list').children[0].children[2];input.value='سلام ویرایش';input.events.input();
 await ui.nodes.get('refresh-history').events.click();await new Promise(r=>setImmediate(r));
 assert.equal(ui.nodes.get('segment-list').children[0].children[2],input);
 assert.equal(input.value,'سلام ویرایش');assert.equal(ui.nodes.get('editor').value,'سلام ویرایش دنیا');
 assert.equal(JSON.stringify(result),before);
 await ui.nodes.get('save-draft').events.click();const request=ui.requests.filter(r=>r.options?.method==='PUT').at(-1);
 assert.deepEqual(JSON.parse(request.options.body).segment_texts,{'0':'سلام ویرایش','1':'دنیا'});
});


test('B1 automatic recording advertises the server duration before permission with no long checkbox',async()=>{
 const ui=interfaceHarness();await new Promise(r=>setImmediate(r));
 assert.match(ui.nodes.get('record-limit').textContent,/۳.*۶۰۰/);
 assert.match(ui.nodes.get('record-limit').textContent,/خودکار/);
 assert.doesNotMatch(fs.readFileSync(path.join(root,'studio.html'),'utf8'),/id="long-mode"/);
 assert.equal(ui.requests.some(r=>r.url.startsWith('/api/jobs?')),false);
});

test('conflict view inspects without replacing, offers clipboard fallback and requires confirmation',async()=>{
 const ui=interfaceHarness({history:true,failDraftSave:true,savedDraft:{text:'نسخه سرور',revision:1,title:'عنوان سرور'},setTimeout:()=>1});await new Promise(r=>setImmediate(r));
 ui.nodes.get('editor').value='ویرایش محلی';ui.nodes.get('editor').events.input();await ui.nodes.get('save-draft').events.click();
 assert.equal(ui.nodes.get('draft-status').dataset.state,'conflict');assert.equal(ui.nodes.get('draft-recovery').classList.contains('hidden'),false);
 await ui.nodes.get('inspect-draft').events.click();assert.equal(ui.nodes.get('saved-draft-text').value,'نسخه سرور');assert.equal(ui.nodes.get('editor').value,'ویرایش محلی');
 await ui.nodes.get('copy-current-draft').events.click();assert.equal(ui.nodes.get('whole-text-editor').open,true);assert.equal(ui.nodes.get('editor').selected,true);
 await ui.nodes.get('replace-draft').events.click();assert.equal(ui.nodes.get('editor').value,'ویرایش محلی');
 assert.equal(ui.nodes.get('draft-replace-confirm').classList.contains('hidden'),false);ui.nodes.get('cancel-draft-replace').events.click();assert.equal(ui.nodes.get('editor').value,'ویرایش محلی');
 await ui.nodes.get('replace-draft').events.click();await ui.nodes.get('confirm-draft-replace').events.click();assert.equal(ui.nodes.get('editor').value,'نسخه سرور');
 assert.equal(ui.nodes.get('session-title').value,'عنوان سرور');assert.equal(ui.nodes.get('draft-status').dataset.state,'saved');
});

test('replacement confirmation cannot erase an edit made after inspecting the saved version',async()=>{
 const ui=interfaceHarness({history:true,savedDraft:{text:'نسخه سرور',revision:1},setTimeout:()=>1});await new Promise(r=>setImmediate(r));
 await ui.nodes.get('restore-draft').events.click();
 ui.nodes.get('editor').value='ویرایش پس از تأییدخواهی';ui.nodes.get('editor').events.input();
 await ui.nodes.get('confirm-draft-replace').events.click();
 assert.equal(ui.nodes.get('editor').value,'ویرایش پس از تأییدخواهی');assert.match(ui.nodes.get('draft-status').textContent,/ویرایش تازه/);
});


test('A1 profile default is explicit and submits profile identity instead of backend order', async () => {
 const ui=interfaceHarness({info:{default_file_profile:'turbo-gpu-strict',file_profiles:[
  {id:'small-gpu-strict',label:'Small GPU',available:true},
  {id:'turbo-gpu-strict',label:'Turbo GPU',available:true}]}});
 await new Promise(r=>setImmediate(r));
 assert.equal(ui.nodes.get('backend').value,'profile:turbo-gpu-strict');
 assert.match(ui.nodes.get('model-summary').textContent,/Turbo GPU/);
 ui.complete(new Blob(['speech']),2,false,false);
 await ui.nodes.get('start').events.click();await new Promise(r=>setImmediate(r));
 const req=ui.requests.find(r=>r.url.startsWith('/api/jobs?'));
 assert.equal(new URLSearchParams(req.url.split('?')[1]).get('profile'),'turbo-gpu-strict');
 assert.equal(new URLSearchParams(req.url.split('?')[1]).has('backend'),false);
});

test('A1 unavailable default stays selected and blocks submission without substituting Small',async()=>{
 const ui=interfaceHarness({info:{default_file_profile:'turbo-gpu-strict',file_profiles:[
  {id:'small-gpu-strict',label:'Small GPU',available:true},
  {id:'turbo-gpu-strict',label:'Turbo GPU',available:false,reason:'CUDA unavailable'}]}});
 await new Promise(r=>setImmediate(r));
 ui.complete(new Blob(['speech']),2,false,false);await new Promise(r=>setImmediate(r));
 assert.equal(ui.nodes.get('backend').value,'profile:turbo-gpu-strict');
 assert.equal(ui.nodes.get('start').disabled,true);
 assert.match(ui.nodes.get('model-summary').textContent,/CUDA unavailable/);
});


test('B1 ordinary recording retains more than 30 seconds and warns before the actual byte limit',async()=>{
 const limits=[],warnings=[];const b=browser(undefined,{limit:v=>limits.push(v),limitWarning:v=>warnings.push(v)});
 await b.recorder.start(3600,44+48000*70);
 assert.equal(limits[0].seconds,35);
 b.recorder.node.port.onmessage({data:{type:'pcm',pcm:new Int16Array(48000*32).fill(100)}});
 assert.equal(b.recorder.state,'recording');assert.equal(warnings.length,1);
 b.recorder.stop();b.recorder.node.port.onmessage({data:{type:'stopped',limited:false}});
 assert.equal(b.completed[0][1],32);assert.equal(b.completed[0][0].size,44+32*48000*2);
 assert.equal(b.stopped(),1);
});

test('B1 recorder uses exact native-rate chunk capacity without capping short calls below 30 seconds',async()=>{
 const limits=[];const b=browser(undefined,{limit:v=>limits.push(v)});
 await b.recorder.start(3600,100000000,'',{chunkSeconds:20,maxChunks:2});
 assert.equal(limits[0].seconds,40);b.recorder.cancel();
 await b.recorder.start(3600,100000000,'',{chunkSeconds:1,maxChunks:1});
 assert.equal(limits.at(-1).seconds,30);b.recorder.cancel();
});

test('B1 browser-recorded long audio submits auto and shows the validated server route',async()=>{
 const ui=interfaceHarness({routing:{requested_mode:'auto',resolved_mode:'long',duration_seconds:31,total_chunks:2}});await new Promise(r=>setImmediate(r));
 ui.complete(new Blob(['long wav'],{type:'audio/wav'}),31,false,false);
 await ui.nodes.get('start').events.click();await new Promise(r=>setImmediate(r));
 const request=ui.requests.find(x=>x.url.startsWith('/api/jobs?'));
 assert.equal(new URLSearchParams(request.url.split('?')[1]).get('mode'),'auto');
 assert.match(ui.nodes.get('processing-route').textContent,/بلند/);
 assert.match(ui.nodes.get('processing-route').textContent,/۳۱/);
});


test('B3 durable checkpoint counts and recovery blockers are explicit without success workspace',async()=>{
 const ui=interfaceHarness({status:'interrupted',history:true,checkpoints:{available:true,durable_chunks:2,total_chunks:3,reused_chunks:0},recovery:{retry_available:false,checkpoint_detail:'Source identity changed'}});
 await new Promise(r=>setImmediate(r));await new Promise(r=>setImmediate(r));
 assert.equal(ui.nodes.get('checkpoint-panel').classList.contains('hidden'),false);
 assert.match(ui.nodes.get('checkpoint-status').textContent,/۲.*۳/);
 assert.equal(ui.nodes.get('checkpoint-recovery').textContent,'Source identity changed');
 assert.equal(ui.nodes.get('retry-job').disabled,true);assert.equal(ui.nodes.get('result').classList.contains('hidden'),true);
 assert.equal(ui.nodes.get('show-partial').classList.contains('hidden'),false);
});

test('B3 partial viewer remains separate, read-only in markup, and never creates subtitle actions',async()=>{
 const partial={job_id:'job-1',complete:false,audio:{sample_rate:16000},source_verified:true,
  completed:[{start_frame:0,end_frame:320000}],missing:[{start_frame:320000,end_frame:720000}],chunks:[{transcript:{raw_text:'متن ناقص محفوظ'}}]};
 const ui=interfaceHarness({status:'failed',history:true,checkpoints:{available:true,durable_chunks:1,total_chunks:3},partial});
 await new Promise(r=>setImmediate(r));await new Promise(r=>setImmediate(r));await ui.nodes.get('show-partial').events.click();
 assert.equal(ui.nodes.get('partial-text').value,'متن ناقص محفوظ');assert.match(ui.nodes.get('partial-coverage').textContent,/20.00.*45.00/);
 assert.match(fs.readFileSync(path.join(root,'studio.html'),'utf8'),/id="partial-text" readonly/);
 assert.equal(ui.nodes.get('partial-result').classList.contains('hidden'),false);
 assert.equal(ui.requests.some(r=>r.url.includes('/subtitles/')),false);assert.equal(ui.nodes.get('retry-job').disabled,false);
});

test('B3 completed inference awaiting storage is distinct from durable count',async()=>{
 const ui=interfaceHarness({status:'running',active:'job-1',checkpoints:{available:true,durable_chunks:1,total_chunks:3,activity:{index:1,phase:'committing'}},setTimeout:()=>0});
 await new Promise(r=>setImmediate(r));assert.match(ui.nodes.get('checkpoint-status').textContent,/تشخیص انجام شد.*تأیید ذخیره/);
 assert.match(ui.nodes.get('checkpoint-status').textContent,/۱.*۳/);
});
