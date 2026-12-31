'use strict';
const assert=require('node:assert/strict');
const {mkdir,mkdtemp,writeFile,readFile}=require('node:fs/promises');
const {tmpdir}=require('node:os');
const {join,resolve}=require('node:path');
const {createHash}=require('node:crypto');
const {performance}=require('node:perf_hooks');
const {useChrome,server,until}=require('./accept_p2_canvas.cjs');

const stabilization=process.env.P3_1_CANVAS==='1';
const root=resolve(__dirname,'..'), out=join(root,stabilization?'docs/product/p3-1-audio':'docs/product/p3-speakers');
const assets=join(root,'outputs/p3-speakers-approved');
const fixture=stabilization?'controlled-two-voices.wav':'controlled-two-voices-short.wav';
process.env.PERSIANASR_SPEAKER_BUNDLE=assets;
process.env.HF_HUB_OFFLINE='1';
process.env.TRANSFORMERS_OFFLINE='1';

async function run(){
  const resume=process.env.P3_CANVAS_RESUME;
  const jobId=process.env.P3_CANVAS_JOB;
  const tmp=resume?join(tmpdir(),resume):await mkdtemp(join(tmpdir(),'p3-canvas-'));
  if(resume){
    assert(/^p3-canvas-[a-zA-Z0-9]+$/.test(resume)&&/^[0-9a-f-]{36}$/.test(jobId));
    assert.equal(await readFile(join(tmp,'p2-test-store'),'utf8'),'isolated controlled P3 browser fixture');
  }else await writeFile(join(tmp,'p2-test-store'),'isolated controlled P3 browser fixture');
  await mkdir(out,{recursive:true});
  const store=join(tmp,'jobs'),result={steps:[],captures:[],resources:[],passed:false};
  result.fixture_sha256=createHash('sha256').update(await readFile(join(assets,fixture))).digest('hex');
  if(stabilization)assert.equal(result.fixture_sha256,'5d897c5975852b63d3b3d2f685a5140e69bd3a158eef358b327117fb32b7d57c');
  let svc=await server(store);
  try{
    await useChrome(async cdp=>{
      const ev=async expression=>{
        const r=await cdp('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true,userGesture:true});
        if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);
        return r.result.value;
      };
      const wait=(expression,label=expression,attempts=350)=>until(()=>ev(expression),label,attempts);
      const act=async selector=>{
        const q=JSON.stringify(selector);
        await wait('(()=>{const e=document.querySelector('+q+');return e&&!e.disabled&&e.getClientRects().length;})()','visible '+selector);
        const point=await ev('(()=>{const e=document.querySelector('+q+');e.scrollIntoView({block:"center"});const b=e.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2};})()');
        for(const type of ['mousePressed','mouseReleased'])await cdp('Input.dispatchMouseEvent',{type,...point,button:'left',clickCount:1});
      };
      const select=(selector,value)=>ev('(()=>{const x=document.querySelector('+JSON.stringify(selector)+');x.value='+JSON.stringify(value)+';x.dispatchEvent(new Event("change",{bubbles:true}));})()');
      const byText=async label=>{
        const key=JSON.stringify(label);
        await wait('[...document.querySelectorAll("button")].some(b=>b.textContent.trim()==='+key+'&&!b.disabled&&b.getClientRects().length)','enabled '+label);
        await ev('[...document.querySelectorAll("button")].find(b=>b.textContent.trim()==='+key+'&&!b.disabled&&b.getClientRects().length).click()');
      };
      const size=(width,height)=>cdp('Emulation.setDeviceMetricsOverride',{width,height,mobile:false,deviceScaleFactor:1});
      const shot=async label=>{
        await ev('document.fonts.ready.then(()=>true)');
        assert(await ev('document.documentElement.scrollWidth <= innerWidth+1'));
        const name=label+'-'+await ev('innerWidth+"x"+innerHeight')+'.png';
        const {data}=await cdp('Page.captureScreenshot',{format:'png'});
        await writeFile(join(out,name),Buffer.from(data,'base64'));
        result.captures.push(name);
      };
      await size(1440,900);
      await cdp('Page.navigate',{url:svc.origin+(resume?'/#meeting='+jobId:'/#new')});
      let uploadStarted;
      if(!resume){
      await wait('!!document.querySelector("#file")');
      const {root:dom}=await cdp('DOM.getDocument');
      const {nodeId}=await cdp('DOM.querySelector',{nodeId:dom.nodeId,selector:'#file'});
      await cdp('DOM.setFileInputFiles',{nodeId,files:[join(assets,fixture)]});
      await wait('chosenFile?.name==='+JSON.stringify(fixture));
      uploadStarted=performance.now();
      await act('[data-act=submit]');
      }
      await wait('typeof screenName!=="undefined"&&((screenName==="document" && speakerView?.eligible)||["failed","cancelled","interrupted"].includes(activeJob?.status))','native ASR and receipt',1500);
      assert.equal(await ev('activeJob.status'),'done',await ev('activeJob.error'));
      const job=await ev('activeJob.id');
      result.asr=await ev('({job:activeJob.id,model:activeJob.result.model.id,regions:source.regions.length})');
      if(stabilization){
        result.asr={...result.asr,...await ev('({routing:activeJob.routing, execution:activeJob.execution, processing:activeJob.result.processing, checkpoints:activeJob.checkpoints,frames:activeJob.transcript.frames,handles:activeJob.transcript.sources,region_geometry:source.regions.map(({id,start,end,source_chunk,alignment})=>({id,start,end,source_chunk,alignment}))})')};
        if(uploadStarted)result.asr.upload_to_document_seconds=(performance.now()-uploadStarted)/1000;
        const asr=result.asr;
        assert.equal(asr.routing.total_chunks,2);
        assert.equal(asr.checkpoints.durable_chunks,2);
        assert.equal(asr.execution.actual_compute_type,'int8_float32');
        assert.equal(asr.execution.fallback_occurred,false);
        const original=await ev('json("/api/jobs/"+activeJob.id+"/files/chunks")');
        assert.equal(original.chunks.length,2);
        const merged=await ev('activeJob.result.segments');
        const offset=original.original_audio?.sample_rate??asr.routing.sample_rate;
        const global=original.chunks.flatMap(c=>c.local_result.segments.map(r=>[
          Math.max(c.start_frame/offset,Math.min(c.end_frame/offset,r.start+c.start_frame/offset)),
          Math.max(c.start_frame/offset,Math.min(c.end_frame/offset,r.end+c.start_frame/offset))
        ]));
        assert(global.length>0&&merged.length===global.length);
        result.timestamp_max_error_seconds=Math.max(...merged.flatMap((r,i)=>[Math.abs(r.start-global[i][0]),Math.abs(r.end-global[i][1])]));
        assert(result.timestamp_max_error_seconds<1e-8);
        assert(asr.region_geometry.some(r=>r.source_chunk===1&&r.start>=20));
      }
      result.steps.push('Native ASR completed through Canvas and issued a valid intake receipt.');
      if(!(await ev('report.report?.quality.review.status==="reviewed"'))){
        if(!(await ev('!!report.report'))){
          await act('[data-act=add][data-val=open_question]');
          await select('.inline-editor textarea','آیا منظور همین بخش از متن است؟');
          await byText('پیوست متن انتخاب‌شده یا تمام بخش');await byText('ثبت گزاره');
          await wait('report.report?.facts.length===1 && !report.working');
        }
        if(await ev('report.pendingFindings>0')){
          await act('[data-review-action=accept]');
          await wait('report.pendingFindings===0 && !report.working');
        }
        if(!(await ev('report.report?.quality.source_coverage==="complete"'))){
          await act('[data-act=metadata]');await act('.w2-form input[type=checkbox]');await byText('ذخیرهٔ گزارش');
        }
        await wait('report.report?.quality.source_coverage==="complete" && !report.draft && !report.working');
        await act('[data-act=finalize]');await act('dialog[open] input[type=checkbox]');
        await byText('تأیید نهایی این نسخه');await wait('report.report?.quality.review.status==="reviewed"');
      }
      if(!(await ev('report.summaryAPI().then(v=>!!v.version?.review_of)'))){
        if(!(await ev('report.summaryAPI().then(v=>!!v.version)')))await byText('ترکیب گزارش');
        await byText('بازبینی ترکیب');await act('dialog[open] input[type=checkbox]');
        await act('dialog[open] button[type=submit]');
      }
      await wait('report.summaryAPI().then(v=>!!v.version?.review_of)','reviewed summary');
      const reportVersion=await ev('report.report.revision');
      const approvedReport=await ev('report.json("?revision="+report.report.revision)');
      const summary=await ev('report.summaryAPI().then(v=>v.version.revision)');
      const exportReceipt=await ev('report.summaryAPI("-export?summary='+summary+'")');
      if(stabilization){
        await act('[data-fact] .w2-citation');
        await wait('report.selection?.region && Number.isFinite(report.selection.entry.start)');
        const onset=await ev('report.selection.entry.start');
        await byText('شنیدن شاهد از '+await ev('stamp(report.selection.entry.start)'));
        const heard=await wait('!audio.paused && audio.currentTime>=0.02?({clock:audio.currentTime}):null','bound evidence playback');
        result.evidence_playback={target_seconds:onset,first_observed_media_seconds:heard.clock};
        await ev('audio.pause()');await shot('exact-evidence');
      }
      await act('[data-act=people]');
      let speakerStarted;
      if(!resume){speakerStarted=performance.now();await act('[data-act=speaker-start]');}
      await wait('speakerView?.status==="ready"','native speaker output in Canvas',1700);
      const original=await ev('json(speakerPath()+"/speakers?revision=1")');
      const base=await ev('speakerView.revision.revision');
      const active=await ev('currentTracks()');
      assert.equal(original.tracks.length,2);
      result.native={tracks:original.tracks,overlap_seconds:original.overlap_seconds,turns:original.turns,attribution:original.attribution,task:original.task};
      if(stabilization){
        result.native.browser_seconds=speakerStarted?(performance.now()-speakerStarted)/1000:null;
        result.native.asr_loaded_after=await ev('json("/api/info").then(r=>r.models.filter(m=>m.loaded).map(m=>m.id))');
        assert.deepEqual(result.native.asr_loaded_after,[]);
        assert.equal(original.revision.audio_sha256,result.fixture_sha256);
      }
      await shot('participant-inspector');
      await act('[data-act=speaker-manage]');
      await select('#speaker-edit [name=label]','گویندهٔ آزمایشی');
      await act('#speaker-edit button');
      await wait('speakerView.revision.revision==='+String(base+1));
      await act('#panel-body [data-act=reader]');
      await wait('!!document.querySelector("#speaker-filter")');
      await select('#speaker-filter',active[0].id);
      assert(await ev('[...document.querySelectorAll("[data-region]")].every(e=>speakerView.attribution[e.dataset.region].speakers.includes(speakerFilter))'));
      await select('#speaker-filter','');
      await ev('document.querySelector(".speaker-timeline").open=true');
      if(stabilization)await ev('(window.turnSeek=new Promise(done=>audio.addEventListener("seeked",()=>done(audio.currentTime),{once:true})),true)');
      const selectedTurn=await ev('speakerView.turns.find(t=>t.id===document.querySelector("[data-act=speaker-play]").dataset.val).start_frame/speakerView.sample_rate');
      await act('[data-act=speaker-play]');
      await wait('!audio.paused && audio.currentTime>'+String(selectedTurn+.1));
      if(stabilization){
        const clock=await ev('Promise.race([window.turnSeek,new Promise(done=>setTimeout(()=>done(null),2500))])');
        assert(Number.isFinite(clock));
        result.speaker_seek={target_seconds:selectedTurn,media_seconds:clock,error_seconds:Math.abs(clock-selectedTurn)};
        assert(result.speaker_seek.error_seconds<=.25);
      }
      await ev('audio.pause()');
      await shot('speaker-reader');
      await act('[data-act=speaker-region]');
      await select('#speaker-edit [name=target]',active[1].id);
      await select('#speaker-edit [name=note]','آزمون اصلاح انسانی روی صدای مصنوعی');
      await act('#speaker-edit button');
      await wait('speakerView.revision.revision==='+String(base+2));
      assert(await ev('Object.values(speakerView.attribution).some(a=>a.origin==="human")'));
      await size(390,844);await shot('speaker-reader-mobile');await size(1440,900);
      await act('[data-act=return-doc]');await act('[data-act=people]');
      await act('[data-act=speaker-manage]');await select('#speaker-edit [name=operation]','merge');
      await select('#speaker-edit [name=target]',active[1].id);await act('#speaker-edit button');
      await wait('speakerView.revision.revision==='+String(base+3));assert.equal(await ev('currentTracks().length'),1);
      await act('[data-act=speaker-manage]');await select('#speaker-edit [name=operation]','split');await act('#speaker-edit button');
      await wait('speakerView.revision.revision==='+String(base+4));assert.equal(await ev('currentTracks().length'),2);
      result.steps.push('Canvas renamed, filtered, played verified WAV, corrected a region, merged and split speaker turns.');
      const latest=await ev('speakerView.revision.digest');
      await cdp('Page.navigate',{url:'about:blank'});
      result.resources.push(await svc.stop());svc=null;
      svc=await server(store);
      await cdp('Page.navigate',{url:svc.origin+'/#meeting='+job});
      await wait('typeof speakerView!=="undefined"&&speakerView?.revision?.revision==='+String(base+4));
      assert.equal(await ev('speakerView.revision.digest'),latest);
      await act('[data-act=people]');
      await ev('document.querySelector("#panel-body details").open=true');
      await act('[data-act=speaker-history][data-val="1"]');
      await wait('speakerView.revision.revision===1');
      assert.deepEqual(await ev('speakerView.turns'),original.turns);
      assert.deepEqual(await ev('report.json("?revision='+reportVersion+'")'),approvedReport);
      assert.deepEqual(await ev('report.summaryAPI("-export?summary='+summary+'")'),exportReceipt);
      result.reportIntegrity={report_revision:reportVersion,summary_revision:summary,export_bytes_match:true};
      await shot('speaker-history-after-restart');
      result.steps.push('Restart recovered revision '+(base+4)+', and historical revision 1 retained the exact native turns.');
      await cdp('Page.navigate',{url:'about:blank'});
    });
    result.passed=true;
  }finally{
    if(svc)result.resources.push(await svc.stop());
    await writeFile(join(out,result.passed?'browser-acceptance.json':'browser-attempt.json'),JSON.stringify(result,null,2)+'\n');
  }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
