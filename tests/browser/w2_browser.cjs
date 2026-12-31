const {spawn}=require('node:child_process');
const {readFile,writeFile}=require('node:fs/promises');
const {join}=require('node:path');
const assert=require('node:assert/strict');

const [chrome,profile,origin,job,output,wav,mode]=process.argv.slice(2);
const base='/api/jobs/'+job;
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function until(fn,label) {
  for(let i=0;i<125;i++){
    const result=await fn();
    if(result) return result;
    await sleep(80);
  }
  throw new Error('Timed out: '+label);
}
async function usingBrowser(run) {
  const browser=spawn(chrome,[
    '--headless=new','--disable-background-networking','--disable-component-update',
    '--no-first-run','--no-default-browser-check','--disable-sync','--no-proxy-server',
    '--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
    '--remote-debugging-port=0','--user-data-dir='+profile,'about:blank',
  ],{windowsHide:true,stdio:'ignore'});
  let socket;
  try {
    const port=await until(async()=>{
      try {return (await readFile(join(profile,'DevToolsActivePort'),'utf8')).split('\n')[0];}
      catch {return false;}
    },'Chrome local debugger');
    const [target]=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
    socket=new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((resolve,reject)=>{
      socket.addEventListener('open',resolve,{once:true});
      socket.addEventListener('error',reject,{once:true});
    });
    const waiting=new Map();
    let id=0;
    socket.addEventListener('message',e=>{
      const packet=JSON.parse(e.data);
      if(!waiting.has(packet.id)) return;
      const {resolve,reject}=waiting.get(packet.id);
      waiting.delete(packet.id);
      if(packet.error) reject(new Error(packet.error.message));
      else resolve(packet.result);
    });
    const cdp=(method,params={})=>new Promise((resolve,reject)=>{
      waiting.set(++id,{resolve,reject});
      socket.send(JSON.stringify({id,method,params}));
    });
    await cdp('Page.enable');
    await cdp('Runtime.enable');
    const requests=[];
    socket.addEventListener('message',e=>{
      const packet=JSON.parse(e.data);
      if(packet.method==='Network.requestWillBeSent') requests.push(packet.params.request.url);
    });
    await cdp('Network.enable');
    await run(cdp);
    const outside=requests.filter(url=>/^https?:\/\//.test(url)&&new URL(url).origin!==origin);
    assert.deepEqual(outside,[]);
    assert(requests.some(url=>url.startsWith(origin+'/assets/Vazirmatn-')));
    console.log('PASS offline: local report, media, and font requests; zero external HTTP(S) page requests');
  } finally {
    const exited=new Promise(resolve=>{
      if(browser.exitCode===null && browser.signalCode===null) browser.once('exit',()=>resolve(true));
      else resolve(true);
    });
    if(socket?.readyState===WebSocket.OPEN) {
      socket.send(JSON.stringify({id:9000000,method:'Browser.close'}));
      const clean=await Promise.race([exited,sleep(2000).then(()=>false)]);
      if(!clean) browser.kill();
    } else browser.kill();
    await exited;
    socket?.close();
  }
}
usingBrowser(async cdp=>{
  const evaluate=async expr=>{
    const value=await cdp('Runtime.evaluate',{expression:expr,returnByValue:true,awaitPromise:true,userGesture:true});
    if(value.exceptionDetails) throw new Error(value.exceptionDetails.exception?.description??value.exceptionDetails.text);
    return value.result.value;
  };
  const q=s=>'document.querySelector('+JSON.stringify(s)+')';
  const click=async (s,context='')=>{
    const expr=q(s);
    await until(()=>evaluate('!!('+expr+' && '+expr+'.getClientRects().length && !'+expr+'.disabled)'),context||s);
    await evaluate(expr+'.click()');
  };
  const has=async (s,text)=>until(()=>evaluate(q(s)+'?.textContent.includes('+JSON.stringify(text)+')'),s+' '+text);
  const byText=async (text, container='#intelligence')=>{
    const expr='[...('+q(container)+'?.querySelectorAll("button")??[])].find(b=>b.textContent.trim()==='+JSON.stringify(text)+'&&b.getClientRects().length&&!b.disabled)';
    await until(()=>evaluate('!!('+expr+')'),text);
    await evaluate('('+expr+').click()');
  };
  const size=(width,height,mobile=false)=>cdp('Emulation.setDeviceMetricsOverride',{
    width,height,deviceScaleFactor:1,mobile,screenWidth:width,screenHeight:height,
  });
  const shot=async name=>{
    await evaluate('document.fonts.ready.then(()=>true)');
    assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+1'));
    const {data}=await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
    await writeFile(join(output,name+'.png'),Buffer.from(data,'base64'));
  };
  const open=async title=>{
    await cdp('Page.navigate',{url:origin+'/classic'});
    await click('[data-job-id="'+job+'"]');
    await click('#open-report');
    await has('.w2-title',title);
    await until(()=>evaluate('document.getElementById("result-player").readyState>0 || !document.getElementById("reload-audio").classList.contains("hidden")'),'audio metadata or error');
  };
  const remote=async (path,body)=>{
    const options=body===undefined?{}:{method:'PUT',body:JSON.stringify(body)};
    return evaluate(`(async()=>{
      const response=await fetch(${JSON.stringify(path)},{
        ...${JSON.stringify(options)}, headers:{'Content-Type':'application/json',
          'X-PersianASR-Token':document.querySelector('meta[name=studio-token]').content}
      });
      return {status:response.status,json:await response.json()};
    })()`);
  };
  const select=(fact,ref=1)=>click('[data-fact="'+fact+'"] .w2-citation:nth-child('+ref+')');
  const intercept=async (suffix,transform)=>{
    await evaluate(`(()=>{
      const original=window.fetch;
      window.fetch=async (...args)=>{
        const response=await original(...args);
        if(!String(args[0]).endsWith(${JSON.stringify(suffix)})) return response;
        window.fetch=original;
        const value=await response.json();
        return new Response(JSON.stringify((${transform.toString()})(value)),
          {status:response.status,headers:{'Content-Type':'application/json'}});
      };
    })()`);
  };
  if(mode?.startsWith('p1-')){
    await require('./p1_review_scenarios.cjs')({
      mode,base,open,click,has,byText,remote,evaluate,size,shot,until,
    });
    return;
  }
  if(mode?.startsWith('w36-')){
    await require('./w36_summary_scenarios.cjs')({
      mode,base,open,click,has,byText,remote,evaluate,size,shot,until,cdp,output,job,
    });
    return;
  }
  await size(1920,1080);
  if(mode==='missing'){
    await open('عنوان هم‌زمان');
    await select('a-f5',3);
    await has('.w2-inspector .w2-region','مخزن آفلاین');
    assert(await evaluate('[...document.querySelectorAll(".w2-inspector button")].find(b=>b.textContent==="رفتن به زمان شاهد").disabled'));
    assert(await evaluate('!document.querySelector(".w2-inspector").textContent.includes("رفتن به بخش در متن جلسه")'));
    await shot('missing-audio-stale-1920x1080');
    console.log('PASS D: missing audio offers immutable text with seek disabled');
    return;
  }
  await open('آمادگی گزارش آزمایشی آفلاین');
  await has('.w2-main','مسئول: نامشخص');
  await has('.w2-main','چه کسی مجوز انتشار');
  await select('a-f8');
  await has('.w2-inspector .w2-region','چه کسی مجوز انتشار');
  await has('.w2-inspector','بدون زمان');
  assert(await evaluate('[...document.querySelectorAll(".w2-inspector button")].find(b=>b.textContent==="رفتن به زمان شاهد").disabled'));
  await byText('بستن','.w2-inspector');
  await evaluate(`(()=>{
    const original=drafts.load.bind(drafts);
    drafts.load=(...args)=>new Promise(resolve=>{
      drafts.load=original;
      window.resumeDraftRead=()=>original(...args).finally(resolve);
    });
    document.querySelector('#open-report').click();
    document.querySelector('#open-transcript').click();
  })()`);
  await evaluate('window.resumeDraftRead()');
  assert.equal(await evaluate('document.querySelector("#result").dataset.pane'),'transcript',
    'a delayed report open must respect the later transcript selection');
  await click('#open-report');
  await has('.w2-main','چه کسی مجوز انتشار');
  console.log('PASS A: canonical production report loaded, including null owner and open question');
  console.log('PASS negative: untimed region remains text-only, delayed navigation honors the latest selection');
  for(const [width,height] of [[1920,1080],[1440,900],[1366,768],[1024,768],[390,844],[320,720]]){
    await size(width,height,width<=390);
    await evaluate('window.scrollTo(0,0)');
    if(width>1050){
      await select('a-f5',3);
      await has('.w2-inspector .w2-region','مخزن آفلاین');
    }
    await shot('studio-'+width+'x'+height);
    if(width>1050) await byText('بستن','.w2-inspector');
  }
  await size(390,844,true);
  await select('a-f5',1);
  await has('.w2-drawer blockquote','تصویب شد');
  await click('.w2-drawer [data-evidence-control="ref-2"]');
  await has('.w2-drawer .w2-region','مخزن آفلاین');
  await shot('drawer-390x844');
  await cdp('Input.dispatchKeyEvent',{type:'rawKeyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  await cdp('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  await until(()=>evaluate('document.activeElement===document.querySelector("[data-fact=a-f5] .w2-citation")'),'focus restored to originating citation');
  console.log('PASS L: mobile drawer, multi-reference navigation and real Escape focus restoration');
  await size(1920,1080);
  await select('a-f5',3);
  await has('.w2-inspector blockquote','تصویب شد گزارش فقط در مخزن آفلاین تیم بماند.');
  await has('.w2-inspector .w2-region','مخزن آفلاین');
  console.log('PASS B: exact multi-region source quotation and matching region payload');
  await byText('رفتن به زمان شاهد','.w2-inspector');
  await until(()=>evaluate('Math.abs(document.getElementById("result-player").currentTime-7.5)<0.1'),'associated audio seek');
  await click('.w2-timeline summary');
  await has('.w2-timeline','۰۱');
  await shot('timeline-1920x1080');
  await byText('رفتن به بخش در متن جلسه','.w2-inspector');
  await until(()=>evaluate('document.getElementById("result").dataset.pane==="transcript" && document.activeElement.value?.includes("مخزن آفلاین")'),'exact transcript row focus');
  console.log('PASS C/D: original audio seek and current transcript region selection');
  await click('#open-report');
  await click('#w2-tab-recap');
  await has('.w2-main','تهیهٔ نسخهٔ پشتیبان');
  await shot('recap-1920x1080');
  await click('#w2-tab-report');
  await has('.w2-main','کیفیت و بازبینی');
  await shot('report-1920x1080');
  await size(320,720,true);
  await shot('report-320x720');
  await evaluate('[...document.querySelectorAll(".w2-document h5")].find(h=>h.textContent==="نتایج آزمون پشتیبان").scrollIntoView()');
  await shot('report-long-scroll-320x720');
  await size(1920,1080);
  await click('#w2-tab-ledger');
  await byText('ویرایش گزارش');
  const setField=async (selector,text)=>evaluate(`(()=>{
    const field=document.querySelector(${JSON.stringify(selector)});
    field.value=${JSON.stringify(text)};
    field.dispatchEvent(new InputEvent("input",{bubbles:true}));
    return true;
  })()`);
  const setTitle=text=>setField('.w2-form input',text);
  await setTitle('آزمون شکست ذخیره');
  await byText('ذخیرهٔ گزارش');
  await has('.w2-form .w2-status','ثبت تأیید نشد');
  assert.equal((await remote(base+'/meeting-intelligence')).json.report.revision,2);
  assert(await evaluate('document.querySelector(".w2-form input").value==="آزمون شکست ذخیره"'));
  assert(!await evaluate('document.querySelector(".w2-title").textContent.includes("آزمون شکست ذخیره")'));
  console.log('PASS negative: real store replacement failure preserves the committed report and unsaved editor');
  await setTitle('عنوان ویرایش‌شدهٔ جلسه');
  await setField('.w2-form input[pattern]','1406-12-31');
  await byText('ذخیرهٔ گزارش');
  await has('.w2-form .w2-status','ثبت تأیید نشد');
  assert.equal((await remote(base+'/meeting-intelligence')).json.report.revision,2);
  await setField('.w2-form input[pattern]','1406-02-14');
  await click('.w2-edit-group:nth-of-type(3) summary');
  const amended='برای تهیهٔ یک نسخهٔ پشتیبان تعهد ثبت شد.';
  await setField('.w2-edit-group:nth-of-type(3) label:nth-of-type(7) textarea',amended);
  await byText('ذخیرهٔ گزارش');
  await has('.w2-title','عنوان ویرایش‌شدهٔ جلسه');
  await open('عنوان ویرایش‌شدهٔ جلسه');
  const edited=(await remote(base+'/meeting-intelligence')).json.report;
  const changedFact=edited.facts.find(f=>f.text===amended);
  assert(changedFact && changedFact.id!=='a-f7' && changedFact.owner===null);
  assert(edited.presentation.quick_recap.some(line=>line.fact_ids.includes(changedFact.id)));
  assert(edited.presentation.topics.some(topic=>topic.fact_ids.includes(changedFact.id)));
  console.log('PASS E: explicit edit, server confirmation and page reload');
  await byText('بازبینی گزارش');
  await click('.w2-dialog input[type=checkbox]');
  await byText('ثبت بازبینی این نسخه');
  await has('.w2-context .w2-meta','بازبینی‌شده');
  assert.equal((await remote(base+'/meeting-intelligence')).json.report.revision,4);
  console.log('PASS F: explicit review created a new server-confirmed reviewed revision');
  await click('#w2-history');
  await byText('نسخهٔ ۱','.w2-dialog');
  await has('.w2-status','فقط خواندنی');
  assert(!await evaluate('[...document.querySelectorAll("#intelligence button")].some(b=>b.textContent==="ویرایش گزارش")'));
  await select('a-f5',3);
  await has('.w2-inspector','گزارش نسخهٔ ۱');
  await shot('history-1920x1080');
  await byText('بستن','.w2-inspector');
  const old=(await remote(base+'/meeting-intelligence?revision=1')).json.report;
  const historicalRef=old.facts.find(f=>f.id==='a-f5').evidence[2];
  await intercept('-region?revision=1&region='+historicalRef.region_id, payload=>({
    ...payload,source:{...payload.source,fingerprint:'0'.repeat(64)},
  }));
  await select('a-f5',3);
  await has('.w2-inspector .w2-warning','شاهد در متن مبنا باز نشد');
  assert(!await evaluate('document.querySelector(".w2-inspector blockquote, .w2-inspector .w2-region")'),
    'an unresolved historical citation must not be presented as an authenticated quotation');
  await byText('بستن','.w2-inspector');
  await select('a-f5',3);
  await has('.w2-inspector .w2-region','مخزن آفلاین');
  console.log('PASS negative: a mismatched historical fingerprint hides unverified source content');
  console.log('PASS G: read-only historical report with exact saved source');
  await byText('بستن','.w2-inspector');
  await byText('نسخهٔ جاری');
  await has('.w2-title','عنوان ویرایش‌شدهٔ جلسه');
  await byText('ویرایش گزارش');
  await setTitle('ویرایش محلی حفظ شود');
  const discard=await evaluate(`(()=>{
    const e=new Event('beforeunload',{cancelable:true});
    return !window.dispatchEvent(e);
  })()`);
  assert(discard);
  await click('#open-transcript');
  await click('#open-report');
  await until(()=>evaluate('document.querySelector(".w2-form input")?.value==="ویرایش محلی حفظ شود"'),'unsaved report survives navigation');
  await intercept('/meeting-intelligence',payload=>({...payload,report:{...payload.report,schema_version:'future'}}));
  await byText('بررسی نسخهٔ جاری');
  await has('#intelligence .w2-warning','خواندن گزارش ممکن نشد');
  assert(await evaluate('[...document.querySelectorAll("#intelligence button")].some(b=>b.textContent==="دریافت پیش‌نویس JSON")'),
    'a failed report read must preserve access to the local recovery copy');
  await byText('تلاش دوباره');
  await until(()=>evaluate('document.querySelector(".w2-form input")?.value==="ویرایش محلی حفظ شود"'),'draft recovered after read failure');
  await intercept('/meeting-intelligence',payload=>({...payload,evidence_index:payload.evidence_index.slice(0,-1)}));
  await byText('بررسی نسخهٔ جاری');
  await has('#intelligence .w2-warning','خواندن گزارش ممکن نشد');
  await shot('invalid-report-1920x1080');
  await byText('تلاش دوباره');
  await until(()=>evaluate('document.querySelector(".w2-form input")?.value==="ویرایش محلی حفظ شود"'),'draft recovered when citations return');
  console.log('PASS negative: unsaved navigation, unload guard, invalid read envelope and missing evidence index');
  const current=(await remote(base+'/meeting-intelligence')).json.report;
  const transcript=(await remote(base+'/transcript')).json;
  const result=await remote(base+'/meeting-intelligence',{
    expected_revision:4,expected_source_fingerprint:current.source.fingerprint,
    overview:{title:'عنوان هم‌زمان',meeting_date:current.overview.meeting_date,context_fact_ids:current.overview.context_fact_ids},
    facts:current.facts,presentation:{quick_recap:current.presentation.quick_recap,topics:current.presentation.topics},
    assessed_region_ids:transcript.regions.map(r=>r.id),abstentions:current.quality.abstentions,
  });
  assert.equal(result.status,200);
  await byText('ذخیرهٔ گزارش');
  await has('.w2-form .w2-status','ویرایش شما حفظ شده است');
  assert.equal(await evaluate('document.querySelector(".w2-form input").value'),'ویرایش محلی حفظ شود');
  assert.equal((await remote(base+'/meeting-intelligence')).json.report.overview.title,'عنوان هم‌زمان');
  await shot('conflict-1920x1080');
  await byText('بررسی نسخهٔ جاری');
  await has('.w2-title','عنوان هم‌زمان');
  assert(await evaluate('document.querySelector(".w2-form button[type=submit]").disabled'));
  console.log('PASS H: conflict preserves local text and exposes current server revision');
  const regionTexts=Object.fromEntries(transcript.regions.map((r,i)=>[r.id,i===5?'متن جاری تغییر کرده است.':r.text]));
  assert.equal((await remote(base+'/region-draft',{revision:0,text:Object.values(regionTexts).join(''),region_texts:regionTexts})).status,200);
  await byText('بررسی نسخهٔ جاری');
  await has('.w2-status','متن جلسه تغییر کرده است');
  await select('a-f5',3);
  await has('.w2-inspector .w2-region','تصمیم ماندن گزارش');
  assert(!await evaluate('document.querySelector(".w2-inspector").textContent.includes("رفتن به بخش در متن جلسه")'));
  await shot('stale-1920x1080');
  console.log('PASS I: source change invalidated current actions and preserved old quotation');
  await click('#new-session');
  await click('#tab-record');
  await click('#record-start');
  await until(()=>evaluate('document.querySelector("#capture").classList.contains("recording")'),'synthetic microphone recording');
  await sleep(700);
  await click('#record-stop');
  await until(()=>evaluate('!document.querySelector("#save-recording").classList.contains("hidden")'),'recorded WAV preview');
  await click('#tab-upload');
  const {root}=await cdp('DOM.getDocument');
  const {nodeId}=await cdp('DOM.querySelector',{nodeId:root.nodeId,selector:'#audio-file'});
  await cdp('DOM.setFileInputFiles',{nodeId,files:[wav]});
  await click('#start');
  await until(()=>evaluate('document.querySelector("#workspace").dataset.page==="session" && document.querySelector("#result").getClientRects().length>0'),'synthetic ASR submission');
  await click('#open-report');
  await has('#intelligence','هنوز گزارشی ثبت نشده است');
  await shot('empty-1920x1080');
  console.log('PASS K: Chrome fake microphone recorded a WAV, studio upload completed and empty report rendered');
}).catch(error=>{console.error(error);process.exitCode=1;});
