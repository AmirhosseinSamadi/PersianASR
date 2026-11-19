/* Live capture and recovery remain separate from saved-session editing. */
const liveLabels = {idle:'میکروفن خاموش', connecting:'در حال آماده‌سازی پردازشگر', requesting:'در انتظار اجازهٔ میکروفن',
  live:'میکروفن روشن · در حال دریافت صدا', stopping:'در حال پایان دریافت صدا', finishing:'در حال تکمیل پردازش و بررسی ذخیره'};
let liveEdited=false, liveRecovery=null, liveRetryBusy=false, liveJobId=null, liveComplete=false, liveSimulated=false;
const canonicalJob=id=>typeof id==='string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u.test(id);
const recoveryReasons={job_active:'پردازش یا آزادسازی منابع هنوز پایان نیافته است.',worker_busy:'کار دیگری فعال است؛ پس از پایان آن دوباره بررسی کنید.',
  audio_unavailable:'وجود فایل صوتی تأیید نشد.',model_unavailable:'مدل مورد نیاز در دسترس نیست.',state_not_durable:'ذخیرهٔ وضعیت تأیید نشده است؛ فضای دیسک را بررسی کنید.',
  unsupported_status:'این وضعیت از تلاش دوباره پشتیبانی نمی‌کند.',server_closing:'سرویس در حال توقف است.'};
function liveControls(){
  const active=liveClient.state!=='idle', s=info?.streaming;
  $('live-start').disabled=active||liveRetryBusy||!s?.enabled||s.available===false||busy||!!info?.active_job_id||recorder.state!=='idle';
  $('live-stop').disabled=!active;
  $('live-cancel').disabled=!active;
  $('live-help').textContent=!s?.enabled?'گفتار زنده در این اجرا غیرفعال است؛ ضبط و بارگذاری در دسترس‌اند.':s.available===false
    ?'مدل گفتار زنده در دسترس نیست؛ '+(s.failure_reason||'بستهٔ محلی و وابستگی‌ها را بررسی کنید.') :'صوت دریافت‌شده روی همین رایانه نگهداری می‌شود. کامل‌بودن متن پس از پایان و بررسی ذخیره مشخص می‌شود.';
  $('live-backend-state').textContent=!s?.enabled?'سرویس زنده غیرفعال است.':(s.backend||'مدل مشخص نشده')+' · '+({ready:'مدل در پردازشگر بارگذاری شده است.',preparing:'مدل پیکربندی‌شده در دسترس است؛ آماده‌سازی اتصال ممکن است زمان ببرد.',unavailable:'پردازشگر در دسترس نیست.'}[s.backend_state]||(s.available===false?'پردازشگر در دسترس نیست.':'آمادگی پردازشگر هنوز تأیید نشده است.'));
  $('live-limitation').textContent='آزمایشی · گفتار پیوسته بدون مرز امن قابل اتکا نیست. میان جمله‌ها مکث داشته باشید؛ کامل‌شدن متن تضمین نمی‌شود.'+(Number.isFinite(s?.boundary_window_seconds)?' پنجرهٔ فعلی '+s.boundary_window_seconds.toLocaleString('fa-IR')+' ثانیه است.':'');
  if(s?.enabled)$('live-backend-state').textContent+=' · requested '+(s.requested_device||'unknown')+' '+(s.requested_compute_type||'unknown')+(s.execution?' · actual '+s.execution.device+' '+s.execution.precision:'');
  if(s?.deferred_finalization)$('live-limitation').textContent+=' در نبود مرز امن، دریافت صوت با سقف منابع ادامه دارد؛ ادامهٔ متن پس از توقف پردازش می‌شود و بازشناسی هم‌زمان کامل نیست.';
  renderLiveRecovery();
}
function persistLiveRecovery(){try{if(liveRecovery)localStorage.setItem('persianasr:live:recovery',JSON.stringify({job_id:liveRecovery.job_id,code:liveRecovery.code,recoverable:liveRecovery.recoverable,recovery:liveRecovery.recovery}));}catch{}}
function renderLiveRecovery(){
  const r=liveRecovery;if(!r){$('live-recovery').classList.add('hidden');return;}
  $('live-recovery').classList.remove('hidden');
  const facts=r.facts;
  if(facts)$('live-persistence').textContent=(facts.audio_state==='retained'?'وجود فایل صوتی دریافت‌شده روی همین رایانه تأیید شد.':'ذخیرهٔ صوت هنوز تأیید نشده است.')+' '+(facts.transcript_state==='complete'?'نتیجهٔ کامل در سابقه موجود است.':'متن این جلسه کامل نیست؛ متن تأییدشدهٔ محلی را دریافت کنید.');
  $('live-recovery-status').textContent=r.message||(!facts?'ذخیرهٔ صوت هنوز تأیید نشده است؛ وضعیت را بررسی کنید.':
    (facts.audio_state==='retained'?'فایل صوتی دریافت‌شده حفظ شده است.':facts.audio_state==='pending'?'پایان نگهداری صوت هنوز در حال بررسی است.':'وجود و ذخیرهٔ صوت تأیید نشده است.')+' '+
    (facts.transcript_state==='complete'?'نتیجهٔ کامل در سابقه موجود است.':'متن جلسه کامل نیست؛ متن تأییدشدهٔ کادر را جداگانه دریافت کنید.')+' '+(recoveryReasons[facts.retry_blocker]||''));
  $('live-recovery-open').disabled=!canonicalJob(r.job_id);
  $('live-recovery-refresh').disabled=liveRetryBusy;
  $('live-recovery-retry').disabled=liveRetryBusy||!!r.retryJobId||liveClient.state!=='idle'||recorder.state!=='idle'||busy||!!info?.active_job_id||facts?.retry_available!==true;
}
async function refreshLiveRecovery(){
  const target=liveRecovery;if(!target||!canonicalJob(target.job_id))return;
  try{
    const facts=await(await api('/api/jobs/'+target.job_id+'/recovery')).json();
    if(liveRecovery!==target)return;
    target.facts=facts;target.message=null;await refreshInfo();
  }catch{if(liveRecovery===target){target.facts=null;target.message='ارتباط یا وضعیت ذخیره تأیید نشد؛ متن محلی حفظ شده است. دوباره بررسی کنید.';$('live-persistence').textContent='وضعیت فعلی ذخیره تأیید نشد؛ متن تأییدشدهٔ محلی را دریافت کنید.';}}
  if(liveRecovery===target)renderLiveRecovery();
}
const liveClient=new StudioLive({
  state(value){
    globalThis.studioLiveActive=value!=='idle';$('live-state').textContent=liveLabels[value];
    $('live-microphone-state').textContent=value==='requesting'?'اجازهٔ میکروفن هنوز تأیید نشده است.':value==='live'?'میکروفن فعال است؛ دریافت صوت برقرار است.':['connecting','requesting'].includes(value)?'دریافت صوت هنوز شروع نشده است.':'میکروفن خاموش است.';
    if(value==='finishing')$('live-persistence').textContent='دریافت صوت متوقف شده است؛ کامل‌بودن متن و ذخیره هنوز تأیید نهایی نشده‌اند.';
    liveControls();enable();if(value==='idle'&&liveRecovery)refreshLiveRecovery();
  },
  ready(event){
    liveJobId=canonicalJob(event.job_id)?event.job_id:null;liveSimulated=event.simulated===true;
    const execution=event.execution;
    $('live-engine').textContent=liveSimulated?'نمایشی · بدون تشخیص گفتار':(info?.streaming?.backend||'مدل مشخص نشده')+' · '+(execution?.device||'دستگاه تأیید نشده')+' · '+(execution?.precision||'دقت تأیید نشده');
    $('live-execution').textContent=JSON.stringify(execution||{},null,2);
    $('live-output').classList.remove('hidden');
  },
  final(event){const area=$('live-final');area.value+=(area.value&&!/\s$/u.test(area.value)?' ':'')+event.text;$('live-download').disabled=false;liveRescueEdits();},
  partial(text){$('live-partial').textContent=text||'…';},
  deferred(event){$('live-state').textContent='مرز امن پیدا نشد؛ دریافت صوت ادامه دارد و ادامهٔ متن پس از توقف تکمیل می‌شود.';$('live-persistence').textContent='متن تأییدشده حفظ شده است؛ از نمونهٔ '+event.start_sample+' پردازش نهایی به پس از توقف موکول شد.';},
  audio(value){$('live-duration').textContent=value.seconds.toLocaleString('fa-IR',{maximumFractionDigits:1})+' ثانیه';},
  metrics(value){$('live-backlog').textContent='قطعه‌های در انتظار: '+value.queue_depth.toLocaleString('fa-IR');},
  recovery(event){liveComplete=false;liveRecovery={...event};persistLiveRecovery();renderLiveRecovery();refreshLiveRecovery();},
  error(text){
    $('live-state').textContent=text;
    $('live-persistence').textContent='ذخیره و کامل‌بودن متن هنوز تأیید نشده‌اند؛ متن تأییدشدهٔ محلی را دریافت کنید.';
    if(!liveRecovery&&liveJobId){liveRecovery={job_id:liveJobId,code:'connection_unconfirmed'};persistLiveRecovery();refreshLiveRecovery();}
  },
  async complete(event){
    $('live-persistence').textContent='در حال بررسی ذخیرهٔ صوت و متن روی همین رایانه…';
    try{
      if(!event.job_id){$('live-persistence').textContent='جلسه بدون نتیجهٔ کامل پایان یافت؛ متن محلی حفظ شده است.';return;}
      const facts=await(await api('/api/jobs/'+event.job_id+'/recovery')).json();
      if(liveEdited&&facts.status==='done'){
        const saved=await(await api('/api/jobs/'+event.job_id+'/draft')).json();
        await api('/api/jobs/'+event.job_id+'/draft',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:$('live-final').value,revision:saved.revision})});
      }
      liveComplete=facts.transcript_state==='complete'&&facts.audio_state==='retained'&&!event.reason&&!event.cancelled;
      $('live-persistence').textContent=liveComplete?'ذخیرهٔ صوت و نتیجه روی همین رایانه تأیید شد.':'جلسه کامل نیست؛ وضعیت صوت و متن را در سابقه بررسی کنید.';
      if(!liveComplete){liveRecovery={job_id:event.job_id,facts};persistLiveRecovery();renderLiveRecovery();}
      await refreshInfo();watch(event.job_id);
    }catch(error){$('live-persistence').textContent='ذخیرهٔ ویرایش یا نتیجه تأیید نشد؛ متن کادر زنده حفظ شده است. '+error.message;}
  }
});
function liveRescueEdits(){try{localStorage.setItem('persianasr:live:editor',JSON.stringify({session_id:liveClient.sessionId,text:$('live-final').value}));}catch{$('live-state').textContent='بازیابی مرورگر در دسترس نیست؛ متن را دریافت کنید.';}}
globalThis.onStudioInfo=liveControls;globalThis.onStudioBusy=liveControls;
$('live-start').addEventListener('click',()=>{
  if(liveClient.state!=='idle'||liveRetryBusy||!info?.streaming?.enabled||info.streaming.available===false||info.active_job_id)return;
  if($('live-final').value&&!liveComplete&&!window.confirm('شروع جلسهٔ جدید متن کادر زنده را جایگزین می‌کند. ابتدا متن فعلی را دریافت کنید. ادامه می‌دهید؟'))return;
  $('live-final').value='';$('live-partial').textContent='…';liveEdited=false;liveComplete=false;liveSimulated=false;liveRecovery=null;liveJobId=null;
  try{localStorage.removeItem('persianasr:live:recovery');}catch{}
  $('live-persistence').textContent='ذخیرهٔ این جلسه هنوز تأیید نشده است.';
  liveClient.start(info.streaming,token,$('microphone').value);
});
$('live-stop').addEventListener('click',()=>liveClient.stop());
$('live-cancel').addEventListener('click',async()=>{liveClient.cancel();if(liveJobId){try{await api('/api/jobs/'+liveJobId+'/cancel',{method:'POST'});}catch{}}$('live-persistence').textContent='جلسه لغو شد؛ متن تأییدشده حفظ شده است. نگهداری صوت را در سابقه بررسی کنید.';if(liveJobId){liveRecovery={job_id:liveJobId,code:'cancelled'};persistLiveRecovery();refreshLiveRecovery();}});
$('live-final').addEventListener('input',()=>{liveEdited=true;liveRescueEdits();});
$('live-download').addEventListener('click',()=>download((liveSimulated?'[SIMULATED]\n':'')+(liveComplete?'':'[متن تأییدشدهٔ محلی؛ کامل‌بودن جلسه تأیید نشده است]\n')+$('live-final').value+'\n',liveComplete?'live-transcript.txt':'live-confirmed-incomplete.txt','text/plain;charset=utf-8'));
$('live-metrics').addEventListener('click',()=>download(JSON.stringify(liveClient.metrics(),null,2),'live-metrics.json','application/json'));
$('live-recovery-refresh').addEventListener('click',refreshLiveRecovery);
$('live-recovery-open').addEventListener('click',()=>{if(canonicalJob(liveRecovery?.job_id))watch(liveRecovery.job_id);});
$('live-recovery-retry').addEventListener('click',async()=>{
  const target=liveRecovery;if(!target||liveRetryBusy||!canonicalJob(target.job_id)||liveClient.state!=='idle'||busy||info?.active_job_id||recorder.state!=='idle')return;
  liveRetryBusy=true;liveControls();
  try{
    const facts=await(await api('/api/jobs/'+target.job_id+'/recovery')).json();
    if(!facts.retry_available)throw new Error(recoveryReasons[facts.retry_blocker]||'تلاش دوباره در این وضعیت پشتیبانی نمی‌شود.');
    const result=await(await api('/api/jobs/'+target.job_id+'/retry',{method:'POST'})).json();
    if(!canonicalJob(result.id)||result.id===target.job_id)throw new Error('شناسهٔ کار جدید تأیید نشد.');
    target.retryJobId=result.id;target.message='کار جداگانهٔ جدید ساخته شد؛ نتیجهٔ کار قبلی تغییر نمی‌کند.';
    await refreshInfo();watch(result.id);
  }catch(error){target.message='کار جدید شروع نشد. '+error.message;}
  finally{liveRetryBusy=false;liveControls();}
});
try{
  const rescue=JSON.parse(localStorage.getItem('persianasr:live:editor')||'null');
  if(typeof rescue?.text==='string'&&rescue.text){$('live-final').value=rescue.text;$('live-output').classList.remove('hidden');$('live-download').disabled=false;$('live-state').textContent='متن محلی بازیابی شد؛ ذخیره و کامل‌بودن جلسه را در سابقه بررسی کنید.';}
  const recovery=JSON.parse(localStorage.getItem('persianasr:live:recovery')||'null');
  if(canonicalJob(recovery?.job_id)){liveRecovery=recovery;renderLiveRecovery();}
}catch{}
window.addEventListener('pagehide',()=>{liveRescueEdits();liveClient.cancel();});
window.addEventListener('beforeunload',e=>{if(liveClient.state!=='idle'){liveRescueEdits();e.preventDefault();e.returnValue='';}});
