'use strict';
const {useChrome,until}=require('./accept_p2_canvas.cjs');
const {writeFile}=require('node:fs/promises');
const {setTimeout:sleep}=require('node:timers/promises');
const assert=require('node:assert/strict');
const [url,wav,file]=process.argv.slice(2);
useChrome(async cdp=>{
 const ev=async expression=>{
   const r=await cdp('Runtime.evaluate',{expression,returnByValue:true,userGesture:true});
   if(r.exceptionDetails)throw Error(r.exceptionDetails.text);
   return r.result.value;
 };
 const wait=x=>until(()=>ev(x),x);
 await cdp('Emulation.setDeviceMetricsOverride',{width:1366,height:768,mobile:false,deviceScaleFactor:1});
 await cdp('Page.navigate',{url});
 await wait('!!document.querySelector(".home h1")');
 const click=async k=>{
   const selector=JSON.stringify('[data-act="'+k+'"]');
   await wait('!!document.querySelector('+selector+')');
   await ev('document.querySelector('+selector+').click()');
 };
 await click('new');
 await wait('!!document.querySelector("#file")');
 const {root}=await cdp('DOM.getDocument');
 const {nodeId}=await cdp('DOM.querySelector',{nodeId:root.nodeId,selector:'#file'});
 await cdp('DOM.setFileInputFiles',{nodeId,files:[wav]});
 await wait('!!chosenFile');
 assert.equal(await ev('document.querySelector("#native-model").value'),'profile=small-cpu');
 await click('submit');
 await wait('screenName==="progress" && !!activeJob');
 const terminal=async(expr,fail)=>{
   for(let i=0;i<4000;i++){
     if(await ev(expr))return;
     const e=await ev(fail);
     if(e)throw Error(e);
     await sleep(1000);
   }
   throw Error('timeout '+expr);
 };
 await terminal('screenName==="document" && !!report.data?.current_source_fingerprint','activeJob?.status==="failed" && activeJob.error');
 await click('people');
 await wait('!!document.querySelector("#speaker-count")');
 await ev('document.querySelector("#speaker-count").value="2"');
 await click('speaker-start');
 await terminal('speakerView?.status==="ready"','speakerView?.task?.status==="failed"&&"speaker failed"');
 await click('reader');
 await wait('!!document.querySelector("[data-region]")');
 assert.equal(await ev('source.regions.length'),await ev('document.querySelectorAll("[data-region]").length'));
 assert(await ev('[...document.querySelectorAll("[data-region]")].every(e=>{const a=speakerView.attribution[e.dataset.region];return a.state==="single"?e.innerText.includes(speakerTitle(a.speakers[0])):e.innerText.includes(attributionStates[a.state])})'));
 await writeFile(file,Buffer.from((await cdp('Page.captureScreenshot')).data,'base64'));
}).catch(e=>{console.error(e);process.exitCode=1;});
