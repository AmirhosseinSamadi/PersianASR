'use strict';
const assert=require('node:assert/strict');
const {join}=require('node:path');
const {writeFile}=require('node:fs/promises');
const {pathToFileURL}=require('node:url');

module.exports=async function verify({cdp,root,evalJS,act,click,press,size,snap,until}){
  const home=pathToFileURL(join(root,'index.html')).href;
  const measured=[];
  async function ready(title){
    await until(()=>evalJS('document.readyState==="complete" && document.querySelector("h1")?.textContent==='+JSON.stringify(title)),'meeting '+title);
    await evalJS('document.fonts.ready.then(()=>true)');
  }
  async function input(selector,value){
    await evalJS('(()=>{const e=document.querySelector('+JSON.stringify(selector)+'); e.value='+JSON.stringify(value)+';e.dispatchEvent(new Event("input",{bubbles:true}));})()');
  }
  async function chooseSpeaker(value){
    await evalJS('(()=>{const e=document.querySelector("#filter");e.value="'+value+'";e.dispatchEvent(new Event("change",{bubbles:true}));})()');
  }
  async function tap(selector){
    const at=await evalJS('(()=>{const e=document.querySelector('+JSON.stringify(selector)+');e.scrollIntoView({block:"nearest"});const b=e.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2};})()');
    await cdp('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[at]});
    await cdp('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  }
  for(const [w,h] of [[1440,900],[1366,768],[1920,1080],[390,844]]){
    const phone=w<741, stamp=w+'x'+h, shot=n=>snap(n+'-'+stamp);
    await size(w,h);
    await cdp('Emulation.setTouchEmulationEnabled',{enabled:phone});
    // Only the disposable automated profile is used for these fresh-start cases.
    await evalJS('localStorage.removeItem("canvas-edition:saffron-iris:prefs");localStorage.removeItem("canvas-edition:prefs");localStorage.removeItem("canvas-edition:book")');
    await cdp('Page.navigate',{url:home});
    await ready('بازطراحی باغ‌راه نارون');
    assert.equal(await evalJS('document.documentElement.dataset.theme'),'saffron-dream');
    assert.equal(await evalJS('document.querySelector("#inspector").hidden'),phone);
    await shot('01-document');
    if(phone)await tap('#toolbar [data-act=panel]');
    await press('coverSize','compact');
    if(phone)await tap('#inspector [data-act=panel]');
    const compact=await evalJS('document.querySelector(".cover img").getBoundingClientRect().height');
    const decisionY=await evalJS('document.querySelector("#f-route").getBoundingClientRect().top');
    await shot('02-compact');
    if(w===1366)assert(decisionY+20<h,'compact cover puts actionable content above fold: '+decisionY);
    if(phone)await tap('#toolbar [data-act=panel]');
    await press('coverSize','immersive');await press('theme','saffron-dream');
    if(phone)await tap('#inspector [data-act=panel]');
    const immersive=await evalJS('document.querySelector(".cover img").getBoundingClientRect().height');
    assert(immersive>compact+65);
    await shot('03-immersive-saffron');
    if(phone)await tap('#toolbar [data-act=panel]');
    await press('coverSize','standard');await press('theme','nocturne');await click('[data-pref=dark]');
    if(phone)await tap('#inspector [data-act=panel]');
    await shot('04-dark');
    if(phone)await tap('#toolbar [data-act=panel]');
    await click('[data-pref=dark]');await press('theme','saffron-dream');
    if(phone)await tap('#inspector [data-act=panel]');
    await evalJS('document.querySelector("#canvas").scrollTop=170');
    const start=await evalJS('document.querySelector("#canvas").scrollTop');
    await press('outline');await shot('05-outline');
    await press('outline-jump','questions');await press('outline');await press('outline-return');
    assert(Math.abs(await evalJS('document.querySelector("#canvas").scrollTop')-start)<2);
    await press('evidence','route');assert.equal(await evalJS('document.querySelectorAll(".source-card").length'),2);
    await shot('06-evidence');
    if(phone)await tap('#inspector [data-act=panel]');
    await press('finding','map');await press('edit','map');await shot('07-inline-review');
    await input('[name=due]','دوشنبه');await click('#finding-form button.primary');await press('accept','map');
    assert(await evalJS('active().findings.find(f=>f.id==="map").due==="دوشنبه"'));
    const original=await evalJS('document.querySelector("#canvas").scrollTop');
    await click('#inspector '+act('mode','audio'));await press('expand-reader');
    await chooseSpeaker(1);await input('#transcript-query','دوشنبه');
    assert.equal(await evalJS('document.querySelectorAll("#reader [data-line]").length'),1);
    await press('excerpt','1');
    await until(()=>evalJS('!audio.paused && audio.currentTime>=2.418'),'synchronized garden playback');
    assert.equal(await evalJS('document.querySelector("#reader .current")?.dataset.line'),'1');
    await press('reader-return');
    assert(Math.abs(await evalJS('document.querySelector("#canvas").scrollTop')-original)<2,'restore reading position');
    assert(await evalJS('ui.mode==="finding" && ui.selected==="map"'),'restore reviewed finding in the inspector');
    await press('menu');await press('switch-fixture');await ready('آمادگی انتشار سامانهٔ آبیاری');
    const metrics=await evalJS('({minutes:meeting.minutes,speakers:people.length,topics:meeting.topics.length,turns:excerpts.length,words:excerpts.map(e=>e.text.trim().split(/\\s+/).length).reduce((a,b)=>a+b),decisions:initialFindings.filter(f=>f.kind==="decision").length,actions:initialFindings.filter(f=>f.kind==="action").length,questions:initialFindings.filter(f=>f.kind==="question").length,conditions:initialFindings.filter(f=>f.condition).length,clips:excerpts.filter(e=>e.voice).length,refs:initialFindings.every(f=>f.refs.every(i=>!!excerpts[i])),ordered:timing.starts.every((t,i)=>!i||t>timing.starts[i-1])})');
    assert(metrics.refs&&metrics.ordered&&metrics.decisions>=10&&metrics.actions>=15&&metrics.speakers===6&&metrics.turns>=60);
    await press('outline');await press('outline-jump','decisions');await shot('08-long-meeting');
    if(phone)await tap('#toolbar [data-act=panel]');
    await click('#inspector '+act('mode','audio'));await press('expand-reader');
    await shot('09-transcript');
    await input('#transcript-query','API');
    // Search the transcript text and chapter headings as well as named participants.
    assert(await evalJS('document.querySelectorAll("#reader [data-line]").length>1'));
    await press('turn-next');await input('#transcript-query','هرگزپیدانخواهدشد');
    assert(await evalJS('!!document.querySelector(".transcript-empty")'));
    await input('#transcript-query','');await chooseSpeaker(0);
    const late=await evalJS('excerpts.findIndex(e=>e.voice==="launch")');
    await press('excerpt',String(late));await until(()=>evalJS('audio.currentTime>0 && audio.src.endsWith("tech-launch.wav")'),'late technical excerpt');
    await until(()=>evalJS('document.querySelector("#reader .current")?.dataset.line==='+JSON.stringify(String(late))),'speaker/source alignment');
    await shot('10-listening');
    const widths=await evalJS('["#reader","#transcript-scroll"].map(s=>{const el=document.querySelector(s);return el.scrollWidth-el.clientWidth})');
    assert(widths.every(n=>n<=1),'horizontal transcript overflow '+widths);
    if(phone)assert(await evalJS('document.querySelector("#seek").getBoundingClientRect().height>=44'));
    await press('to-doc',String(late));assert(await evalJS('document.querySelector("#reader").hidden'));
    const savedReadingPosition=await evalJS('reading.listScroll');
    await press('resume-reading');assert(await evalJS('!document.querySelector("#reader").hidden'));
    assert(Math.abs(savedReadingPosition-await evalJS('document.querySelector("#transcript-scroll").scrollTop'))<2,'restore transcript position');
    const targets=await evalJS('Array.from(document.querySelectorAll("#reader button,#reader select,#reader input[type=search]")).filter(n=>n.getClientRects().length&&!n.disabled).map(n=>({label:n.getAttribute("aria-label")||n.textContent.trim(),w:Math.round(n.getBoundingClientRect().width),h:Math.round(n.getBoundingClientRect().height)}))');
    if(phone)assert(targets.every(t=>t.w>=44&&t.h>=44),'mobile reader targets '+JSON.stringify(targets.filter(t=>t.w<44||t.h<44)));
    await input('#transcript-query','API');
    await press('reader-return');
    if(phone && await evalJS('!document.querySelector("#inspector").hidden'))await tap('#inspector [data-act=panel]');
    const silent=await evalJS('initialFindings.find(f=>!excerpts[f.refs[0]].voice && excerpts[f.refs[0]].who!==0).refs[0]');
    await press('evidence','tech-'+silent);
    assert.equal(await evalJS('document.querySelectorAll(".source-card").length'),1);
    assert.equal(await evalJS('document.querySelectorAll(".source-card [data-act=excerpt]").length'),0);
    await click('.source-card '+act('read-line',String(silent)));
    assert.equal(await evalJS('document.querySelector("#reader .located")?.dataset.line'),String(silent));
    measured.push({viewport:stamp,compact,immersive,firstDecisionY:decisionY,fixture:metrics,mobileTargets:phone?targets.length:null});
    console.log('PASS '+stamp+' covers, outline/return, evidence, edit, filtered transcript, synchronized source, restore, long meeting, mobile layout');
  }
  await writeFile(join(root,'qa','saffron-layout-results.json'),JSON.stringify(measured,null,2)+'\n');
};

