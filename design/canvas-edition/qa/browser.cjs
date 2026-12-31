'use strict';

const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { mkdir, mkdtemp, readFile, writeFile } = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const { pathToFileURL } = require('node:url');
const { setTimeout: sleep } = require('node:timers/promises');

const chrome = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
async function until(check, label) {
  for (let attempt = 0; attempt < 120; attempt++) {
    const result = await check();
    if (result) return result;
    await sleep(80);
  }
  throw new Error('Timed out waiting for '+label);
}

async function useChrome(run) {
  const temporary = await mkdtemp(join(tmpdir(), 'persianasr-canvas-'));
  const profile = join(temporary, 'chrome');
  const browser = spawn(chrome, [
    '--headless=new', '--no-first-run', '--no-default-browser-check', '--disable-sync',
    '--disable-background-networking', '--disable-component-update', '--no-proxy-server',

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
    assert.deepEqual(requests.filter(url => /^https?:/.test(url)), []);
    assert(requests.some(url => url.endsWith('Vazirmatn-Regular.woff2')));
    console.log('PASS page isolation: local files and browser blobs only, with no uncaught exceptions');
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

// The runner opens only this prototype and uses a fresh browser profile.
const root=join(__dirname,'..');
const phase=process.argv[2]||'identity';
const captures=join(root,'screenshots','saffron-iris');
useChrome(async(cdp,temp)=>{
 const evalJS=async expression=>{
   const out=await cdp('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true,userGesture:true});
   if(out.exceptionDetails)throw Error(out.exceptionDetails.exception?.description||out.exceptionDetails.text);
   return out.result.value;
 };
 const act=(name,value)=>'[data-act="'+name+'"]'+(value===undefined?'':'[data-val="'+value+'"]');
 const click=async selector=>{
   const rect=await evalJS('(()=>{const n=document.querySelector('+JSON.stringify(selector)+');if(!n||n.disabled)throw Error("Unavailable: "+'+JSON.stringify(selector)+');n.scrollIntoView({block:"nearest"});const b=n.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2};})()');
   for(const type of ['mousePressed','mouseReleased'])await cdp('Input.dispatchMouseEvent',{type,button:'left',clickCount:1,...rect});
 };
 const press=(a,v)=>click(act(a,v));
 const size=(width,height)=>cdp('Emulation.setDeviceMetricsOverride',{width,height,mobile:false,deviceScaleFactor:1});
 const snap=async name=>{
   await evalJS('document.fonts.ready.then(()=>true)');await sleep(220);
   assert(await evalJS('document.documentElement.scrollWidth<=innerWidth+1'));
   assert(await evalJS('document.querySelector("#canvas").scrollWidth<=document.querySelector("#canvas").clientWidth+1'));
   if(phase==='regression')return;
   const {data}=await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
   await writeFile(join(captures,name+'.png'),Buffer.from(data,'base64'));
 };
 await size(1440,900);
 await cdp('Page.navigate',{url:pathToFileURL(join(root,'index.html')).href});
 await until(()=>evalJS('document.querySelectorAll(".preset").length===5'),'default inspector');
 await evalJS('Promise.all([...document.images].map(x=>x.decode())).then(()=>true)');
 await mkdir(captures,{recursive:true});
 if(phase==='identity'){
   await require('./identity.cjs')({cdp,root,evalJS,act,click,press,size,snap,until});
   return;
 }
 if(phase==='polish'){
   await require('./craftsmanship.cjs')({cdp,root,evalJS,act,click,press,size,snap,until});
   return;
 }
 if(phase==='tour'){
   const ffmpeg=process.env.FFMPEG||'C:/Program Files/KMPlayer 64X/LAVFilters64/ffmpeg.exe';
   const encoder=spawn(ffmpeg,['-hide_banner','-loglevel','error','-y','-f','image2pipe','-framerate','8','-vcodec','mjpeg','-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',join(root,'interaction-tour.mp4')],{windowsHide:true,stdio:['pipe','ignore','inherit']});
   const done=new Promise((resolve,reject)=>{encoder.once('error',reject);encoder.once('exit',code=>code===0?resolve():reject(new Error('Video encoder exited '+code)));});
   let recording=true;
   const frames=(async()=>{
     while(recording){
       const start=Date.now();
       const shot=await cdp('Page.captureScreenshot',{format:'jpeg',quality:86,captureBeyondViewport:false});
       await new Promise((resolve,reject)=>encoder.stdin.write(Buffer.from(shot.data,'base64'),error=>error?reject(error):resolve()));
       await sleep(Math.max(0,125-(Date.now()-start)));
     }
   })();
   try {
     await sleep(1700);await press('theme','iris-garden');await sleep(1300);
     await press('evidence','route');await sleep(1700);await press('excerpt','0');await sleep(2400);
     await press('mode','people');await sleep(1200);await press('speaker','1');await sleep(1200);
     await press('to-doc','1');await press('finding','map');await press('edit','map');await sleep(1300);
     await click('#finding-form input[name=due]');await evalJS('document.activeElement.select()');
     await cdp('Input.insertText',{text:'دوشنبه'});await sleep(1000);
     await click('#finding-form button.primary');await press('accept','map');await sleep(1100);
     await press('finding','light');await press('reject','light');await press('confirm-reject','light');await sleep(1200);
     await press('finalize');await sleep(1400);await click('#seal-check');await press('seal');
     await press('history');await sleep(1400);
   }finally{recording=false;await frames;encoder.stdin.end();await done;}
   console.log('Captured the live interaction tour in a fresh Chrome profile.');
   return;
 }
 if(!['final','regression'].includes(phase)){await snap(phase+'-1440');return;}
 await snap('01-workspace-1440x900');
 await size(390,844);await until(()=>evalJS('document.querySelector("#inspector").hidden'),'mobile collapsed tools');
 await snap('07-mobile-390x844');
 await click('#toolbar [data-act=panel]');await snap('mobile-inspector');
 await size(1440,900);
 await until(()=>evalJS('!document.querySelector("#inspector").hidden'),'desktop tools');
 for(const [w,h] of [[1366,768],[1920,1080]]){
   await size(w,h);await snap('workspace-'+w+'x'+h);
 }
 await size(1440,900);
 await press('theme','iris-garden');await snap('02-iris');
 for(const preset of ['sorbet','moonlight','nocturne','saffron-dream']){
   await press('theme',preset);assert.equal(await evalJS('document.documentElement.dataset.theme'),preset);
 }
 await click('[data-pref=cover]');assert(!await evalJS('!!document.querySelector(".cover")'));
 await click('[data-pref=cover]');await press('width','wide');await press('type','reading');
 await cdp('Page.reload');await until(()=>evalJS('document.documentElement.dataset.width==="wide"'),'saved preferences');
 await press('width','standard');await press('type','normal');
 await press('evidence','route');await snap('03-decision-evidence');
 assert.equal(await evalJS('document.querySelectorAll(".source-card").length'),2);
 await press('excerpt','0');await until(()=>evalJS('document.querySelector("#sound").currentTime>0'),'real local audio');
 await snap('04-audio-transcript');await press('rate');assert.equal(await evalJS('document.querySelector("#sound").playbackRate'),1.25);
 await press('mode','people');await press('speaker','1');
 assert.equal(await evalJS('document.querySelectorAll("[data-line]").length'),1);
 await press('to-doc','1');await press('finding','map');await press('edit','map');
 await snap('05-inline-correction');
 const setField=(selector,val)=>evalJS('document.querySelector('+JSON.stringify(selector)+').value='+JSON.stringify(val));
 await setField('[name=due]','جمعه');await click('#finding-form button.primary');
 assert(await evalJS('!!document.querySelector(".error").textContent'));
 await setField('[name=due]','دوشنبه');await click('#finding-form button.primary');await press('accept','map');
 await press('finding','light');await press('reject','light');await press('confirm-reject','light');
 await press('add','question');await setField('#finding-form [name=text]','بازدید روشنایی ورودی چه زمانی انجام می‌شود؟');await setField('#finding-form [name=ref]','2');
 await click('#finding-form button.primary');await click('#inspector [data-act=accept]');
 await press('mode','appearance');await press('theme','nocturne');await click('[data-pref=dark]');await evalJS('document.querySelector("#canvas").scrollTop=0');await until(()=>evalJS('!document.querySelector("#notice").textContent'),'review notice cleared');await snap('06-dark');
 await click('[data-pref=dark]');await press('theme','saffron-dream');
 await press('finalize');await click('#seal-check');await press('seal');assert(!await evalJS('!!document.querySelector("[data-act=add]")'));
 await cdp('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:temp});
 await press('export');await press('download');
 const md=await until(async()=>{try{return await readFile(join(temp,'Narvan-v1.md'),'utf8');}catch{return false;}},'export');
 assert(md.includes('دوشنبه')&&!md.includes('نورپردازی ورودی تصویب شد.'));
 await press('history');await press('new-version');await press('history');await press('past','1');assert(await evalJS('!!document.querySelector(".history-note")'));
 await press('current');await press('search');await evalJS('const inp=document.querySelector("#query");inp.value="روشنایی";inp.dispatchEvent(new Event("input",{bubbles:true}))');await click('#results button');
 await press('back');await press('forward');
 await evalJS('document.querySelector("#canvas").scrollTop=0');
 await size(390,844);await until(()=>evalJS('document.querySelector("#inspector").hidden'),'mobile collapsed tools');
 await click('#toolbar [data-act=panel]');await press('mode','appearance');
 for(const pref of ['title','meta']){
   await click('[data-pref='+pref+']');assert(!await evalJS('!!document.querySelector('+JSON.stringify(pref==='title'?'#paper h1':'#paper .meta')+')'));
   await click('[data-pref='+pref+']');
 }
 const {root:dom}=await cdp('DOM.getDocument');
 const {nodeId}=await cdp('DOM.querySelector',{nodeId:dom.nodeId,selector:'#cover-file'});
 await cdp('DOM.setFileInputFiles',{nodeId,files:[join(root,'assets','botanical.jpg')]});
 await until(()=>evalJS('document.querySelector(".cover img").src.startsWith("data:image/jpeg")'),'local custom cover');
 await click('#inspector '+act('mode','people'));await press('rename','1');
 await setField('#rename-form input','کیان مهرزاد');await click('#rename-form button.primary');await press('speaker','1');
 assert(await evalJS('document.querySelector(".line-meta").textContent.includes("کیان مهرزاد")'));
 await press('to-doc','1');
 assert(await evalJS('document.querySelector("#inspector").hidden && !document.querySelector("#canvas").inert'));
 await cdp('Page.reload');await until(()=>evalJS('document.querySelector(".cover img")?.src.startsWith("data:image/jpeg")'),'custom cover after restart');
 await cdp('Input.dispatchKeyEvent',{type:'keyDown',key:'k',code:'KeyK',modifiers:2,windowsVirtualKeyCode:75});
 assert(await evalJS('document.activeElement.id==="query"'));
 await cdp('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
 assert(await evalJS('document.querySelector("#popover").hidden'));
 console.log('PASS title/metadata visibility, local cover selection and reload, participant display names, Ctrl+K and Escape.');
 console.log('PASS desktop sizes, mobile reading and inspector, five canvas presets, cover toggle, reading settings, persistence, two-region evidence, audio playback/speed, speaker filter, document navigation, invalid and corrected deadline, approval, rejection, human addition, finalization, export, immutable historical view and new version, search and navigation.');
}).catch(e=>{console.error(e);process.exitCode=1;});
