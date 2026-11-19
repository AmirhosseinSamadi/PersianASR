/* Simulated local API/storage: never records audio or establishes browser acceptance. */
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../src/persianasr/drafts.js'), 'utf8');
function backend() {
  const cache = new Map();
  return {text: null, revision: 0, cache, requests: [],
    storage: {getItem: k => cache.get(k) ?? null, setItem: (k,v) => cache.set(k,v), removeItem: k => cache.delete(k)}};
}
function client(server, options = {}) {
  const changes = [], statuses = [], timers = new Map();
  let timer = 0;
  const sandbox = {setTimeout: fn => {timers.set(++timer, fn); return timer;}, clearTimeout: id => timers.delete(id)};
  vm.createContext(sandbox);vm.runInContext(source + '\nthis.Drafts=StudioDrafts;', sandbox);
  const api = async (url, request = {}) => {
    server.requests.push({url, ...request});
    if (options.gate) await options.gate(request);
    if (options.offline) throw new Error('offline');
    if (request.method === 'PUT') {
      const value = JSON.parse(request.body);
      if (value.revision !== server.revision) throw Object.assign(new Error('conflict'), {status: 409});
      server.text = value.text; server.revision++;
      server.title = value.title ?? null; server.segment_texts = value.segment_texts ?? null;
    }
    return {json: async () => ({text: server.text, revision: server.revision, updated_at: 'test', title:server.title??null,segment_texts:server.segment_texts??null})};
  };
  const drafts = new sandbox.Drafts({api, storage: options.storage ?? server.storage,
    changed: (id, entry, apply) => changes.push({id, text: entry.text, apply}),
    status: (id, text, error) => statuses.push({id, text, error})});
  return {drafts, changes, statuses, timers, options};
}

test('stored empty draft survives reload rather than reverting to original transcription', async () => {
  const server = backend(), a = client(server);
  await a.drafts.load('job', 'original');a.drafts.edit('job', '');
  assert.equal(await a.drafts.save('job'), true);
  const b = client(server);await b.drafts.load('job', 'original');
  assert.equal(b.changes.at(-1).text, '');assert.equal(server.revision, 1);
  assert.equal(b.drafts.pending(), false);
});

test('unsaved local text is recovered after reload and can be saved', async () => {
  const server = backend(), a = client(server);
  await a.drafts.load('job', 'original');a.drafts.edit('job', 'new local words');
  const b = client(server);await b.drafts.load('job', 'original');
  assert.equal(b.changes.at(-1).text, 'new local words');
  await b.drafts.save('job');assert.equal(server.text, 'new local words');
});

test('two tabs cannot silently overwrite a newer server draft', async () => {
  const server = backend(), a = client(server), b = client(server);
  await Promise.all([a.drafts.load('job', 'raw'), b.drafts.load('job', 'raw')]);
  a.drafts.edit('job', 'first');b.drafts.edit('job', 'second');
  await a.drafts.save('job');
  assert.equal(JSON.parse(server.cache.get('persianasr:draft:job')).text, 'second');
  assert.equal(await b.drafts.save('job'), false);
  assert.equal(server.text, 'first');assert.equal(b.drafts.entries.get('job').text, 'second');
  assert.equal(b.statuses.at(-1).error, true);
  await b.drafts.restore('job');assert.equal(b.changes.at(-1).text, 'first');
});

test('a failed save retains text locally until connectivity returns', async () => {
  const server = backend(), a = client(server);
  await a.drafts.load('job', 'raw');a.drafts.edit('job', 'keep me');
  a.options.offline = true;assert.equal(await a.drafts.save('job'), false);
  assert.equal(a.drafts.pending(), true);assert.equal(server.text, null);
  assert.equal(JSON.parse(server.cache.get('persianasr:draft:job')).text, 'keep me');
  a.options.offline = false;await a.drafts.save('job');
  assert.equal(server.text, 'keep me');assert.equal(a.drafts.pending(), false);
});

test('editing during a save serializes the next version without losing newer text', async () => {
  const server = backend(), a = client(server);
  await a.drafts.load('job', 'raw');a.drafts.edit('job', 'one');
  let release;
  a.options.gate = request => request.method === 'PUT' ? new Promise(r => {release=r;}) : Promise.resolve();
  const pending = a.drafts.save('job');await Promise.resolve();
  a.drafts.edit('job', 'two');release();await pending;
  a.options.gate = null;await a.drafts.save('job');
  assert.equal(server.text, 'two');assert.equal(server.revision, 2);assert.equal(a.drafts.pending(), false);
});

test('drafts for different jobs remain separate while switching views', async () => {
  const server = backend(), a = client(server);
  await a.drafts.load('a', 'original a');await a.drafts.load('b', 'original b');
  a.drafts.edit('a', 'edited a');a.drafts.edit('b', 'edited b');
  await a.drafts.load('a', 'raw a');assert.equal(a.changes.at(-1).text, 'edited a');
  assert.equal(JSON.parse(server.cache.get('persianasr:draft:b')).text, 'edited b');
});

test('an unavailable browser cache does not prevent durable server saves', async () => {
  const server = backend(), a = client(server, {storage: {getItem() {throw Error();}, setItem() {throw Error();}, removeItem() {throw Error();}}});
  await a.drafts.load('job', 'raw');a.drafts.edit('job', 'durable');
  await a.drafts.save('job');assert.equal(server.text, 'durable');assert.equal(a.drafts.pending(), false);
});

test('late restore response cannot overwrite typing performed after the request', async () => {
  const server = backend(), a = client(server);await a.drafts.load('job', 'raw');
  let release;a.options.gate = () => new Promise(r => {release=r;});
  const pending = a.drafts.restore('job');await Promise.resolve();
  a.drafts.edit('job', 'latest typing');release();await pending;
  assert.equal(a.drafts.entries.get('job').text, 'latest typing');
});

test('deleting a job during an in-flight save does not recreate its local rescue', async () => {
  const server = backend(), a = client(server);await a.drafts.load('job', 'raw');a.drafts.edit('job', 'edited');
  let release;a.options.gate = () => new Promise(r => {release=r;});
  const pending = a.drafts.save('job');await Promise.resolve();a.drafts.forget('job');release();await pending;
  assert.equal(server.cache.has('persianasr:draft:job'), false);assert.equal(a.drafts.entries.has('job'), false);
});


test('initial draft-load failure can recover on save without discarding local typing', async () => {
  const server = backend(), a = client(server, {offline: true});
  await a.drafts.load('job', 'raw');a.drafts.edit('job', 'typed offline');
  a.options.offline = false;
  assert.equal(await a.drafts.save('job'), true);
  assert.equal(server.text, 'typed offline');
});


test('title and per-segment edits survive save/reopen as one revision', async () => {
 const server=backend(),a=client(server);await a.drafts.load('job','سلام دنیا');
 a.drafts.edit('job','ویرایش دنیا',{'0':'ویرایش','1':'دنیا'});a.drafts.title('job','مصاحبه');
 await a.drafts.save('job');const b=client(server);await b.drafts.load('job','سلام دنیا');
 assert.equal(b.drafts.entries.get('job').title,'مصاحبه');assert.equal(b.drafts.entries.get('job').segment_texts['0'],'ویرایش');
 assert.equal(b.drafts.entries.get('job').revision,1);
});

test('rescue protects another tab title even when both transcript texts are identical', async () => {
 const server=backend(),a=client(server),b=client(server);await a.drafts.load('job','متن');await b.drafts.load('job','متن');
 a.drafts.title('job','عنوان یک');b.drafts.title('job','عنوان دو');await a.drafts.save('job');
 assert.equal(JSON.parse(server.cache.get('persianasr:draft:job')).title,'عنوان دو');
 assert.equal(await b.drafts.save('job'),false);assert.equal(b.drafts.entries.get('job').title,'عنوان دو');
});

test('whole-text editing invalidates the segment overlay instead of inventing alignment', async () => {
 const server=backend(),a=client(server);await a.drafts.load('job','متن');a.drafts.edit('job','بخش',{'0':'بخش'});
 a.drafts.edit('job','متن یکپارچه');await a.drafts.save('job');assert.equal(server.segment_texts,null);
});


test('409 conflict stays explicit, inspection is read-only and server changes block inspected restore',async()=>{
 const server=backend(),a=client(server),b=client(server);await a.drafts.load('job','اصل');await b.drafts.load('job','اصل');
 a.drafts.edit('job','نسخه سرور');await a.drafts.save('job');b.drafts.edit('job','نسخه محلی');await b.drafts.save('job');
 const entry=b.drafts.entries.get('job');assert.equal(entry.state,'conflict');assert.equal(entry.revision,0);assert.equal(entry.text,'نسخه محلی');
 const remote=await b.drafts.inspect('job');assert.equal(remote.text,'نسخه سرور');assert.equal(entry.text,'نسخه محلی');assert.equal(entry.revision,0);
 const puts=server.requests.filter(x=>x.method==='PUT').length;b.drafts.edit('job','ویرایش محلی تازه');assert.equal(await b.drafts.save('job'),false);
 assert.equal(server.requests.filter(x=>x.method==='PUT').length,puts);assert.equal(entry.state,'conflict');
 a.drafts.edit('job','سرور تازه');await a.drafts.save('job');await b.drafts.restore('job',remote.revision);
 assert.equal(entry.text,'ویرایش محلی تازه');assert.equal(entry.revision,0);
 const newest=await b.drafts.inspect('job');await b.drafts.restore('job',newest.revision);assert.equal(entry.text,'سرور تازه');assert.equal(entry.state,'saved');
});

test('save exposes unsaved/saving/failed/saved states and never labels an offline write saved',async()=>{
 const server=backend(),a=client(server);await a.drafts.load('job','اصل');assert.equal(a.drafts.entries.get('job').state,'clean');
 a.drafts.edit('job','محلی');assert.equal(a.drafts.entries.get('job').state,'unsaved');a.options.offline=true;await a.drafts.save('job');
 assert.equal(a.drafts.entries.get('job').state,'failed');assert.equal(a.drafts.entries.get('job').dirty,true);
 a.options.offline=false;let release;a.options.gate=request=>request.method==='PUT'?new Promise(r=>release=r):Promise.resolve();
 const pending=a.drafts.save('job');await Promise.resolve();assert.equal(a.drafts.entries.get('job').state,'saving');release();await pending;
 assert.equal(a.drafts.entries.get('job').state,'saved');assert.equal(a.drafts.entries.get('job').dirty,false);
});


test('composition blocks saving transient candidates and keeps unload protection active',async()=>{
 const a=client(backend());await a.drafts.load('job','اصل');a.drafts.composition('job',true);
 assert.equal(await a.drafts.save('job'),false);assert.equal(a.drafts.pending(),true);assert.equal(a.drafts.entries.get('job').state,'unsaved');
 a.drafts.composition('job',false);a.drafts.edit('job','فارسی‌نویسی');await a.drafts.save('job');assert.equal(a.drafts.entries.get('job').state,'saved');
});


test('B2 region drafts use a separate endpoint, stable-ID payload and cache namespace',async()=>{
 const server=backend(),b=client(server);b.drafts.regionJobs.add('job');
 // Existing legacy rescue must never be interpreted as a region draft.
 server.cache.set('persianasr:draft:job',JSON.stringify({schema:1,text:'legacy rescue',revision:0}));
 await b.drafts.load('job','original');assert.equal(b.drafts.entries.get('job').text,'original');
 b.drafts.edit('job','timed untimed',{'r-a':'timed','r-b':' untimed'});
 assert.ok(server.cache.has('persianasr:region-draft:v1:job'));await b.drafts.save('job');
 const request=server.requests.find(r=>r.method==='PUT');assert.equal(request.url,'/api/jobs/job/region-draft');
 const payload=JSON.parse(request.body);assert.deepEqual(payload.region_texts,{'r-a':'timed','r-b':' untimed'});
 assert.equal(payload.segment_texts,undefined);assert.ok(server.cache.has('persianasr:draft:job'));
});
