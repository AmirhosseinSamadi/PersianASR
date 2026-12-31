'use strict';
const assert=require('node:assert/strict');
const {join}=require('node:path');
const {readFile,writeFile}=require('node:fs/promises');

module.exports=async({ev,wait,click,shot,cdp,job,out,results,until,tmp,original,reportRoute})=>{
  const set=(selector,value)=>ev('(()=>{const e=document.querySelector('+JSON.stringify(selector)+');e.value='+JSON.stringify(value)+';for(const type of ["input","change"])e.dispatchEvent(new Event(type,{bubbles:true}));})()');
  await click('[data-act=library]');
  await click('[data-act=organize][data-val="'+job+'"]');
  await set('.publication [name=name]','بازبینی سامانهٔ نوبت‌دهی');
  await set('.publication [name=tags]','الف'.repeat(15));
  await click('.publication [type=submit]');
  await wait('popup.open&&!!popup.querySelector("[role=alert]").textContent','invalid tag blocked');
  assert.equal(await ev('popup.querySelector("[name=name]").value'),'بازبینی سامانهٔ نوبت‌دهی');
  results.steps.push('Oversize tag failed visibly and retained the form for correction.');
  await set('.publication [name=tags]','عملیات، پشتیبانی');
  await click('.publication [name=favorite]');
  await click('.publication [name=archived]');
  await click('.publication [type=submit]');
  await wait('!document.querySelector(".library-row[data-val=\\"'+job+'\\"]")','archived from main list');
  await set('#filter','archive');
  await click('[data-act=organize][data-val="'+job+'"]');
  await click('.publication [name=archived]');
  await click('.publication [type=submit]');
  await wait('!document.querySelector(".library-row")','archive restored');
  await set('#filter','favorite');
  await set('#library-query','پشتيباني');
  await wait('info.jobs.length===1&&info.jobs[0].id==="'+job+'"','normalized tag match');
  await set('#library-query','تلسکوپ کهکشانی');
  await wait('info.jobs.length===0','no unrelated match');
  await set('#library-query','قطعی');
  await wait('info.jobs.length===1&&info.jobs[0].id==="'+job+'"','transcript match');
  await shot('library-search');
  await click('.library-row');
  await wait('report.report?.revision===3&&!!report.data','reopened');
  await click('[data-act=export]');
  await wait('popup.open&&!!document.querySelector(".publication [name=template]")','publication menu');
  await shot('export-menu');
  await cdp('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:tmp});
  await ev('window.nativeDownload=download;download=(blob,name,type)=>{window.savedExport={name,blob};nativeDownload(blob,name,type)};true');
  const printed=[];
  for(const [template,format] of [['evidence','docx'],['minutes','md'],['transcript','txt'],['transcript','srt'],['transcript','vtt'],['evidence','print'],['actions','docx'],['actions','print']]){
    if(!(await ev('popup.open')))await click('[data-act=export]');
    await wait('popup.open&&!!document.querySelector(".publication [name=template]")');
    await set('.publication [name=template]',template);
    await set('.publication [name=format]',format);
    assert.equal(await ev('popup.querySelector("[name=format]").value'),format);
    if(template==='evidence')await click('.publication [name=times]');
    await click('.publication [type=submit]');
    await wait('!popup.open','export '+format);
    if(format==='print'){
      await wait('document.querySelector("#print-sheet")?.contentDocument?.querySelector("h1")','print preview');
      printed.push([template,await ev('document.querySelector("#print-sheet").srcdoc')]);
    }else{
      const expected=job+'-'+template+'-r3-s2-t1.'+format;
      assert.equal(await ev('savedExport.name'),expected);
      const data=await until(async()=>{try{return await readFile(join(tmp,job+'-'+template+'-r3-s2-t1.'+format));}catch{return false;}},format);
      assert.ok(data.length>20);await writeFile(join(out,template+'.'+format),data);
    }
  }
  assert.deepEqual(await ev('json('+JSON.stringify(reportRoute+'?revision=3')+')'),original);
  await click('[data-act=reader]');
  await click('[data-act=edit-region]');
  await set('.publication textarea','نسخهٔ آزمایشی پس از اصلاح دستی در رونوشت.');
  await click('.publication button[type=submit]');
  await wait('reading&&source.revision===2','edited revision');
  await click('[data-act=return-doc]');
  assert.deepEqual(await ev('json('+JSON.stringify(reportRoute+'?revision=3')+').then(v=>v.report)'),original.report);
  await shot('historical-report');
  results.steps.push('Reviewed composition recovered after restart. Archive, restore, favorite, tag, title and transcript search, downloads and source edit with historical report preservation passed.');
  for(const [name,html] of printed){
    const tree=await cdp('Page.getFrameTree');
    await cdp('Page.setDocumentContent',{frameId:tree.frameTree.frame.id,html});
    await ev('document.fonts.ready.then(()=>true)');
    const pdf=await cdp('Page.printToPDF',{preferCSSPageSize:true,printBackground:true});
    await writeFile(join(out,name+'.pdf'),Buffer.from(pdf.data,'base64'));
  }
};
