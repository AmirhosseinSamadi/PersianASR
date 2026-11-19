/* Live UX/API fixtures; no microphone or inference. Native acceptance is separate. */
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../src/persianasr/live-ui.js'),'utf8');
const oldId='11111111-1111-4111-8111-111111111111',newId='22222222-2222-4222-8222-222222222222';
function harness(options={}){
 const elements=new Map(),calls=[],watched=[],downloads=[],cache=new Map();let cb,client;
 const $=id=>{if(!elements.has(id)){const classes=new Set();elements.set(id,{value:'',textContent:'',disabled:false,events:{},classList:{add:x=>classes.add(x),remove:x=>classes.delete(x),toggle:(x,v)=>v?classes.add(x):classes.delete(x),contains:x=>classes.has(x)},addEventListener(k,f){this.events[k]=f;}});}return elements.get(id);};
 const facts={job_id:oldId,status:'failed',audio_state:'retained',transcript_state:'incomplete',retry_available:true,retry_blocker:null,...options.facts};
 const context={$,info:{streaming:{enabled:true,available:true,backend:'faster-whisper/large-v3-turbo',backend_state:'ready',boundary_window_seconds:24},active_job_id:null},busy:false,recorder:{state:'idle'},token:'test',enable(){},
  window:{addEventListener(){},confirm:()=>options.confirm===true},localStorage:{getItem:k=>cache.get(k)||null,setItem:(k,v)=>cache.set(k,v),removeItem:k=>cache.delete(k)},
  api:async(url,request={})=>{calls.push({url,...request});if(options.offline)throw Error('offline');return {json:async()=>request.method==='POST'?{id:newId}:facts};},
  refreshInfo:async()=>context.onStudioInfo?.(),watch:id=>watched.push(id),download:(...args)=>downloads.push(args),
  StudioLive:class{constructor(callbacks){cb=callbacks;client=this;this.state='idle';}start(){calls.push({start:true});}stop(){}cancel(){}metrics(){return {};}}
 };
 vm.createContext(context);vm.runInContext(source,context);context.onStudioInfo();
 return {$,context,cb,calls,watched,downloads,client,facts,options,state(value){client.state=value;cb.state(value);}};
}
const flush=()=>new Promise(r=>setImmediate(r));
test('live preflight is experimental with real backend availability; microphone and persistence are distinct',()=>{
 const b=harness();assert.match(b.$('live-limitation').textContent,/آزمایشی/);assert.match(b.$('live-limitation').textContent,/۲۴/);
 b.state('requesting');assert.match(b.$('live-microphone-state').textContent,/هنوز تأیید نشده/);
 b.state('live');assert.match(b.$('live-microphone-state').textContent,/فعال/);
 b.state('finishing');assert.match(b.$('live-persistence').textContent,/تأیید نهایی نشده/);
 b.cb.ready({job_id:oldId,execution:{device:'cuda',precision:'int8_float16',warnings:['Incomplete word alignment']}});
 assert.match(b.$('live-engine').textContent,/cuda/);assert.doesNotMatch(b.$('live-engine').textContent,/جایگزین CPU/);
 b.context.info.streaming.available=false;b.context.onStudioInfo();assert.equal(b.$('live-start').disabled,true);
});
test('boundary error preserves confirmed edits and never retries automatically; explicit retry creates a different job',async()=>{
 const b=harness();b.$('live-final').value='ویرایش دستی تأییدشده';b.cb.recovery({code:'hybrid_boundary_unresolved',job_id:oldId,recoverable:true,recovery:'reprocess_saved_audio'});await flush();
 assert.equal(b.$('live-final').value,'ویرایش دستی تأییدشده');assert.match(b.$('live-recovery-status').textContent,/کامل نیست/);
 assert.match(b.$('live-persistence').textContent,/فایل صوتی.*تأیید شد/);assert.match(b.$('live-persistence').textContent,/کامل نیست/);
 assert.equal(b.calls.filter(x=>x.method==='POST').length,0);assert.equal(b.$('live-recovery-retry').disabled,false);
 await b.$('live-recovery-retry').events.click();assert.equal(b.calls.filter(x=>x.method==='POST').length,1);
 assert.equal(b.calls.find(x=>x.method==='POST').url,'/api/jobs/'+oldId+'/retry');assert.equal(b.watched.at(-1),newId);
 assert.equal(b.$('live-final').value,'ویرایش دستی تأییدشده');assert.equal(b.$('live-recovery-retry').disabled,true);
});
test('busy or missing saved audio cannot start a recovery job; incomplete download remains explicit',async()=>{
 const b=harness({facts:{audio_state:'unverified',retry_available:false,retry_blocker:'audio_unavailable'}});
 b.cb.recovery({job_id:oldId});await flush();assert.equal(b.$('live-recovery-retry').disabled,true);
 await b.$('live-recovery-retry').events.click();assert.equal(b.calls.filter(x=>x.method==='POST').length,0);
 b.$('live-final').value='بخش تأییدشده';b.$('live-download').events.click();assert.match(b.downloads[0][0],/تأیید نشده/);
 assert.equal(b.downloads[0][1],'live-confirmed-incomplete.txt');
});
test('offline recovery never claims audio is saved and invalid job IDs never reach the API',async()=>{
 const b=harness({offline:true});b.cb.recovery({job_id:oldId});await flush();assert.match(b.$('live-recovery-status').textContent,/تأیید نشد/);assert.equal(b.$('live-recovery-retry').disabled,true);
 const invalid=harness();invalid.cb.recovery({job_id:'../../outside'});await flush();assert.equal(invalid.calls.length,0);assert.equal(invalid.$('live-recovery-open').disabled,true);
});
test('successful session does not claim persistence before the server facts arrive',async()=>{
 const b=harness({facts:{status:'done',transcript_state:'complete',audio_state:'retained',retry_available:false}});
 await b.cb.complete({job_id:oldId});assert.match(b.$('live-persistence').textContent,/تأیید شد/);
 assert.equal(b.watched.at(-1),oldId);
});

test('failed recovery refresh invalidates old retry facts without losing local text',async()=>{
 const b=harness();b.$('live-final').value='متن محلی';b.cb.recovery({job_id:oldId});await flush();
 assert.equal(b.$('live-recovery-retry').disabled,false);b.options.offline=true;
 await b.$('live-recovery-refresh').events.click();assert.equal(b.$('live-recovery-retry').disabled,true);
 assert.match(b.$('live-persistence').textContent,/تأیید نشد/);assert.equal(b.$('live-final').value,'متن محلی');
});


test('A2 deferred status preserves committed edits and discloses post-stop processing',()=>{
 const b=harness();b.$('live-final').value='متن تأییدشده';b.state('live');
 b.cb.deferred({start_sample:16000});
 assert.equal(b.$('live-final').value,'متن تأییدشده');
 assert.match(b.$('live-state').textContent,/پس از توقف/);
 assert.match(b.$('live-persistence').textContent,/16000/);
});

test('A2 cancel uses the existing cancellation API during finalization and keeps local text',async()=>{
 const b=harness();b.cb.ready({job_id:oldId,execution:{device:'cuda',precision:'int8_float16'}});
 b.$('live-final').value='متن محلی';b.state('finishing');
 await b.$('live-cancel').events.click();
 assert.ok(b.calls.some(x=>x.url==='/api/jobs/'+oldId+'/cancel'&&x.method==='POST'));
 assert.equal(b.$('live-final').value,'متن محلی');
});
