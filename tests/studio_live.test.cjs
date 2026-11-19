const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const workletSource = fs.readFileSync(path.join(__dirname, '../src/persianasr/live-worklet.js'), 'utf8');
const clientSource = fs.readFileSync(path.join(__dirname, '../src/persianasr/live.js'), 'utf8');

function resample(rate, hz = 1000, seconds = 1, blocks = [128]) {
  const events = [];
  class Processor { constructor() { this.port = {postMessage: data => events.push(data)}; } }
  const context = {AudioWorkletProcessor:Processor, sampleRate:rate, currentTime:10,
    registerProcessor: (name, cls) => context.Worklet = cls};
  vm.createContext(context);vm.runInContext(workletSource, context);
  const worklet = new context.Worklet({processorOptions:{maxSeconds:30}});
  let offset = 0, block = 0;
  while (offset < rate * seconds) {
    const count = Math.min(blocks[block++ % blocks.length], rate * seconds - offset);
    const audio = Float32Array.from({length:count}, (_,i) => 0.5 * Math.sin(2*Math.PI*hz*(offset+i)/rate));
    worklet.process([[audio]]);offset += count;context.currentTime = 10 + offset/rate;
  }
  worklet.port.onmessage({data:'stop'});
  const pcm = events.filter(e => e.type === 'pcm');
  return {pcm, events, samples:pcm.flatMap(e => [...e.pcm])};
}

for (const rate of [8000, 16000, 44100, 48000, 96000]) {
  test(`stateful ${rate}Hz conversion has exact sample count and contiguous counters`, () => {
    const a = resample(rate, 1000, 1, [128]), b = resample(rate, 1000, 1, [41, 237, 97]);
    assert.equal(a.samples.length,16000);assert.deepEqual(a.samples,b.samples);
    assert.equal(a.pcm.length,10);
    a.pcm.forEach((e,i) => {assert.equal(e.offset,i*1600);assert.ok(Math.abs(e.captureEnd-(10+(i+1)*.1))<1e-8);});
    assert.equal(a.events.at(-1).type,'stopped');
    assert.ok(a.samples.every(Number.isFinite));
  });
}
test('resampler suppresses aliasing and flushes a short final frame', () => {
  const rms = samples => Math.sqrt(samples.slice(200,-200).reduce((s,v)=>s+v*v,0)/(samples.length-400));
  const voice = resample(48000,1000), high = resample(48000,12000);
  assert.ok(rms(high.samples) < rms(voice.samples)*.01);
  const short = resample(44100,1000,.103);
  assert.equal(short.samples.length,Math.floor(Math.floor(44100*.103)*16000/44100));
  assert.equal(short.events.at(-1).type,'stopped');
});

function client() {
  const messages = [], callbacks = [], stopped = [], disconnected = [], timers = new Map();
  let nextTimer=0;
  const context = {URL, performance:{now:()=>1000}, isSecureContext:true,
    localStorage:{setItem:(...args)=>callbacks.push(['rescue',...args])},
    requestAnimationFrame:fn=>fn(), setTimeout:fn=>{timers.set(++nextTimer,fn);return nextTimer;},
    clearTimeout:id=>timers.delete(id),setInterval:()=>99,clearInterval:()=>{},
    navigator:{mediaDevices:{getUserMedia:async()=>({getTracks:()=>[{stop:()=>stopped.push(true)}]})}},
    AudioWorkletNode:class {constructor(){this.port={postMessage:msg=>messages.push(msg),close:()=>disconnected.push('port')};}connect(){}disconnect(){disconnected.push('node');}},
    AudioContext:class {constructor(){this.state='running';this.currentTime=0;this.sampleRate=48000;this.audioWorklet={addModule:async()=>{}};this.destination={};}
      async resume(){}createMediaStreamSource(){return {connect(){},disconnect(){disconnected.push('source');}};}
      createGain(){return {gain:{},connect(){},disconnect(){disconnected.push('gain');}};}
      async close(){disconnected.push('context');}},
    WebSocket:class {constructor(){context.socket=this;this.readyState=1;this.bufferedAmount=0;}send(data){messages.push(data);}close(){this.readyState=3;disconnected.push('socket');}}
  };
  vm.createContext(context);vm.runInContext(clientSource+'\nthis.Client=StudioLive;',context);
  const live = new context.Client(Object.fromEntries(['state','error','final','partial','complete','latency','recovery','deferred'].map(k=>[k,v=>callbacks.push([k,v])])));
  const event = async (type,seq,fields={})=>live.receive(JSON.stringify({version:'1.0',type,sequence:seq,session_id:'test',...fields}),{max_seconds:30},'',live.serial);
  return {live,context,messages,callbacks,stopped,disconnected,event,timers};
}

test('permission waits for explicit start; stop waits for final worklet flush', async()=>{
  const c=client();assert.equal(c.context.socket,undefined);assert.deepEqual(c.stopped,[]);
  await c.live.start({url:'ws://127.0.0.1:8766/api/v1/transcription/stream'},'secret');
  c.context.socket.onopen();
  await c.event('session.ready',1,{simulated:false});assert.equal(c.live.state,'live');
  c.live.stop();assert.equal(c.live.state,'stopping');
  assert.ok(!c.messages.some(m=>typeof m==='string'&&m.includes('session.stop')));
  c.live.node.port.onmessage({data:{type:'pcm',offset:0,pcm:Int16Array.from([1,2]),captureEnd:0.000125}});
  c.live.node.port.onmessage({data:{type:'stopped'}});
  const buffer = c.messages.find(m=>typeof m!=='string');assert.equal(new DataView(buffer).getUint32(0,true),0);
  assert.ok(c.messages.some(m=>typeof m==='string'&&m.includes('session.stop')));
  assert.ok(c.stopped.length&&c.disconnected.includes('context'));
  assert.equal(c.live.state,'finishing');
  await c.event('session.completed',2,{job_id:'test'});assert.equal(c.live.state,'idle');
  assert.equal(c.context.socket.onmessage,null);assert.equal(c.timers.size,0);
});
test('final IDs are idempotent; tentative text and disconnect preserve confirmed content',async()=>{
  const c=client();c.live.sessionId='test';c.live.serverSequence=0;
  await c.event('transcript.final',1,{segment_id:'a',text:'سلام'});
  await c.event('transcript.final',2,{segment_id:'a',text:'تکرار'});
  await c.event('transcript.partial',3,{text:'موقت'});
  assert.equal(c.callbacks.filter(v=>v[0]==='final').length,1);
  assert.equal(c.live.finals.get('a').text,'سلام');
  c.live.fail('disconnect');assert.equal(c.live.finals.size,1);
  assert.ok(c.callbacks.some(v=>v[0]==='rescue'));
});

test('receive-to-render timing uses the browser clock and remains bounded',async()=>{
  const c=client();c.live.sessionId='test';c.live.serverSequence=0;
  c.live.captureStartedMs=0;c.live.latencies=[];
  c.live.statistics={time_to_first_partial_ms:null,time_to_first_final_ms:null};
  let now=1000; c.context.performance.now=()=>now;
  c.context.requestAnimationFrame=fn=>{now+=12;fn();};
  await c.event('transcript.partial',1,{text:'سلام',capture_end_ms:900,audio_end:1});
  assert.equal(c.live.metrics().receive_to_render_ms.values[0],12);
  assert.equal(c.live.metrics().latency_ms.values[0],112);
  await c.event('transcript.final',2,{segment_id:'a',text:'سلام',capture_end_ms:900,audio_end:1});
  assert.equal(c.live.statistics.time_to_first_final_ms,1024);
  c.live.renderDelays=Array(2000).fill(1);
  await c.event('transcript.partial',3,{text:'بعد',capture_end_ms:1000,audio_end:2});
  assert.equal(c.live.metrics().receive_to_render_ms.observations,2000);
});
test('backpressure fails visibly and never queues unbounded PCM',async()=>{
  const c=client();c.live.state='live';c.live.socket={readyState:1,bufferedAmount:200000,close(){}};
  c.live.captureOrigin=0;c.live.sendPCM({offset:0,pcm:Int16Array.from([1]),captureEnd:0});
  assert.equal(c.live.state,'idle');assert.ok(c.callbacks.some(v=>v[0]==='error'));
  assert.equal(c.live.samples,undefined);
});

test('out-of-order transcript delivery fails without altering committed finals',async()=>{
  const c=client();c.live.sessionId='test';c.live.serverSequence=0;
  await c.event('transcript.final',1,{segment_id:'a',text:'قطعی'});
  await c.event('transcript.final',3,{segment_id:'b',text:'خارج از ترتیب'});
  assert.equal(c.live.finals.size,1);
  assert.equal(c.live.finals.get('a').text,'قطعی');
  assert.equal(c.live.state,'idle');
  assert.equal(c.callbacks.filter(v=>v[0]==='final').length,1);
  assert.ok(c.callbacks.some(v=>v[0]==='error'));
});

test('hybrid previews revise only their utterance and late results cannot overwrite finals',async()=>{
  const c=client();c.live.sessionId='test';c.live.serverSequence=0;
  await c.event('transcript.partial',1,{utterance_id:'u1',revision:1,text:'حدس',source_inference:{request:1}});
  await c.event('transcript.partial',2,{utterance_id:'u1',revision:2,text:'اصلاح',source_inference:{request:2}});
  await c.event('transcript.final',3,{segment_id:'u1',utterance_id:'u1',revision:1,text:'قطعی',source_inference:{request:3}});
  const count=c.callbacks.filter(v=>v[0]==='partial').length;
  await c.event('transcript.partial',4,{utterance_id:'u1',revision:3,text:'دیررس',source_inference:{request:2}});
  assert.equal(c.callbacks.filter(v=>v[0]==='partial').length,count);
  await c.event('transcript.partial',5,{utterance_id:'u2',revision:1,text:'بعدی',source_inference:{request:4}});
  await c.event('transcript.final',6,{segment_id:'u1',utterance_id:'u1',revision:1,text:'بازنویسی',source_inference:{request:3}});
  assert.equal(c.live.finals.get('u1').text,'قطعی');
  assert.equal(c.live.previewState.utterance_id,'u2');
  const latest=c.callbacks.filter(v=>v[0]==='partial').at(-1);
  assert.equal(latest[1],'بعدی');
  await c.event('transcript.partial',7,{utterance_id:'u2',revision:0,text:'قدیمی',source_inference:{request:4}});
  assert.equal(c.callbacks.filter(v=>v[0]==='partial').at(-1)[1],'بعدی');
});
test('cancellation during delayed permission stops subsequently granted tracks',async()=>{
  const c=client();let grant;
  c.context.navigator.mediaDevices.getUserMedia=()=>new Promise(resolve=>grant=resolve);
  await c.live.start({url:'ws://127.0.0.1:8766/stream'},'secret');
  const pending=c.event('session.ready',1);await Promise.resolve();c.live.cancel();
  grant({getTracks:()=>[{stop:()=>c.stopped.push(true)}]});await pending;
  assert.equal(c.live.state,'idle');assert.equal(c.stopped.length,1);
});
test('live editor appends confirmed phrases while keeping manual edits on partial updates',()=>{
  const elements=new Map(), $=id=>{if(!elements.has(id))elements.set(id,{value:'',textContent:'',classList:{remove(){}},addEventListener(){}});return elements.get(id);};
  let callbacks;
  const context={$,info:{streaming:{enabled:true}},busy:false,recorder:{state:'idle'},enable(){},
    localStorage:{getItem:()=>null,setItem(){}},window:{addEventListener(){}},
    StudioLive:class{constructor(cb){callbacks=cb;this.state='idle';}}};
  vm.createContext(context);vm.runInContext(fs.readFileSync(path.join(__dirname,'../src/persianasr/live-ui.js'),'utf8'),context);
  callbacks.final({text:'اول'});$('live-final').value='ویرایش دستی';callbacks.partial('موقت');
  assert.equal($('live-final').value,'ویرایش دستی');callbacks.final({text:'دوم'});
  assert.equal($('live-final').value,'ویرایش دستی دوم');
});


test('denied microphone permission releases capture and connection with a visible error', async()=>{
  const c=client();
  c.context.navigator.mediaDevices.getUserMedia=async()=>{throw new Error('Microphone permission denied');};
  await c.live.start({url:'ws://127.0.0.1:8766/api/v1/transcription/stream'},'secret');
  c.context.socket.onopen();
  await c.event('session.ready',1,{simulated:false});
  assert.equal(c.live.state,'idle');
  assert.ok(c.callbacks.some(([kind,text])=>kind==='error' && text.includes('permission denied')));
  assert.ok(c.disconnected.includes('context') && c.disconnected.includes('socket'));
  assert.equal(c.timers.size,0);
});


test('boundary failure exposes original recovery facts and preserves confirmed text through disconnect',async()=>{
 const c=client();c.live.sessionId='test';c.live.serverSequence=0;c.live.statistics={rejected_frames:0};c.live.state='live';
 await c.event('transcript.final',1,{segment_id:'immutable',text:'متن تأییدشده'});
 await c.event('session.error',2,{code:'hybrid_boundary_unresolved',job_id:'11111111-1111-4111-8111-111111111111',recoverable:true,recovery:'reprocess_saved_audio',accepted_frames:240,rejected_frames:0});
 assert.equal(c.live.state,'finishing');assert.equal(c.callbacks.filter(x=>x[0]==='recovery').length,1);
 assert.equal(c.live.recovery.recovery,'reprocess_saved_audio');assert.equal(c.live.finals.get('immutable').text,'متن تأییدشده');
 c.live.fail('disconnect');assert.equal(c.live.state,'idle');assert.equal(c.live.recovery.recoverable,true);assert.equal(c.timers.size,0);
 assert.equal(c.messages.filter(x=>typeof x==='string'&&x.includes('retry')).length,0);
});


test('A2 deferred event clears provisional text without committing or stopping capture',async()=>{
 const c=client();await c.live.start({url:'ws://127.0.0.1:8766/api/v1/transcription/stream'},'secret');
 await c.event('session.ready',1);await c.event('transcript.partial',2,{text:'temporary'});
 await c.event('session.deferred',3,{start_sample:0,code:'hybrid_boundary_unresolved'});
 assert.equal(c.live.state,'live');assert.equal(c.live.finals.size,0);
 assert.equal(c.callbacks.filter(x=>x[0]==='deferred').length,1);
 assert.equal(c.callbacks.filter(x=>x[0]==='partial').at(-1)[1],'');
 await c.event('transcript.final',4,{segment_id:'deferred-0-0',text:'final',audio_start:0,audio_end:1});
 await c.event('transcript.final',5,{segment_id:'deferred-0-0',text:'final',audio_start:0,audio_end:1});
 assert.equal(c.callbacks.filter(x=>x[0]==='final').length,1);
});
