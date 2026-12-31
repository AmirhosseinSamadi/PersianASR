'use strict';

const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { mkdir, mkdtemp, readFile, writeFile } = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const {createInterface}=require('node:readline');
const {resolve}=require('node:path');
const { setTimeout: sleep } = require('node:timers/promises');

const chrome = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
async function until(check, label, attempts=300) {
  for (let attempt = 0; attempt < attempts; attempt++) {
    const result = await check();
    if (result) return result;
    await sleep(80);
  }
  throw new Error('Timed out waiting for '+label);
}

async function useChrome(run) {
  const temporary = await mkdtemp(join(tmpdir(), 'persianasr-canvas-'));
  const profile = join(temporary, 'chrome');
  if(process.env.P5_CANVAS==='1'){
    await mkdir(join(profile,'Default'),{recursive:true});
    await writeFile(join(profile,'Default','Preferences'),JSON.stringify({profile:{default_content_setting_values:{automatic_downloads:1}}}));
  }
  const browser = spawn(chrome, [
    '--headless=new', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--no-first-run', '--no-default-browser-check', '--disable-sync',
    '--disable-background-networking', '--disable-component-update', '--no-proxy-server',
    ...(process.env.P3_CANVAS_RESUME?['--disable-gpu','--renderer-process-limit=1']:[]),

    '--remote-debugging-port=0', '--user-data-dir='+profile, 'about:blank',
  ], {windowsHide:true, stdio:'ignore'});
  const exited = new Promise(resolve => {
    browser.once('exit', resolve);
    browser.once('error', resolve);
  });
  let socket;
  try {
    const port = await until(async () => {
      try { return (await readFile(join(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0]; }
      catch { return false; }
    }, 'Chrome debugger');
    const tabs = await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
    socket = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      socket.addEventListener('open', resolve, {once:true});
      socket.addEventListener('error', reject, {once:true});
    });
    const handlers = new Map(), exceptions = [], requests = [];
    let serial = 0;
    socket.addEventListener('message', event => {
      const message = JSON.parse(event.data);
      if (message.method === 'Runtime.exceptionThrown') {
        exceptions.push(message.params.exceptionDetails.exception?.description ?? message.params.exceptionDetails.text);
      }
      if (message.method === 'Network.requestWillBeSent') requests.push(message.params.request.url);
      if (!handlers.has(message.id)) return;
      const {resolve,reject} = handlers.get(message.id);
      handlers.delete(message.id);
      if (message.error) reject(new Error(message.error.message));
      else resolve(message.result);
    });
    const cdp = (method, params = {}) => new Promise((resolve,reject) => {
      handlers.set(++serial, {resolve,reject});
      socket.send(JSON.stringify({id:serial, method, params}));
    });
    await cdp('Page.enable');
    await cdp('Runtime.enable');
    await cdp('DOM.enable');
    await cdp('Network.enable');
    try { await run(cdp, temporary); }
    catch (error) {
      if (exceptions.length) console.error('Browser exceptions:',exceptions);
      throw error;
    }
    assert.deepEqual(exceptions, []);
    assert.deepEqual(requests.filter(url => /^https?:/.test(url) && new URL(url).hostname !== '127.0.0.1'), []);
    assert(requests.some(url => url.endsWith('Vazirmatn-Regular.woff2')));
    console.log('PASS page isolation: loopback, local assets and browser blobs only, with no uncaught exceptions');
  } finally {
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({id:900000,method:'Browser.close'}));
      await Promise.race([exited,sleep(1500)]);
    }
    if (browser.exitCode === null && browser.signalCode === null) browser.kill();
    await exited;
    socket?.close();
  }
}

const integrated=process.env.W611_CASE;
if(integrated)assert(/^live(5|15|30|60)[a-z]$/.test(integrated));
const longCase=integrated||process.env.W61_CASE;
const kit=process.env.KIT_TEST_ROOT;
const garden611=!!kit||process.env.W611_GARDEN==='1';
const fresh61=garden611||process.env.W61_FRESH==='1';
if(fresh61)assert(!longCase&&!process.env.W6_OPERATOR_STORE&&!process.env.P3_CANVAS_RESUME);
const w6=fresh61||!!longCase||process.env.W6_CANVAS==='1';
if(longCase&&!integrated)assert(/^(two|cpu-(5|15|30|60))$/.test(longCase));
const root=resolve(__dirname,'..'), out=join(root,kit?'docs/product/release-checks/browser':garden611?'docs/product/w611/garden':integrated?'docs/product/w611/canvas-'+integrated:fresh61?'docs/product/w61/fresh':longCase?'docs/product/w61/canvas-'+longCase:w6?(process.env.W6_OPERATOR_STORE?'docs/product/w6/reopen':'docs/product/w6/operator'):process.env.P5_CANVAS==='1'?'docs/product/p5-product/operator':'docs/product/p2-canvas');
async function server(store){
  const executable=kit?join(process.env.KIT_TEST_ENV,'Scripts/python.exe'):join(root,'.venv312/Scripts/python.exe');
  const child=spawn(executable,[...(kit?['-I']:[]),'-B',join(root,'scripts/p2_canvas_acceptance_server.py'),store],{
    cwd:kit||root,windowsHide:true,env:{...process.env,HF_HUB_OFFLINE:'1',TRANSFORMERS_OFFLINE:'1',USE_TORCH:'0',USE_TF:'0'},stdio:['ignore','pipe','inherit']});
  const lines=createInterface({input:child.stdout})[Symbol.asyncIterator]();
  const exited=new Promise((res,rej)=>{child.once('error',rej);child.once('exit',res);});
  const {value}=await lines.next();
  if(!/^\d+$/.test(value))throw Error('Isolated Studio did not start');
  return {origin:'http://127.0.0.1:'+value,stop:async()=>{
    await writeFile(join(store,'../stop-studio'),'stop');const stats=await lines.next();
    const values=JSON.parse(stats.value);assert.equal(await exited,0,'Studio resource guard: '+JSON.stringify(values));return values;
  }};
}
async function run(){
  const dir=await mkdtemp(join(tmpdir(),'p2-canvas-'));await writeFile(join(dir,'p2-test-store'),'isolated');
  const store=join(dir,'jobs');await mkdir(out,{recursive:true});
  const evidence={source:'authored garden WAV, synthetic reconstructed speech',steps:[],captures:[],resources:[]};
  const replay=w6&&process.env.W6_OPERATOR_STORE;
  if(longCase){
    const receipt=JSON.parse(await readFile(join(root,integrated?'docs/product/w611':'docs/product/w61',longCase+'.json')));
    assert(receipt.passed&&/^[a-f0-9-]{36}$/.test(receipt.job));
    const from=join(root,'.test-temp/w61',longCase,receipt.job);
    const hash=require('node:crypto').createHash('sha256');
    for await(const buf of require('node:fs').createReadStream(join(from,'input.wav')))hash.update(buf);
    assert.equal(hash.digest('hex'),integrated?receipt.sha256:receipt.source_sha256);
    await require('node:fs/promises').cp(from,join(store,receipt.job),{recursive:true});
    evidence.source=longCase+' synthetic two voices, fresh native result copied to isolated UI store';
    process.env.P3_CANVAS_RESUME='w61-ui';
    process.env.PERSIANASR_SPEAKER_BUNDLE=join(root,'outputs/p3-speakers-approved');
  }else if(replay){
    const {copyFile}=require('node:fs/promises');
    const {job}=JSON.parse(await readFile(join(root,'docs/product/p5-product/operator/browser-run.json')));
    assert.match(job,/^[a-f0-9-]{36}$/);
    assert.equal(await readFile(join(replay,'p2-test-store'),'utf8'),'isolated');
    const source=join(replay,'jobs',job);
    assert.deepEqual(await readFile(join(source,'input.wav')),await readFile(join(root,'design/canvas-edition/assets/garden.wav')));
    await mkdir(join(store,job),{recursive:true});
    for(const name of ['execution.json','input.wav','routing-request.json','routing.json','status.json','transcript.v1.json'])
      await copyFile(join(source,name),join(store,job,name));
    evidence.steps.push('Copied only P5 synthetic native transcription and audio to isolated store. No new ASR.');
    process.env.P3_CANVAS_RESUME='w6-visual-only';
  }
  let svc=await server(store);
  try{
    await useChrome(async(cdp,temp)=>{
      const ev=async expression=>{const r=await cdp('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true,userGesture:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value;};
      const wait=async(expr,label)=>{try{return await until(async()=>{
        if(label==='native transcription and bound source'&&await ev('activeJob && ["failed","cancelled","interrupted"].includes(activeJob.status)')) throw Error('Native transcription ended without a transcript '+await ev('activeJob.error'));
        return ev(expr);
      },label||expr,label==='native transcription and bound source'?4500:300);}
        catch(error){console.error(await ev('({screen:typeof screenName==="undefined"?null:screenName,message:document.querySelector("#feedback")?.textContent,notice:document.querySelector("#notice")?.textContent,body:document.body.innerText.slice(-1200)})'));throw error;}};
      const tap=async(expr)=>{
        await wait('(()=>{const n='+expr+';return !!n && !n.disabled && !!n.getClientRects().length;})()','control '+expr);
        const p=await ev('(()=>{const n='+expr+';if(!n||n.disabled)throw Error("Unavailable control");n.scrollIntoView({block:"center",behavior:"instant"});const b=n.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2};})()');
        for(const type of ['mousePressed','mouseReleased'])await cdp('Input.dispatchMouseEvent',{type,...p,button:'left',clickCount:1});
      };
      const click=selector=>tap('document.querySelector('+JSON.stringify(selector)+')');
      const byText=(label,scope='document')=>tap('[...'+scope+'.querySelectorAll("button")].find(b=>b.textContent.trim()==='+JSON.stringify(label)+' && b.getClientRects().length)');
      const act=(key,val)=>click('[data-act="'+key+'"]'+(val?'[data-val="'+val+'"]':''));
      const fill=async(sel,text)=>ev('(()=>{const n=document.querySelector('+JSON.stringify(sel)+');n.value='+JSON.stringify(text)+';n.dispatchEvent(new Event("input",{bubbles:true}));})()');
      const size=(w,h)=>cdp('Emulation.setDeviceMetricsOverride',{width:w,height:h,mobile:false,deviceScaleFactor:1});
      const shot=async(name)=>{console.log('Capturing '+name);await ev('document.fonts.ready.then(()=>true)');await sleep(220);
        assert(await ev('document.documentElement.scrollWidth<=innerWidth+1 && canvas.scrollWidth<=canvas.clientWidth+1'));
        const dim=await ev('innerWidth+"x"+innerHeight'),file=name+'-'+dim+'.png';
        const {data}=await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await writeFile(join(out,file),Buffer.from(data,'base64'));evidence.captures.push(file);};
      const goto=async(url)=>{await cdp('Page.navigate',{url});await wait('document.readyState==="complete"');};
      await size(1440,900);await goto(svc.origin);await wait('document.querySelector(".home h1")');await shot('first-launch');
      if(replay||longCase){
        await act('open');
      }else{
      await act('new');await wait('document.querySelector("#file")');await shot('intake');
      await act('record');await wait('recorder.state==="recording"');await sleep(1000);await act('stop');await wait('chosenFile?.size>44');evidence.steps.push('Microphone worklet captured WAV through a Chromium virtual input.');
      const {root:dom}=await cdp('DOM.getDocument');const {nodeId}=await cdp('DOM.querySelector',{nodeId:dom.nodeId,selector:'#file'});
      await cdp('DOM.setFileInputFiles',{nodeId,files:[join(root,'design/canvas-edition/assets/garden.wav')]});
      await wait('chosenFile?.name==="garden.wav"');assert.equal(await ev('document.querySelector("#native-model").value'),'profile=small-cpu');
      await act('submit');await wait('screenName==="progress" && activeJob?.id');await shot('transcription');
      }
      await wait('screenName==="document" && report.data?.current_source_fingerprint','native transcription and bound source');
      const id=await ev('activeJob.id');evidence.job=id;
      const native=await ev('({model:activeJob.result.model,execution:activeJob.execution,regions:source.regions.length,duration:activeJob.transcript.duration_seconds})');
      assert(!native.model.simulated&&native.regions>0);evidence.native=native;
      await act('report-menu');await act('rename');await wait('popup.open&&document.querySelector(".publication [name=name]")');await fill('.publication [name=name]','آزمایش محلی باغ‌راه نارون');await click('.publication button[type=submit]');
      await wait('session().title==="آزمایش محلی باغ‌راه نارون" && report.data');
      if(w6){
        const title='آزمایش محلی باغ‌راه نارون';
        const heading='paper.querySelector("h1")?.textContent==='+JSON.stringify(title);
        await wait(heading,'alias visible before report');
        const before=await ev('report.data.current_source_fingerprint');
        await shot('alias');
        await act('library');await wait('document.querySelector(".library-row strong")?.textContent==='+JSON.stringify(title));
        await shot('alias-library');
        await act('open',id);
        await wait('!!report.data&&!report.report&&'+heading,'alias restored from library');
        await goto('about:blank');await goto(svc.origin+'/#meeting='+id);
        await wait('!!report.data&&!report.report&&'+heading,'alias restored on direct URL');
        assert.equal(await ev('report.data.current_source_fingerprint'),before);
        await shot('alias-reopened');
        evidence.steps.push('Visible alias on untitled job, library row, reopen and direct reload with same fingerprint.');
      }
      if(longCase)await require('./w61_canvas.cjs')({act,click,wait,shot,ev,fill,evidence});
      await act('reader');await shot('transcript');if(!longCase)await act('sound');await wait('audio.readyState>=1');assert(await ev('audio.duration>0'));
      await ev('audio.play()');await wait('audio.currentTime>0');await act('return-doc');
      const quote=await ev(longCase?'source.regions.at(-1).text.trim()':'source.regions.find(r=>r.text.trim()).text.trim()');
      await act('add','open_question');await wait('document.querySelector(".inline-editor form")');
      if(longCase)await ev('(()=>{const e=document.querySelector(".w11-evidence-editor select");e.selectedIndex=e.options.length-1;e.dispatchEvent(new Event("change"))})()');
      await fill('.inline-editor textarea',quote+'؟');await byText('پیوست متن انتخاب‌شده یا تمام بخش');
      await wait('document.querySelector(".w11-evidence-list li")','attached evidence');
      await byText('ثبت گزاره');
      await wait('report.report?.facts.length===1','saved first human finding');
      const fact=await ev('report.report.facts[0].id');await click('[data-fact="'+fact+'"] .w2-citation');
      await wait('report.selection?.region');await shot('evidence');
      if(longCase){
        evidence.long.evidenceStart=await ev('report.selection.entry.start');
        assert(evidence.long.evidenceStart>native.duration*.9);
      }
      if(await ev('report.selection.entry.start!==null')){await byText('شنیدن شاهد از '+await ev('stamp(report.selection.entry.start)'));await wait('!audio.paused');await ev('audio.pause()');}
      evidence.steps.push('Native result opened, retained audio played and exact report-bound evidence was fetched.');
      await click('[data-fact="'+fact+'"] [data-review-action=replace]');await shot('inline-review');
      await fill('.inline-editor textarea','پرسش باز دربارهٔ متن: '+quote+'؟');await byText('ذخیرهٔ اصلاح');
      await wait('report.report?.facts.length===1 && report.report.facts[0].id!=='+JSON.stringify(fact));
      if(await ev('report.pendingFindings>0')){
        const before=await ev('report.report.revision');
        await click('[data-review-action=accept]');
        await wait('report.report?.revision>'+before+' && report.pendingFindings===0 && !report.working');
      }
      await act('metadata');
      if(w6){
        assert.equal(await ev('report.draft.changes.title'),'آزمایش محلی باغ‌راه نارون');
        await shot('title-review');
      }
      await click('.w2-form input[type=checkbox]');await byText('ذخیرهٔ گزارش');
      await wait('report.report?.quality.source_coverage==="complete" && !report.draft');
      await act('finalize');await click('dialog[open] input[type=checkbox]');await byText('تأیید نهایی این نسخه');
      await wait('report.report?.quality.review.status==="reviewed"');
      await byText('ترکیب گزارش');await wait('document.querySelector(".w36-line")');
      await byText('بازبینی ترکیب');await click('dialog[open] input[type=checkbox]');
      await click('dialog[open] button[type=submit]');await wait('[...document.querySelectorAll("button")].some(b=>b.textContent==="دریافت گزارش فارسی")');
      await cdp('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:temp});await byText('دریافت گزارش فارسی');
      const doc=await ev('report.summaryAPI()');const name=id+'-reviewed-summary-'+doc.version.revision+'.md';
      const exported=await until(async()=>{try{return await readFile(join(temp,name),'utf8');}catch{return false;}},'reviewed export');
      assert(exported.includes(quote));evidence.reportRevision=doc.report_revision;evidence.summaryRevision=doc.version.revision;
      if(longCase){
        const transcript=await ev('(async()=>{const r=report.report,s=r.source;return (await documentRequest(activeJob.id,"publication",{template:"transcript",format:"txt",timestamps:true,report:r.revision,summary:'+doc.version.revision+',draft:s.draft_revision,fingerprint:s.fingerprint})).text()})()');
        assert(transcript.includes(quote));
        await writeFile(join(out,'transcript.txt'),transcript);
      }
      if(w6)assert(exported.includes('آزمایش محلی باغ‌راه نارون'));
      await writeFile(join(out,'reviewed-report.fa.md'),exported,'utf8');
      evidence.exportSha256=require('node:crypto').createHash('sha256').update(exported).digest('hex');
      evidence.steps.push('Automated operator added and replaced a finding, assessed coverage, finalized the report, composed it, acknowledged the separate composition review and downloaded Markdown.');
      await act('mode','appearance');
      for(const [w,h] of [[1366,768],[1440,900],[1920,1080],[390,844]]){
        await size(w,h);await ev('canvas.scrollTop=0');await shot('document');
      }
      await act('reader');await shot('reader-mobile');await act('return-doc');
      await size(1440,900);
      await act('mode','appearance');await act('theme','nocturne');await click('[data-pref=dark]');await shot('dark');
      await click('[data-pref=dark]');await act('theme','saffron-dream');
      await act('library');await wait('document.querySelector(".library-row")');await shot('library');
      await fill('#library-query','پیدانمی‌شود');await wait('!document.querySelector(".library-row")');
      await fill('#library-query','باغ‌راه');await act('open',id);
      await wait('report.report?.quality.review.status==="reviewed"');await act('versions');
      await wait('document.querySelector(".w2-versions button")');await tap('document.querySelectorAll(".w2-versions button")[1]');await wait('report.historical && !!document.querySelector(".history-note")');
      await shot('history');assert(!(await ev('report.canWrite()')));
      const old=await ev('report.report.revision');
      await goto('about:blank');evidence.resources.push(await svc.stop());svc=null;
      svc=await server(store);await goto(svc.origin+'/#meeting='+id);await wait('typeof report!=="undefined" && report.report?.quality.review.status==="reviewed"');
      assert.equal(await ev('report.report.revision'),evidence.reportRevision);
      if(longCase)await wait('speakerView?.revision?.revision===2','restored manual attribution');
      const recovered=await ev('report.summaryAPI("-export?summary='+doc.version.revision+'")');assert.equal(recovered.text,exported);
      assert.equal(await ev('report.json("?revision='+old+'").then(v=>v.report.revision)'),old);
      await ev('canvas.scrollTop=0');await shot('recovered-report');
      evidence.steps.push('Historical read-only revision and byte-identical reviewed export recovered after Studio restart.');
      if(w6){
        assert.equal(await ev('activeJob.library_name'),'آزمایش محلی باغ‌راه نارون');
        const tree=await cdp('Page.getFrameTree');
        const html=await readFile(join(root,'docs/product/w6/pagination.html'),'utf8');
        await cdp('Page.setDocumentContent',{frameId:tree.frameTree.frame.id,html});
        await ev('document.fonts.ready.then(()=>true)');
        assert.equal(await ev('document.querySelectorAll("tbody tr").length'),36);
        const pdf=await cdp('Page.printToPDF',{preferCSSPageSize:true,printBackground:true});
        await writeFile(join(out,'pagination.pdf'),Buffer.from(pdf.data,'base64'));
      }
      await goto(svc.origin+'/classic');await wait('document.querySelector("#intelligence")');evidence.steps.push('Original Studio served on /classic.');
      await goto('about:blank');
    });
  }finally{
    try {if(svc)evidence.resources.push(await svc.stop());}
    finally {await writeFile(join(out,'browser-progress.json'),JSON.stringify(evidence,null,2)+'\n');}
  }
  await writeFile(join(out,'browser-run.json'),JSON.stringify(evidence,null,2)+'\n');
  console.log('PASS integrated native workflow, screenshots, historical recovery, classic fallback and retained export.');
}
if(require.main===module)run().catch(e=>{console.error(e);process.exitCode=1;});
module.exports={useChrome,server,until};

