'use strict';
const assert=require('node:assert/strict');
const {mkdir,mkdtemp,writeFile}=require('node:fs/promises');
const {tmpdir}=require('node:os');
const {join,resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const {useChrome,server,until}=require('./accept_p2_canvas.cjs');

const root=resolve(__dirname,'..'),out=join(root,'docs/product',process.env.P5_CANVAS==='1'?'p5-product':'p4-assistant');
const bundle=join(root,'outputs/p3-speakers-approved');
const wav=join(bundle,'controlled-two-voices.wav');
process.env.PERSIANASR_SPEAKER_BUNDLE=bundle;
// This only reduces Chrome overhead in the existing browser harness.
process.env.P3_CANVAS_RESUME='p4-isolated-browser';
const text=[
  'تصویب شد به‌روزرسانی سامانهٔ نوبت‌دهی فقط بعد از تأیید کتبی واحد امنیت اجرا شود.',
  'رعنا پذیرفت گزارش بار سامانه را تا چهارشنبه برای گروه عملیات بفرستد.',
  'پیشنهاد شد رمز پشتیبان در کانال عمومی منتشر شود. اعضا آن را صریحاً رد کردند.',
  'در بررسی به‌روزرسانی سامانهٔ نوبت‌دهی، کاهش قطعی و حفظ دسترسی کاربران دلیل بررسی مرحله‌ای بود.',
  'آیا شیفت شب برای نظارت نیروی کافی دارد؟ پاسخ این پرسش هنوز ثبت نشد.',
];

async function run(){
  const tmp=await mkdtemp(join(tmpdir(),'p4-canvas-')),store=join(tmp,'jobs');
  await writeFile(join(tmp,'p2-test-store'),'isolated synthetic P4 Canvas qualification');
  await mkdir(out,{recursive:true});
  const results={passed:false,steps:[],captures:[],resources:[],fixture_note:
    'Authorized P3 English synthetic WAV and actual ASR timing. The five Persian excerpts are controlled human-authored overlays. Audio verifies playback and provenance only, not Persian speech accuracy.'};
  let svc=await server(store);
  try{
    await useChrome(async cdp=>{
      const ev=async expression=>{
        const reply=await cdp('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true,userGesture:true});
        if(reply.exceptionDetails)throw Error(reply.exceptionDetails.exception?.description||reply.exceptionDetails.text);
        return reply.result.value;
      };
      const wait=(expression,label=expression,attempts=475)=>until(async()=>{
        try{return await ev(expression);}
        catch(error){if(/is not defined|context.*destroyed|execution context/i.test(error.message))return false;throw error;}
      },label,attempts);
      async function click(selector){
        const sel=JSON.stringify(selector);
        await wait('(()=>{const e=document.querySelector('+sel+');return e&&!e.disabled&&e.getClientRects().length;})()','button '+selector);
        const point=await ev('(()=>{const e=document.querySelector('+sel+');e.scrollIntoView({block:"center"});const p=e.getBoundingClientRect();return {x:p.x+p.width/2,y:p.y+p.height/2};})()');
        for(const type of ['mousePressed','mouseReleased'])await cdp('Input.dispatchMouseEvent',{type,...point,button:'left',clickCount:1});
      }
      const size=(width,height,mobile=false)=>cdp('Emulation.setDeviceMetricsOverride',{width,height,mobile,deviceScaleFactor:1});
      async function shot(label){
        const size=await ev('({width:innerWidth,height:innerHeight,scroll:document.documentElement.scrollWidth})');
        assert(size.scroll<=size.width,JSON.stringify(size));
        const name=label+'-'+size.width+'x'+size.height+'.png';
        const {data}=await cdp('Page.captureScreenshot',{format:'png'});
        await writeFile(join(out,name),Buffer.from(data,'base64'));
        results.captures.push(name);
      }
      const put=(url,value)=>ev('json('+JSON.stringify(url)+',{method:"PUT",headers:{"Content-Type":"application/json"},body:'+JSON.stringify(JSON.stringify(value))+'})');
      const selector='[data-act=mode][data-val=assistant]';
      const view=()=>ev('json(assistantEndpoint())');
      const receipt=async()=>{const v=await view();return v.turns.at(-1);};
      async function submit(question){
        await wait('document.querySelector("#assistant-question")&&!document.querySelector("#assistant-form button[type=submit]").disabled','assistant input');
        await ev('(()=>{const q=document.querySelector("#assistant-question");q.value='+JSON.stringify(question)+';q.dispatchEvent(new Event("input",{bubbles:true}));})()');
        await click('#assistant-form button[type=submit]');
      }
      async function ask(question,length){
        await submit(question);
        await wait('assistantView?.turns.length==='+length+'&&!assistantBusy(assistantView.task)','answer '+length,800);
        return receipt();
      }
      await size(1440,900);
      await cdp('Page.navigate',{url:svc.origin+'/#new'});
      await wait('!!document.querySelector("#file")','Canvas intake file control');
      const dom=await cdp('DOM.getDocument');
      const {nodeId}=await cdp('DOM.querySelector',{nodeId:dom.root.nodeId,selector:'#file'});
      await cdp('DOM.setFileInputFiles',{nodeId,files:[wav]});
      await click('[data-act=submit]');
      await wait('screenName==="document"&&source?.regions.length===5&&!!report.data','native uploaded and transcribed',800);
      const job=await ev('activeJob.id'),path='/api/jobs/'+job;
      results.job=job;
      const base=await ev('source.regions.map(r=>r.id)');
      await put(path+'/region-draft',{revision:0,title:'آمادگی سامانهٔ نوبت‌دهی',text:text.join(''),
        region_texts:Object.fromEntries(base.map((key,i)=>[key,text[i]]))});
      await ev('openJob('+JSON.stringify(job)+')');
      await wait('source?.revision===1&&!!report.data','variant loaded');
      const fingerprint=await ev('report.data.current_source_fingerprint');
      const fact=(id,kind,state,i,qualifiers={})=>{
        const evidence=[{region_id:base[i],quote:text[i],role:'support'}];
        const q=key=>qualifiers[key]?{text:qualifiers[key],evidence}:null;
        return {id,kind,state,text:text[i],evidence,condition:q('condition'),owner:q('owner'),
          deadline:q('deadline')?{...q('deadline'),normalized:null}:null,relations:[]};
      };
      const facts=[
        fact('trial','conditional_decision','pending_condition',0,{condition:'تأیید کتبی واحد امنیت'}),
        fact('load','action_commitment','committed',1,{owner:'رعنا',deadline:'تا چهارشنبه'}),
        fact('reject-password','confirmed_decision','active',2),
        fact('night','open_question','open',4)
      ];
      const reportRoute=path+'/meeting-intelligence';
      const saved=await put(reportRoute,{expected_revision:0,expected_source_fingerprint:fingerprint,
        overview:{title:'آمادگی سامانهٔ نوبت‌دهی',meeting_date:null,context_fact_ids:[]},facts,
        presentation:{quick_recap:[],topics:[]},assessed_region_ids:base,abstentions:[]});
      assert.equal(saved.revision,1);
      const reviewed=await put(reportRoute+'-finding-review',{expected_revision:1,expected_source_fingerprint:fingerprint,
        operations:facts.map(f=>f.id==='reject-password'?{op:'reject',target_fact_id:f.id,reason:'پیشنهاد رد شد.'}:{op:'accept',target_fact_id:f.id})});
      assert.equal(reviewed.revision,2);
      const completed=await put(reportRoute+'-review',{expected_revision:2,expected_source_fingerprint:fingerprint,acknowledge_uncertainty:true,reviewer_label:'آزمون کنترل‌شده'});
      assert.equal(completed.revision,3);
      const original=await ev('json('+JSON.stringify(reportRoute+'?revision=3')+')');
      if(process.env.P5_CANVAS==='1'){
        for(const [index,operation] of ['generate','review'].entries()){
          await put(path+'/meeting-reviewed-summary',{expected_report_revision:3,
            expected_source_fingerprint:fingerprint,expected_summary_revision:index,
            operation,acknowledge_review:operation==='review'});
        }
      }
      await ev('json('+JSON.stringify(path+'/speaker-analysis?count=2')+',{method:"POST"})');
      await wait('json('+JSON.stringify(path+'/speaker-analysis')+').then(v=>v.status==="completed")','native CPU speakers',800);
      const speaker=await ev('json('+JSON.stringify(path+'/speakers')+')');
      assert.equal(speaker.tracks.length,2);
      const editSpeaker=async (view,edit)=>put(path+'/speakers',{
        expected_revision:view.revision.revision,expected_audio_sha256:view.revision.audio_sha256,
        expected_source_fingerprint:fingerprint,edit
      });
      await editSpeaker(speaker,{operation:'reassign',region:base[3],target:speaker.tracks[0].id,note:'انتساب دستی در نمونهٔ آزمایشی'});
      await ev('openJob('+JSON.stringify(job)+')');
      await wait('report.report?.revision===3&&speakerView?.revision.revision===2','reviewed and diarized meeting');
      results.steps.push('Opened a persisted native-ASR job with reviewed synthetic Persian findings and real native CPU diarization.');
      await click(selector);
      await wait('assistantView?.suggestions.length>0','content-driven suggestions');
      await shot('assistant-ready');
      const factual=await ask('مسئول گزارش بار سامانه کیست؟',1);
      assert.equal(factual.answer.groups[0].fact_id,'load');
      const fields=Object.fromEntries(factual.answer.groups[0].fields);
      assert.equal(fields['مسئول'],'رعنا');assert.equal(fields['مهلت'],'تا چهارشنبه');
      await shot('assistant-reviewed-answer');
      await cdp('Browser.grantPermissions',{origin:svc.origin,permissions:['clipboardReadWrite','clipboardSanitizedWrite']});
      await click('[data-act=assistant-copy]');
      await wait('document.querySelector("#notice").textContent.includes("کپی شد")','answer copied');
      const copied=await ev('navigator.clipboard.readText()');
      assert(copied.includes(factual.answer.groups[0].citations[0].region_id)&&copied.includes('رعنا'));
      const quoteButton='[data-act=assistant-audio]';
      await click(quoteButton);
      await wait('reading&&!audio.paused','authorized audio playback');
      const clock=await ev('audio.currentTime');
      assert(Math.abs(clock-factual.answer.groups[0].citations[0].start)<1);
      results.evidence_playback={target:factual.answer.groups[0].citations[0].start,observed:clock};
      await click('[data-act=return-doc]');
      await wait('panelMode==="assistant"&&assistantView.turns.length===1','return to conversation');
      const follow=await ask('و مهلتش؟',2);assert.equal(follow.answer.groups[0].fact_id,'load');
      const voiced=await ask('گویندهٔ ۱ درباره کاهش قطعی چه گفت؟',3);
      assert(voiced.answer.groups.some(g=>g.citations.some(c=>c.region_id===base[3]&&c.speaker_state==='single')));
      const conditional=await ask('تصمیم مشروط به‌روزرسانی سامانه چه بود؟',4);
      assert.equal(Object.fromEntries(conditional.answer.groups[0].fields)['شرط'],'تأیید کتبی واحد امنیت');
      const missing=await ask('پیوست عقد قرارداد تلسکوپ کهکشانی کجاست؟',5);
      assert.equal(missing.answer.kind,'insufficient');
      const rejected=await ask('کدام تصمیم رمز پشتیبان رد شد؟',6);
      assert.equal(rejected.answer.groups[0].disposition,'rejected');
      const generated=await ask('چرا کاهش قطعی در بررسی به‌روزرسانی مطرح شد؟',7);
      assert.equal(generated.method,'native_excerpt_selection');
      assert.equal(generated.answer.kind,'transcript');
      results.native_answer=generated;results.native_task=(await view()).task;
      await shot('assistant-contextual-answer');
      await submit('چرا امنیت برای به‌روزرسانی سامانه مهم بود؟');
      await wait('assistantBusy(assistantView?.task)','native request queued');
      // Wait until the pinned process has actually been launched. Cancel before decoding completes.
      await until(()=>{
        try {
          return execFileSync('nvidia-smi',['--query-compute-apps=process_name','--format=csv,noheader'],
            {windowsHide:true,encoding:'utf8'}).toLowerCase().includes('llama-server');
        }catch{return false;}
      },'assistant native child owns CUDA',180);
      await click('[data-act=assistant-cancel]');
      await wait('assistantView?.task.status==="cancelled"','cancelled native task');
      assert.equal(await ev('assistantView.turns.length'),7);
      results.cancellation=(await view()).task;
      assert.equal(results.cancellation.diagnostics.native_process_exited,true);
      results.steps.push('Asked factual, contextual, speaker, follow-up, conditional, unanswerable and rejected questions. Played evidence and cancelled an owned native process.');
      const speakerBefore=await ev('json('+JSON.stringify(path+'/speakers')+')');
      await editSpeaker(speakerBefore,{operation:'rename',speaker:speakerBefore.tracks[0].id,label:'گویندهٔ نمونه'});
      await ev('loadSpeakers()');
      await wait('assistantView?.binding?.speaker_revision===3&&assistantView.turns.every(t=>t.historical)','stale state follows the revised speaker overlay');
      assert.equal(await ev('document.querySelectorAll("[data-act=assistant-audio]").length'),0);
      await shot('assistant-historical');
      await size(390,844,true);
      await wait('phone.matches&&document.querySelector("#inspector").hidden','mobile panel collapses');
      await click('#toolbar [data-act=panel]');
      await click(selector);
      await wait('!document.querySelector("#inspector").hidden&&!!document.querySelector(".assistant-turn")','mobile conversation');
      await shot('assistant-mobile');
      await size(1440,900);
      await cdp('Page.navigate',{url:'about:blank'});
      results.resources.push(await svc.stop());svc=await server(store);
      await cdp('Page.navigate',{url:svc.origin+'/#meeting='+job});
      await wait('screenName==="document"&&report.report?.revision===3','after restarting Studio');
      await click(selector);
      await wait('assistantView?.turns.length===7&&assistantView.turns.every(t=>t.historical)','conversation restored');
      assert.deepEqual(await ev('json('+JSON.stringify(reportRoute+'?revision=3')+')'),original);
      const again=await ask('تصمیم مشروط به‌روزرسانی سامانه چه بود؟',8);
      assert.equal(again.historical,false);
      const other=await ev('(async()=>{const wav=await(await api('+JSON.stringify(path+'/audio')+')).blob();return json("/api/jobs?backend=faster-whisper%2Fsmall&mode=auto",{method:"POST",headers:{"Content-Type":"audio/wav"},body:wav});})()');
      await ev('openJob('+JSON.stringify(other.id)+')');
      await wait('screenName==="document"&&!!source?.ready&&activeJob.id==='+JSON.stringify(other.id),'second isolated meeting',800);
      await click(selector);
      await wait('assistantView?.job_id==='+JSON.stringify(other.id),'other history');
      assert.equal(await ev('assistantView.turns.length'),0);
      const cross=await ev('fetch(assistantEndpoint(),{method:"POST",headers:{"Content-Type":"application/json","X-PersianASR-Token":document.querySelector("meta[name=studio-token]").content},body:JSON.stringify({question:"و مهلتش؟",previous:'+JSON.stringify(again.id)+'})}).then(r=>r.status)');
      assert.equal(cross,409);
      await ev('openJob('+JSON.stringify(job)+')');
      await wait('report.report?.revision===3','original meeting after isolation');
      await click(selector);
      await wait('assistantView?.turns.length===8');
      await click('[data-act=assistant-clear]');
      await click('[data-act=assistant-confirm-clear]');
      await wait('assistantView?.turns.length===0','conversation cleared');
      assert.deepEqual(await ev('json('+JSON.stringify(reportRoute+'?revision=3')+')'),original);
      results.steps.push('Verified stale labels, blocked stale playback, regenerated after restart, rejected cross-meeting follow-up and deleted only conversation.');
      if(process.env.P5_CANVAS==='1'){
        await require('./p5_canvas.cjs')({ev,wait,click,shot,cdp,job,out,results,until,tmp,original,reportRoute});
      }
      await cdp('Page.navigate',{url:'about:blank'});
    });
    results.passed=true;
  }finally{
    if(svc)results.resources.push(await svc.stop());
    await writeFile(join(out,results.passed?'browser-acceptance.json':'browser-attempt.json'),JSON.stringify(results,null,2)+'\n');
  }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
