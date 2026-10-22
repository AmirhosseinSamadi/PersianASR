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
function browser(getUserMedia = async stream => stream) {
  let stopped = 0, closed = 0;
  const track = {stop() {stopped++;}, onended: null};
  const stream = {getTracks: () => [track]};
  const states = [], errors = [], completed = [];
  const nodes = [];
  class Node {
    constructor() {this.port = {postMessage() {}, close() {}}; nodes.push(this);}
    connect() {} disconnect() {}
  }
  const sandbox = {
    Blob, setInterval, clearInterval, setTimeout, clearTimeout,
    isSecureContext: true,
    navigator: {mediaDevices: {getUserMedia: () => getUserMedia(stream)}},
    AudioContext: class {
      constructor() {this.sampleRate = 48000; this.audioWorklet = {addModule: async () => {}};}
      async resume() {} async close() {closed++;}
      createMediaStreamSource() {return new Node();}
      createAnalyser() {const n = new Node(); n.getFloatTimeDomainData = values => values.fill(0); return n;}
      createGain() {const n = new Node(); n.gain = {value: 1}; return n;}
    },
    AudioWorkletNode: Node,
  };
  vm.createContext(sandbox);
  vm.runInContext(recorderSource + '\nthis.Recorder = StudioRecorder; this.wav = pcmWav;', sandbox);
  const recorder = new sandbox.Recorder({state: s => states.push(s), level() {}, time() {},
    error: e => errors.push(e), complete: (...args) => completed.push(args)});
  return {sandbox, recorder, track, nodes, states, errors, completed, stopped: () => stopped, closed: () => closed};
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

function interfaceHarness() {
  const html = fs.readFileSync(path.join(root, 'studio.html'), 'utf8');
  const nodes = new Map();
  function element() {
    const classes = new Set(), attributes = {}, children = [], events = {};
    return {value: '', checked: false, disabled: false, files: [], style: {}, children, events,
      classList: {add: x => classes.add(x), remove: x => classes.delete(x),
        toggle(x, on) {if (on) classes.add(x); else classes.delete(x);}, contains: x => classes.has(x)},
      setAttribute: (k, v) => attributes[k] = v, removeAttribute: k => delete attributes[k],
      replaceChildren() {children.length = 0;}, append: x => children.push(x),
      addEventListener: (name, fn) => events[name] = fn, querySelectorAll: () => children,
      pause() {}, focus() {}, click() {},
    };
  }
  for (const match of html.matchAll(/id="([^"]+)"/g)) {
    assert.ok(!nodes.has(match[1]), 'duplicate id: ' + match[1]);
    nodes.set(match[1], element());
  }
  nodes.get('auto-transcribe').checked = true;
  const requests = [];
  let callbacks;
  const response = body => ({ok: true, json: async () => body});
  const sandbox = {
    Blob, File, URLSearchParams, setTimeout, clearTimeout,
    URL: {createObjectURL: () => 'blob:test', revokeObjectURL() {}},
    document: {getElementById: id => {assert.ok(nodes.has(id), 'missing id: ' + id); return nodes.get(id);},
      querySelector: () => ({content: 'test-token'}), createElement: element},
    window: {addEventListener() {}},
    StudioRecorder: class {constructor(cb) {callbacks = cb; this.state = 'idle';} cancel() {}},
    fetch: async (url, options) => {
      requests.push({url, options});
      if (url === '/api/info') return response({models: [{id: 'real', installed: true}],
        max_bytes: 1000000, max_seconds: 3600, chunk_seconds: 20, jobs: []});
      if (url.startsWith('/api/jobs?')) return response({id: 'job-1'});
      return response({id: 'job-1', status: 'done', files: {}, result: {
        model: {simulated: false}, display_text: 'سلام دنیا', raw_text: 'سلام دنیا',
        warnings: [], segments: [], audio: {duration_seconds: 1}, processing: {duration_seconds: 2}}});
    },
  };
  vm.createContext(sandbox);
  vm.runInContext(html.split('<script>')[1].split('</script>')[0], sandbox);
  return {nodes, requests, complete: (...args) => callbacks.complete(...args)};
}
test('recording completion submits native WAV automatically and shows returned text', async () => {
  const ui = interfaceHarness();
  await new Promise(r => setImmediate(r));
  ui.complete(new Blob(['wav'], {type: 'audio/wav'}), 1, false, false);
  await new Promise(r => setImmediate(r));
  const posted = ui.requests.find(r => r.url.startsWith('/api/jobs?'));
  assert.ok(posted);
  assert.equal(posted.options.body.type, 'audio/wav');
  assert.equal(posted.options.headers['X-PersianASR-Token'], 'test-token');
  assert.match(posted.url, /mode=short/);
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
