let checkpointPartial=null;
const $=id=>document.getElementById(id),token=document.querySelector('[name=studio-token]').content;
let info=null,current=null,timer=null,busy=false,objectURL=null,source=null,recorded=false,capturedSilence=false,watchSerial=0;
let reviewURL=null,reviewJobId=null,reviewSerial=0,recordingLimitSeconds=null,recordingLimitWarning=false;
let lastSubmittedFile=null;
let sessionNavigation=0;
const jobLabels={uploading:'دریافت صدا',queued:'در صف',running:'در حال پردازش',cancelling:'در انتظار لغو',done:'تکمیل‌شده',failed:'ناموفق',cancelled:'لغوشده',interrupted:'نیمه‌تمام'};
function connection(online){const text=online?'متصل به پردازشگر محلی':'اتصال نیاز به بررسی دارد';if($('connection').textContent!==text)$('connection').textContent=text;$('connection').classList.toggle('connected',online);$('connection').classList.toggle('disconnected',!online);}
function openPage(page, focus=true){
 ++sessionNavigation;
 const workspace=$('workspace');
 workspace.dataset.page=page;
 if(page!=='session'){
  $('result-player').pause();
  globalThis.intelligenceWorkspace?.closeInspector(false);
 }
 if(page!=='input')$('player').pause();
 const nav={home:'home-nav',input:'new-session',session:'session-nav'};
 for(const key of Object.keys(nav)){
  const control=$(nav[key]);
  if(page===key)control.setAttribute('aria-current','page');else control.removeAttribute('aria-current');
 }
 if(focus){workspace.focus({preventScroll:true});window.scrollTo?.({top:0,behavior:'instant'});}
}
function showPane(pane){
 ++sessionNavigation;
 if(pane!=='transcript')$('result-player').pause();
 if(pane!=='report')globalThis.intelligenceWorkspace?.closeInspector(false);
 $('result').dataset.pane=pane;
 $('workspace').dataset.sessionPane=pane;
 for(const tab of ['transcript','report','legacy'])$('open-'+tab).setAttribute('aria-pressed',String(pane===tab));
}
$('brand-home').addEventListener('click',()=>openPage('home'));
$('home-nav').addEventListener('click',()=>openPage('home'));
$('session-nav').addEventListener('click',()=>openPage('session'));
$('open-transcript').addEventListener('click',()=>showPane('transcript'));
$('open-report').addEventListener('click',async()=>{
 if(!current?.result||globalThis.intelligenceWorkspace?.working)return;
 const id=current.id, navigation=++sessionNavigation;
 await drafts.load(id,current.transcript?.raw_text??current.result.display_text);
 if(navigation!==sessionNavigation||current?.id!==id)return;
 showPane('report');
 await globalThis.intelligenceWorkspace?.open(id);
});
$('open-legacy').addEventListener('click',async()=>{
 if(globalThis.intelligenceWorkspace?.working)return;
 showPane('legacy');
 if(!current?.result||globalThis.meetingSummary?.reportDirty)return;
 const id=current.id, navigation=sessionNavigation;
 const saved=await drafts.save(id);
 if(navigation!==sessionNavigation||current?.id!==id)return;
 if(!saved||drafts.entries.get(id)?.dirty){
  showPane('transcript');status('ابتدا ویرایش متن را ذخیره یا تعارض نسخه‌ها را برطرف کنید.',true);return;
 }
 await globalThis.meetingSummary?.load(id,true);
});
function dateLabel(value){const date=new Date(value);return Number.isNaN(date.getTime())?'تاریخ ثبت نشده':date.toLocaleString('fa-IR',{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'});}
function markSelection(){for(const b of $('history').querySelectorAll('button'))b.setAttribute('aria-current',String(b.dataset.jobId===current?.id));}
function modelSummary(){const selected=info?.file_profiles?.find(p=>'profile:'+p.id===$('backend').value);const mock=$('backend').value==='mock';$('model-summary').textContent=mock?'حالت نمایشی · بدون تشخیص گفتار':'تشخیص گفتار فارسی · مدل محلی';if(selected)$('model-summary').textContent=selected.label+(selected.available?'':' · در دسترس نیست: '+selected.reason);$('model-summary').classList.toggle('warning',mock||selected?.available===false);}
function studioMessage(message){
 const messages=new Map([
 ['hybrid_boundary_unresolved','مرز امن گفتار پیدا نشد؛ وضعیت صوت دریافت‌شده را در سابقه بررسی کنید.'],
 ['hybrid_boundary_pending','مرزبندی گفتار تأیید نشد؛ صوت دریافت‌شده را به‌عنوان کار جداگانه پردازش کنید.'],
 ['audio_backpressure','پردازش از دریافت صوت عقب افتاد؛ صوت پذیرفته‌شده و متن تأییدشده را بررسی کنید.'],
 ['Digital silence: no signal in WAV; check microphone input and record again','فایل فقط سکوت دیجیتال دارد؛ ورودی و بی‌صدا بودن میکروفن را بررسی کنید و دوباره ضبط کنید.'],
 ['Upload is empty or exceeds configured byte limit','فایل خالی یا بیش از سقف حجم مجاز است.'],
 ['Upload a raw PCM WAV file','فقط WAV با قالب PCM پشتیبانی می‌شود؛ فایل فشرده را ابتدا آماده کنید.'],
 ['Unable to accept WAV upload','ارسال کامل نشد؛ اتصال و فضای دیسک را بررسی کنید. فایل انتخاب‌شده حفظ شده است.'],
 ['Another job is active; wait for it to finish','پردازش دیگری فعال است؛ تا پایان یا لغو آن منتظر بمانید.'],
 ['History limit reached; delete old terminal jobs','سقف سابقه پر شده است؛ کارهای پایان‌یافتهٔ قدیمی را در صورت نیاز حذف کنید.'],
 ['Studio storage limit reached; delete old completed jobs','فضای مجاز برنامه پر شده است؛ کارهای پایان‌یافتهٔ قدیمی را در صورت نیاز حذف کنید.'],
 ['Invalid session token; reload Studio','برنامه دوباره راه‌اندازی شده است؛ صفحه را تازه کنید.'],
 ['Local processing failed; check model availability and configured limits','پردازش انجام نشد؛ در دسترس بودن مدل و محدودیت‌های فایل را بررسی کنید.'],
 ['Audio validation failed: check WAV format, duration and size','فایل صوتی معتبر نیست؛ قالب WAV، مدت و اندازهٔ فایل را بررسی کنید.'],
 ['Model cleanup failed; restart Studio','آزادسازی مدل کامل نشد؛ برنامه را دوباره راه‌اندازی کنید.'],
 ['Report or source changed; reload before review','نسخهٔ گزارش یا منبع تغییر کرده است؛ ویرایش خود را نگه دارید و نسخهٔ ذخیره‌شده را بررسی کنید.'],
 ['Whole-text edits lack region evidence; save region edits first','ویرایش یکپارچه به بخش‌های منبع متصل نیست. برای تحلیل، ابتدا متن بخش‌ها را بازبینی و ذخیره کنید.'],
 ['Owner/date must be explicit in quoted evidence','نام مسئول یا موعد باید در شاهد همان کار آمده باشد.'],
 ['Evidence does not match source region','نقل‌قول با بخش ارجاع‌شده هم‌خوان نیست.'],
 ['A replacement must change finding content','برای ثبت اصلاح، متن، مشخصات یا شواهد گزاره را تغییر دهید.'],
 ['No validated local Persian meeting-analysis provider configured','تولید گزارش در این راه‌اندازی غیرفعال است.'],
 ['Original audio is unavailable','فایل صوتی اصلی در دسترس نیست؛ دوباره فایل را بارگذاری کنید.'],
 ['An unreadable history record was preserved and not loaded','بخشی از سابقه قابل بازیابی نبود؛ فایل‌های قبلی حذف نشده‌اند.'],
 ['History limit reached; older files remain on disk','سقف نمایش سابقه پر شده است؛ فایل‌های قدیمی‌تر روی دیسک باقی مانده‌اند.'],
 ['Job state could not be persisted; check available disk space','ذخیرهٔ وضعیت انجام نشد؛ فضای آزاد و دسترسی پوشه را بررسی کنید.'],
 ['Recovered state is not durable; check disk space','وضعیت بازیابی‌شده هنوز روی دیسک ذخیره نشده است؛ فضای آزاد را بررسی کنید.']
 ]);return messages.get(message)||message;
}
function diagnostic(data){if($('capture-debug').checked)$('capture-diagnostics').textContent=JSON.stringify(data,null,2);}
async function api(path,options={}){let r;try{r=await fetch(path,{...options,headers:{'X-PersianASR-Token':token,...options.headers}});}catch{connection(false);throw Object.assign(new Error('ارتباط برقرار نشد؛ باز بودن سرویس و نشانی محلی را بررسی کنید.'),{network:true});}connection(r.status!==403);if(options.method==='POST'&&path.startsWith('/api/jobs?'))diagnostic({upload:'response',status:r.status});if(!r.ok){let e;try{e=await r.json()}catch{e={error:'خطا در ارتباط با برنامه'}}const error=new Error(studioMessage(e.error));error.status=r.status;throw error}return r}
function status(text,error=false){$('input-status').textContent=error?text:'';if($('status').textContent!==text)$('status').textContent=text;$('status').classList.toggle('error',error)}
function emptyState(stage){
 const working=['uploading','queued','running','cancelling'].includes(stage);
 $('empty-title').textContent=working?'متن شما در حال آماده‌شدن است.':stage==='failed'?'این صدا تبدیل نشد.':stage==='cancelled'?'پردازش لغو شد.':stage==='interrupted'?'پردازش نیمه‌تمام مانده است.':'کلمه‌های شما، اینجا.';
 $('empty-description').textContent=working?'پردازش روی همین رایانه ادامه دارد. متن پس از پایان کار در این بخش نمایش داده می‌شود.':stage?'برای پردازش دوباره از «تلاش دوباره» استفاده کنید یا صدای تازه‌ای وارد کنید.':'یک فایل صوتی یا ضبط تازه وارد کنید و «تبدیل صدا به متن» را بزنید.';
 $('empty-note').textContent=working?'مدت پردازش به طول صدا و توان رایانه بستگی دارد.':'متن‌های قبلی از بخش سابقه در دسترس‌اند.';
}
function updateJourney(){
 const processing=busy||!!info?.active_job_id;
 const reviewing=current?.result && $('workspace').dataset.page!=='input';
 const step=processing?1:reviewing?2:source?1:0;
 ['journey-input','journey-process','journey-review'].forEach((id,index)=>{
  const item=$(id);item.classList.toggle('active',index===step);item.classList.toggle('complete',index<step);
  if(index===step)item.setAttribute('aria-current','step');else item.removeAttribute('aria-current');
 });
}
function resetProcessingRoute(){$('processing-route').textContent='پردازش خودکار · مسیر کوتاه یا بلند پس از اعتبارسنجی صدا انتخاب می‌شود.';}
function updateRecordingLimit(){
 const seconds=recordingLimitSeconds??info?.recording?.max_seconds??info?.max_seconds??null;
 const bytes=info?.recording?.max_bytes??info?.max_bytes??0;
 $('record-limit').textContent=seconds===null?'در حال دریافت محدودیت ضبط…':
  'پردازش خودکار · حداکثر این ضبط: '+seconds.toLocaleString('fa-IR',{maximumFractionDigits:1})+' ثانیه · سقف حجم قابل ارسال: '+(bytes/1048576).toLocaleString('fa-IR',{maximumFractionDigits:1})+' مگابایت؛ '+(recordingLimitSeconds===null?'پس از آماده‌شدن میکروفن سقف دقیق بر اساس نرخ صدا مشخص می‌شود.':'با رسیدن به هر سقف، ضبط متوقف و صوت دریافت‌شده حفظ می‌شود.')+(recordingLimitWarning?' نزدیک سقف ضبط هستید؛ برای پایان، توقف را بزنید.':'');
 $('record-limit').classList.toggle('warning',recordingLimitWarning||bytes<=44);
}
function enable(){
 updateRecordingLimit();
 const capturing=recorder.state!=='idle'||!!globalThis.studioLiveActive,processing=busy||!!info?.active_job_id;
 $('start').disabled=processing||capturing||!info||!source||capturedSilence||!$('backend').value||!!info?.file_profiles?.some(p=>'profile:'+p.id===$('backend').value&&!p.available);
 for(const id of ['microphone','refresh-microphones','audio-file','backend','record-start'])$(id).disabled=processing||capturing||!info;
 for(const id of ['tab-record','tab-upload'])$(id).disabled=processing||capturing;
 if(info?.recording?.available===false)$('record-start').disabled=true;
 for(const b of $('history').querySelectorAll('button'))b.disabled=capturing;
 const active=info?.jobs?.find(j=>j.id===info.active_job_id);
 $('cancel-job').classList.toggle('hidden',!info?.active_job_id);
 $('cancel-job').disabled=!info?.active_job_id||active?.status==='cancelling';
 $('cancel-job').textContent=active?.status==='cancelling'?'در انتظار پایان بخش جاری…':'درخواست لغو پردازش';
 const terminal=current&&['done','failed','cancelled','interrupted'].includes(current.status);
 $('retry-job').classList.toggle('hidden',!terminal||current.status==='done');$('retry-job').disabled=processing||capturing||!!(current?.checkpoints&&current.recoveryFacts?.retry_available!==true);
 $('delete-job').classList.toggle('hidden',!terminal);$('delete-job').disabled=capturing||current?.id===info?.active_job_id;
 for(const id of ['save-draft','restore-draft','edited-txt','edited-json','copy-text'])$(id).disabled=!current?.result;
 $('start-help').textContent=capturing?'ضبط را متوقف کنید، سپس صدا را بررسی کنید.':processing?'پس از پایان پردازش می‌توانید صدای تازه‌ای وارد کنید.':capturedSilence?'ضبط فقط سکوت دارد؛ ورودی میکروفن را بررسی کنید.':source?'صدا آماده است؛ پیش از تبدیل می‌توانید آن را بشنوید.':'برای شروع، یک فایل انتخاب کنید یا صدا ضبط کنید.';
 markSelection();updateJourney();globalThis.onStudioBusy?.();
}
function countWords(){$('word-count').textContent=$('editor').value.trim().split(/\s+/u).filter(Boolean).length.toLocaleString('fa-IR')+' کلمه';}
function download(data,name,type){const url=URL.createObjectURL(new Blob([data],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
async function refreshInfo(){
 const selected=$('backend').value;
 try {info=await(await api('/api/info')).json();}
 catch(error){
  if(!info)$('history').replaceChildren();
  $('history-warning').textContent=error.status===403?'اتصال این صفحه منقضی شده است. صفحه را در مرورگر دوباره بارگذاری کنید.':'دریافت فهرست جلسه‌ها ممکن نشد. اتصال به استودیو را بررسی کنید و «تازه‌سازی» را بزنید.';
  $('history-warning').classList.remove('hidden');
  throw error;
 }
 globalThis.onStudioInfo?.(info);
 $('backend').replaceChildren();
 for(const p of info.file_profiles||[]){const o=document.createElement('option');o.value='profile:'+p.id;o.textContent=p.label+(p.available?'':' — در دسترس نیست');o.disabled=!p.available;$('backend').append(o)}
 for(const m of info.file_profiles?.length?info.models.filter(m=>m.id==='mock'):info.models){const o=document.createElement('option');o.value=m.id;o.textContent=m.id==='mock'?'نمایشی — بدون تشخیص گفتار':m.id+(m.installed?'':' — نصب نشده');o.disabled=!m.installed;$('backend').append(o)}
 if(info.file_profiles?.length){
  $('backend').value=info.file_profiles.some(p=>'profile:'+p.id===selected)||selected==='mock'?selected:'profile:'+info.default_file_profile;
 }else{
  $('backend').value=info.models.some(m=>m.installed&&m.id===selected)?selected:(info.models.some(m=>m.id===(info.default_backend||'openai/whisper-large-v3')&&m.installed)?(info.default_backend||'openai/whisper-large-v3'):'mock');
 }
 modelSummary();
 $('limits').textContent=`حد فایل: ${Math.floor(info.max_bytes/1048576)} مگابایت؛ سقف حالت بلند: ${info.max_seconds} ثانیه؛ قطعه‌ها: ${info.chunk_seconds} ثانیه.`;
 $('upload-limit').textContent=`حداکثر ${Math.floor(info.max_bytes/1048576).toLocaleString('fa-IR')} مگابایت · پردازش کوتاه/بلند خودکار`;
 renderHistory();
 if(info.storage){$('storage-info').textContent=`فضای مصرف‌شده: ${(info.storage.used_bytes/1048576).toFixed(1)} از ${Math.floor(info.storage.max_storage_bytes/1048576)} مگابایت · سقف سابقه: ${info.storage.max_jobs} کار`;$('editor').maxLength=info.storage.max_draft_characters;drafts.maxCharacters=info.storage.max_draft_characters;}
 $('history-warning').textContent=(info.warnings||[]).map(studioMessage).join(' · ');$('history-warning').classList.toggle('hidden',!info.warnings?.length);
 enable();
}
function searchKey(text){
 return text.normalize('NFKC').toLowerCase().replace(/[يى]/g,'ی').replace(/ك/g,'ک').replace(/[\u064B-\u065F\u0670]/g,'').replace(/[\s\u200C]+/g,' ').trim();
}
function meetingTitle(job){return job.title||('گفتار · '+dateLabel(job.created_at));}
function renderHistory(){
 if(!info)return;
 $('session-count').textContent=(info?.jobs?.length||0).toLocaleString('fa-IR');
 $('history').replaceChildren();
 const query=searchKey($('history-search').value),sort=$('history-sort').value;
 const jobs=info.jobs.filter(j=>searchKey([meetingTitle(j),j.backend,jobLabels[j.status],j.id].join(' ')).includes(query));
 jobs.sort((a,b)=>sort==='title'?meetingTitle(a).localeCompare(meetingTitle(b),'fa'):sort==='duration'?(b.duration_seconds||0)-(a.duration_seconds||0):String(b[sort==='created'?'created_at':'updated_at']||b.created_at).localeCompare(String(a[sort==='created'?'created_at':'updated_at']||a.created_at)));
 for(const j of jobs){
  const b=document.createElement('button');b.className='secondary';b.dataset.jobId=j.id;
  b.dataset.state=j.status;
  const title=document.createElement('span');title.className='history-title';title.textContent=meetingTitle(j);title.dir='auto';
  const meta=document.createElement('span');meta.className='history-meta';
  const label=document.createElement('span');label.textContent=jobLabels[j.status]||j.status;
  const detail=document.createElement('span');detail.textContent=[Number.isFinite(j.duration_seconds)?j.duration_seconds.toLocaleString('fa-IR',{maximumFractionDigits:1})+' ثانیه':'', 'آخرین تغییر '+dateLabel(j.updated_at||j.created_at)].filter(Boolean).join(' · ');
  meta.append(label,detail);b.append(title,meta);b.addEventListener('click',()=>{
   if(globalThis.intelligenceWorkspace?.working)return;
   if(j.id!==current?.id && globalThis.meetingSummary && !globalThis.meetingSummary.mayDiscard())return;
   showPane('transcript');openPage('session');watch(j.id);$('workspace').classList.remove('show-input');$('review').focus({preventScroll:true});$('review').scrollIntoView({block:'start'});});$('history').append(b);
 }
 if(!jobs.length){const p=document.createElement('p');p.className='history-empty';p.textContent=query?'گفتاری با این عنوان یا مدل پیدا نشد.':'هنوز گفتاری ندارید. با یک فایل یا ضبط کوتاه شروع کنید.';$('history').append(p);}
 markSelection();
}
function clearReviewAudio(){
 ++reviewSerial;reviewJobId=null;$('result-player').pause();$('result-player').removeAttribute('src');$('result-player').classList.add('hidden');
 if(reviewURL)URL.revokeObjectURL(reviewURL);reviewURL=null;
}
async function loadReviewAudio(job){
 if(reviewJobId===job.id)return;
 clearReviewAudio();reviewJobId=job.id;const serial=reviewSerial;
 $('review-audio-status').textContent='در حال دریافت صدای این گفتار…';$('reload-audio').classList.add('hidden');
 try{
  const data=await(await api('/api/jobs/'+job.id+'/audio')).blob();
  if(serial!==reviewSerial||current?.id!==job.id)return;
  reviewURL=URL.createObjectURL(data);$('result-player').src=reviewURL;$('result-player').classList.remove('hidden');
  $('review-audio-status').textContent='برای مرور متن، صدا را پخش کنید.';
 }catch(e){if(serial!==reviewSerial)return;reviewJobId=null;$('review-audio-status').textContent='صدا بارگیری نشد؛ متن و پیش‌نویس در دسترس‌اند. '+e.message;$('reload-audio').classList.remove('hidden');}
}
function show(job){
 $('copy-status').textContent='';
 pendingDraftReplacement=null;$('draft-replace-confirm').classList.add('hidden');current=job;$('empty').classList.add('hidden');const r=job.result;$('result').classList.remove('hidden');$('simulation').classList.toggle('hidden',!r.model.simulated);
 if(job.routing?.resolved_mode)$('job-meta').dataset.route=job.routing.resolved_mode;
 const entry=drafts.entries.get(job.id);const initial=entry?.text??r.edited_text??job.transcript?.raw_text??r.display_text;
 if($('editor').value!==initial)$('editor').value=initial;countWords();$('raw').textContent=r.raw_text;$('warnings').textContent=r.warnings.join('\n');$('warning-box').classList.toggle('hidden',!r.warnings.length);
 $('workspace').classList.add('has-transcript');
 globalThis.meetingSummary?.load(job.id);
 if(transcriptWorkspace?.job?.id!==job.id)transcriptWorkspace?.load(job);
 $('job-meta').textContent='ثبت '+dateLabel(job.created_at)+' · '+(jobLabels[job.status]||job.status)+' · مدت صدا '+r.audio.duration_seconds.toLocaleString('fa-IR',{maximumFractionDigits:2})+' ثانیه · '+(r.model.id||job.backend||'')+' · '+(r.processing.device||'')+' '+(r.processing.precision||'');
 if(job.routing?.resolved_mode)$('job-meta').textContent+=' · مسیر '+(job.routing.resolved_mode==='long'?'بلند':'کوتاه')+' · '+job.routing.total_chunks+' قطعه';
 if(job.execution)$('job-meta').textContent+=' · '+(job.execution.requested?.id||'legacy API')+' · '+(job.execution.actual_backend||'')+' · fallback: '+job.execution.fallback_occurred;
 $('segments').replaceChildren();
 for(const s of r.segments){const p=document.createElement('p');const time=document.createElement('bdi');time.dir='ltr';time.textContent=`${s.start.toFixed(2)} → ${s.end.toFixed(2)}`;const text=document.createElement('span');text.textContent=' ثانیه: '+s.display_text;p.append(time,text);$('segments').append(p);}
 if(!r.segments.length){const p=document.createElement('p');p.textContent='زمان‌بندی معتبر برای این گفتار موجود نیست.';$('segments').append(p);}
 $('downloads').replaceChildren();
 if(job.transcript){const b=document.createElement('button');b.className='secondary';b.textContent='متن ساختاریافته JSON';b.addEventListener('click',async()=>{try{const data=await(await api('/api/jobs/'+job.id+'/transcript')).arrayBuffer();download(data,job.id+'-transcript.json','application/json');}catch(e){status(e.message,true);}});$('downloads').append(b);}
 for(const key of Object.keys(job.files)){const b=document.createElement('button');b.className='secondary';b.textContent=key==='srt'?'زیرنویس اولیه SRT':key==='chunks'?'جزئیات قطعه‌ها JSON':key.toUpperCase()+' اولیه';b.addEventListener('click',async()=>{try{const data=await(await api(`/api/jobs/${job.id}/files/${key}`)).arrayBuffer();download(data,job.files[key],'application/octet-stream')}catch(e){status(e.message,true)}});$('downloads').append(b);}
 $('srt-help').textContent=job.files.srt?'زیرنویس SRT بر اساس زمان‌بندی اولیهٔ پردازش در دسترس است.':'زیرنویس SRT در دسترس نیست؛ زمان‌بندی معتبر برای خروجی زیرنویس موجود نیست.';
 $('job-state').textContent=jobLabels.done;$('status').classList.remove('working');status(`پردازش تمام شد · مدت صوت ${r.audio.duration_seconds.toFixed(2)} ثانیه · زمان پردازش ${r.processing.duration_seconds.toFixed(1)} ثانیه`);
 if(job.transcript)drafts.regionJobs.add(job.id);
 drafts.load(job.id,r.edited_text??job.transcript?.raw_text??r.display_text);loadReviewAudio(job);
}
function checkpointView(job){
 const c=job.checkpoints;
 $('checkpoint-panel').classList.toggle('hidden',!c);
 if(!c)return;
 const a=c.activity,number=(c.durable_chunks??0).toLocaleString('fa-IR');
 $('checkpoint-status').textContent='ذخیرهٔ پایدار: '+number+' از '+(c.total_chunks??job.total_chunks??0).toLocaleString('fa-IR')+' قطعه'+(a?' · قطعهٔ کنونی '+(a.index+1).toLocaleString('fa-IR')+' · '+(a.phase==='committing'?'تشخیص انجام شد؛ در انتظار تأیید ذخیره':a.phase==='reusing'?'استفاده از قطعهٔ تأییدشده':a.phase==='committed'?'ذخیرهٔ قطعه تأیید شد':'در حال تشخیص گفتار'):'')+(c.reused_chunks?' · استفادهٔ مجدد: '+c.reused_chunks.toLocaleString('fa-IR'):'');
 const facts=job.recoveryFacts;
 $('checkpoint-recovery').textContent=facts?.retry_available?'تلاش دوباره، کار جداگانه می‌سازد و تنها قطعه‌های سازگار و تأییدشده را استفاده می‌کند.':facts?.checkpoint_detail||c.blocker||(job.status==='done'?'همهٔ قطعه‌ها ذخیره و نتیجهٔ کامل ساخته شده است.':facts?.retry_blocker?'بازیابی در دسترس نیست: '+facts.retry_blocker:'تکمیل تشخیص با ذخیرهٔ موفق یکسان نیست؛ شمارش بالا فقط ذخیرهٔ تأییدشده است.');
 $('show-partial').classList.toggle('hidden',job.status==='done'||!c.durable_chunks);
 if(checkpointPartial?.job_id!==job.id){checkpointPartial=null;$('partial-result').classList.add('hidden');}
}
$('show-partial').addEventListener('click',async()=>{const id=current?.id;if(!id)return;try{const p=await(await api('/api/jobs/'+id+'/partial')).json();if(current?.id!==id)return;checkpointPartial=p;$('partial-text').value=p.chunks.map(c=>c.transcript.raw_text).join('\n');const intervals=list=>list.map(r=>(r.start_frame/p.audio.sample_rate).toFixed(2)+'–'+(r.end_frame/p.audio.sample_rate).toFixed(2)+' ثانیه').join('، ');$('partial-coverage').textContent='ذخیره‌شده: '+intervals(p.completed)+' · باقی‌مانده: '+intervals(p.missing)+(p.source_verified?'':' · تطابق صدای فعلی تأیید نشده است');$('partial-result').classList.remove('hidden');}catch(e){status(e.message,true);}});
$('partial-json').addEventListener('click',()=>{if(checkpointPartial)download(JSON.stringify(checkpointPartial,null,2),checkpointPartial.job_id+'-partial.json','application/json');});
async function watch(id,epoch=++watchSerial){
 clearTimeout(timer);if(epoch!==watchSerial)return;
 if(current&&current.id!==id){checkpointPartial=null;$('checkpoint-panel').classList.add('hidden');$('partial-text').value='';clearReviewAudio();current=null;$('result').classList.add('hidden');$('empty').classList.remove('hidden');$('simulation').classList.add('hidden')}
 busy=true;enable();
 try{
  const j=await(await api('/api/jobs/'+id)).json();if(epoch!==watchSerial)return;
  current=j;$('session-nav').disabled=false;
  if(j.checkpoints&&['failed','cancelled','interrupted'].includes(j.status)){
   try{j.recoveryFacts=await(await api('/api/jobs/'+id+'/recovery')).json();}catch(e){j.recoveryFacts={retry_available:false,checkpoint_detail:e.message};}
   if(epoch!==watchSerial)return;
  }
  checkpointView(j);
  const route=j.routing;
  $('processing-route').textContent=route?.resolved_mode
    ?'مسیر انتخاب‌شدهٔ سرور: '+(route.resolved_mode==='long'?'بلند':'کوتاه')+' · مدت '+route.duration_seconds.toLocaleString('fa-IR',{maximumFractionDigits:2})+' ثانیه · '+route.total_chunks+' قطعه'
    :route?'در حال اعتبارسنجی مدت صدا و انتخاب مسیر خودکار…':'پردازش '+(j.mode==='long'?'بلند':j.mode==='short'?'کوتاه':'خودکار');
  if(j.status!=='done')emptyState(j.status);
  $('job-state').textContent=jobLabels[j.status]||j.status;markSelection();
  if(['done','failed','cancelled','interrupted'].includes(j.status)){
   busy=false;$('progress').classList.add('hidden');$('status').classList.remove('working');
   if(j.status==='done')show(j);
   else{$('result').classList.add('hidden');$('empty').classList.remove('hidden');status(j.status==='cancelled'?'پردازش لغو شد؛ نتیجهٔ کامل تولید نشد.':j.status==='interrupted'?'این کار هنگام توقف سرور نیمه‌تمام مانده است؛ می‌توانید دوباره تلاش کنید.':'پردازش ناموفق بود: '+studioMessage(j.error),j.status==='failed');}
   await refreshInfo();
   // Terminal metadata can precede backend cleanup and release of the active slot.
   if(epoch===watchSerial&&info.active_job_id)timer=setTimeout(()=>watch(id,epoch),1500);
  }else{
   if(info){info.active_job_id=id;const item=info.jobs.find(x=>x.id===id);if(item)item.status=j.status;}
   $('progress').classList.remove('hidden');
   $('status').classList.add('working');
   if(j.status==='cancelling'){$('progress').removeAttribute('value');status('درخواست لغو ثبت شد؛ پس از پایان بخش در حال اجرا متوقف می‌شود. تا آن زمان کار تازه‌ای شروع نمی‌شود.');}
   else if(j.status==='queued'||j.status==='uploading'){$('progress').removeAttribute('value');status(j.status==='queued'?'صدا دریافت شد و در صف پردازش است.':'در حال دریافت فایل صوتی…');}
   else if(j.total_chunks){$('progress').max=j.total_chunks;$('progress').value=j.completed_chunks;status(j.checkpoints?`ذخیرهٔ تأییدشده: ${j.checkpoints.durable_chunks??0} از ${j.total_chunks} قطعه`:`پردازش: ${j.completed_chunks} از ${j.total_chunks} قطعه تمام شده است`)}
   else{$('progress').removeAttribute('value');status('در حال آماده‌سازی و اجرای مدل محلی…')}
   enable();timer=setTimeout(()=>watch(id,epoch),1500);
  }
 }catch(e){if(epoch!==watchSerial)return;busy=false;$('progress').classList.add('hidden');$('status').classList.remove('working');status('ارتباط با برنامه قطع شد؛ برای بازیابی وضعیت، سابقه را تازه‌سازی کنید. '+e.message,true);enable()}
}
function setSource(file,isRecording=false,silent=false){resetProcessingRoute();source=file;recorded=isRecording;capturedSilence=silent;$('player').pause();if(objectURL)URL.revokeObjectURL(objectURL);objectURL=URL.createObjectURL(file);$('file-info').textContent=file.name+' · '+(file.size/1048576).toLocaleString('fa-IR',{maximumFractionDigits:2})+' مگابایت';$('source-duration').textContent='';$('player').src=objectURL;$('player').classList.remove('hidden');$('source-preview').classList.remove('hidden');$('save-recording').classList.toggle('hidden',!isRecording);enable();}
function chooseFile(file){
 if(!file)return;
 if(busy||info?.active_job_id||recorder.state!=='idle'){status('تا پایان ضبط یا پردازش، صدای ورودی قابل تغییر نیست.',true);return;}
 if(!info||!file.size||file.size>info.max_bytes||!file.name.toLowerCase().endsWith('.wav')){status('یک فایل WAV غیرخالی و در محدودهٔ حجم انتخاب کنید.'+(source?' فایل قبلی حفظ شد.':''),true);return;}
 setSource(file);status('صدا انتخاب شد؛ آن را بشنوید و «تبدیل به متن» را بزن.');
}
$('audio-file').addEventListener('change',()=>chooseFile($('audio-file').files[0]));
for(const name of ['dragenter','dragover'])$('drop-zone').addEventListener(name,e=>{e.preventDefault();if(!busy&&!info?.active_job_id&&recorder.state==='idle')$('drop-zone').classList.add('dragover');});
for(const name of ['dragleave','drop'])$('drop-zone').addEventListener(name,e=>{e.preventDefault();$('drop-zone').classList.remove('dragover');if(name==='drop'){if(e.dataTransfer.files.length!==1){status('هر بار فقط یک فایل صوتی وارد کنید؛ فایل قبلی حفظ شد.',true);return;}chooseFile(e.dataTransfer.files[0]);}});
$('player').addEventListener('loadedmetadata',()=>{const seconds=$('player').duration;if(Number.isFinite(seconds))$('source-duration').textContent='مدت صدا: '+seconds.toLocaleString('fa-IR',{maximumFractionDigits:1})+' ثانیه'+' · پردازش خودکار؛ مسیر نهایی پس از اعتبارسنجی سرور مشخص می‌شود.';});
$('player').addEventListener('error',()=>{$('source-duration').textContent='مرورگر نتوانست پیش‌نمایش صدا را پخش کند. قالب PCM WAV را بررسی کنید؛ اعتبارسنجی نهایی هنگام ارسال انجام می‌شود.';});
for(const [player,other] of [['player','result-player'],['result-player','player']])$(player).addEventListener('play',()=>$(other).pause());
async function submitAudio(){
 const f=source;if(!f||busy||info?.active_job_id||recorder.state!=='idle')return;
 if(capturedSilence){status('فایل ضبط‌شده کاملاً ساکت است؛ میکروفن ورودی یا حالت بی‌صدا را بررسی کنید و دوباره ضبط کنید.',true);return;}
 if(f.size>info.max_bytes||!f.size){status('اندازهٔ فایل خارج از محدوده است.',true);return;}
 if(globalThis.intelligenceWorkspace?.working || (globalThis.meetingSummary && !globalThis.meetingSummary.mayDiscard()))return;
 busy=true;enable();$('job-state').textContent='در حال ارسال';$('status').classList.add('working');$('progress').removeAttribute('value');$('progress').classList.remove('hidden');status('در حال ارسال صدا به پردازشگر همین رایانه…');diagnostic({upload:'started',bytes:f.size});
 try{
  const choice=$('backend').value,q=new URLSearchParams({mode:'auto'});
 q.set(choice.startsWith('profile:')?'profile':'backend',choice.startsWith('profile:')?choice.slice(8):choice);
  const j=await(await api('/api/jobs?'+q,{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:f})).json();
  // Only move away from the current editor after the server accepted the upload.
  ++watchSerial;clearTimeout(timer);clearReviewAudio();current=null;$('result').classList.add('hidden');$('empty').classList.remove('hidden');$('simulation').classList.add('hidden');
  lastSubmittedFile=f;openPage('session');showPane('transcript');watch(j.id);refreshInfo().catch(()=>{});
 }catch(e){busy=false;$('progress').classList.add('hidden');$('status').classList.remove('working');$('job-state').textContent='ارسال ناموفق';status('ارسال صدا انجام نشد؛ صدا و ویرایش قبلی حفظ شد. '+e.message,true);enable();}
}
$('start').addEventListener('click',submitAudio);
const silenceMessage='از میکروفن صدایی دریافت نمی‌شود؛ ورودی دیگری انتخاب کن و بی‌صدا بودن میکروفن و تنظیمات ورودی صدای ویندوز را بررسی کنید.';
async function refreshMicrophones(){
 const media=globalThis.navigator?.mediaDevices;
 if(!media?.enumerateDevices)return;
 const selected=$('microphone').value;
 const devices=await media.enumerateDevices();
 $('microphone').replaceChildren();
 const fallback=document.createElement('option');fallback.value='';fallback.textContent='ورودی پیش‌فرض مرورگر';$('microphone').append(fallback);
 let number=0;
 for(const d of devices){if(d.kind!=='audioinput'||!d.deviceId)continue;const o=document.createElement('option');o.value=d.deviceId;o.textContent=d.label||('میکروفن '+(++number));$('microphone').append(o);}
 $('microphone').value=devices.some(d=>d.kind==='audioinput'&&d.deviceId===selected)?selected:'';
}
$('refresh-microphones').addEventListener('click',()=>refreshMicrophones().catch(()=>status('فهرست میکروفن‌ها در دسترس نیست؛ اجازهٔ مرورگر را بررسی کنید.',true)));
const recorder=new StudioRecorder({
 diagnostics: diagnostic,
 device(label){$('input-device').textContent='ورودی فعال: '+label;refreshMicrophones().catch(()=>{});},
 silence(silent){status(silent?silenceMessage:'سیگنال صوتی دریافت شد؛ ضبط ادامه دارد.',silent);},
 limit(value){recordingLimitSeconds=value.seconds;updateRecordingLimit();},
 limitWarning(){recordingLimitWarning=true;updateRecordingLimit();},
 state(state){if(state==='idle'){recordingLimitSeconds=null;recordingLimitWarning=false;}const active=state!=='idle';$('record-start').classList.toggle('hidden',active);$('record-stop').classList.toggle('hidden',!active);$('record-stop').disabled=state==='stopping';$('record-stop').textContent=state==='requesting'?'انصراف':state==='stopping'?'پایان ضبط…':'توقف ضبط';$('capture').classList.toggle('recording',state==='recording');$('record-hint').textContent=({idle:'آمادهٔ ضبط تازه',requesting:'در انتظار اجازهٔ میکروفن…',recording:'در حال ضبط · با صدای معمولی صحبت کنید',stopping:'در حال آماده‌سازی صدا…'})[state];enable();},
 level(value){const percent=Math.min(100,Math.round(value*350));$('level').style.width=percent+'%';$('level-meter').setAttribute('aria-valuenow',percent);},
 time(seconds){const n=Math.floor(seconds);$('record-time').textContent=String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');},
 error(message){status(message,true);},
 complete(wav,seconds,limited,interrupted,diagnostics={}){const silent=diagnostics.digitalSilence===true;setSource(new File([wav],'recording-'+Date.now()+'.wav',{type:'audio/wav'}),true,silent);if(silent){$('record-hint').textContent='فایل ضبط‌شده فقط سکوت دارد';status(silenceMessage,true);return;}$('record-hint').textContent='ضبط آماده است · '+seconds.toFixed(1)+' ثانیه';status(interrupted?'میکروفن قطع شد؛ پیش از تبدیل، ضبط را بشنوید.':limited?'ضبط با رسیدن به سقف مجاز متوقف شد.':'ضبط تمام شد؛ می‌توانی صدا را بشنوی یا تبدیل کنی.');if($('auto-transcribe').checked&&!interrupted)submitAudio();}
});
$('record-start').addEventListener('click',()=>{if(!info||busy||info.active_job_id)return;if(info.recording?.available===false){status('بودجهٔ ضبط در دسترس نیست؛ ظرفیت ذخیره و سابقه را بررسی کنید.',true);return;}resetProcessingRoute();$('player').pause();$('result-player').pause();$('record-time').textContent='00:00';const budget=info.recording||{max_seconds:info.max_seconds,max_bytes:info.max_bytes};recorder.start(budget.max_seconds,budget.max_bytes,$('microphone').value,budget.max_chunks?{chunkSeconds:budget.chunk_seconds,maxChunks:budget.max_chunks}:null);});
$('record-stop').addEventListener('click',()=>recorder.stop());
$('save-recording').addEventListener('click',async()=>{if(source&&recorded)download(await source.arrayBuffer(),source.name,'audio/wav');});
function selectTab(name){for(const tab of ['record','upload']){const selected=tab===name;$('tab-'+tab).setAttribute('aria-selected',selected);$('tab-'+tab).tabIndex=selected?0:-1;$(tab+'-pane').classList.toggle('hidden',!selected);}}
for(const tab of ['record','upload']){$('tab-'+tab).addEventListener('click',()=>selectTab(tab));$('tab-'+tab).addEventListener('keydown',e=>{if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){e.preventDefault();const other=e.key==='Home'?'upload':e.key==='End'?'record':tab==='record'?'upload':'record';selectTab(other);$('tab-'+other).focus();}});}
$('backend').addEventListener('change',modelSummary);

$('reload-audio').addEventListener('click',()=>{if(current?.result){reviewJobId=null;loadReviewAudio(current);}});
$('result-player').addEventListener('error',()=>{$('review-audio-status').textContent='پخش صدا ممکن نشد؛ بارگیری دوباره را امتحان کنید. متن شما حفظ شده است.';$('reload-audio').classList.remove('hidden');});
const drafts=new StudioDrafts({api,
 changed(id,entry,apply){if(current?.id===id){if(apply){if($('editor').value!==entry.text)$('editor').value=entry.text;countWords();$('session-title').value=entry.title??'';transcriptWorkspace?.apply(entry);$('draft-status').textContent=entry.dirty?'ویرایش ذخیره‌نشده در این گفتار دارید.':entry.ready?'نسخهٔ ذخیره‌شده آمادهٔ ویرایش است.':'در حال بازیابی پیش‌نویس…';$('draft-status').classList.toggle('error',entry.dirty);}}},
 status(id,message,error,state){if(current?.id===id){const labels={loading:'در حال بازیابی',clean:'بدون تغییر',unsaved:'ذخیره‌نشده',saving:'در حال ذخیره',saved:'ذخیره‌شده',failed:'ذخیره ناموفق',offline:'ارتباط قطع است',conflict:'تعارض نسخه‌ها'};
 $('draft-status').dataset.state=state||'loading';$('draft-status').textContent=(labels[state]||'وضعیت پیش‌نویس')+' · '+message;$('draft-status').classList.toggle('error',error);renderDraftRecovery();}const entry=drafts.entries.get(id),item=info?.jobs?.find(j=>j.id===id);if(item&&entry?.ready&&!entry.dirty){item.title=entry.title;item.updated_at=entry.updated_at||item.updated_at;renderHistory();}}
});
const transcriptWorkspace=globalThis.StudioWorkspace?new StudioWorkspace({get:$,
 composition(id,active){drafts.composition(id,active);},
 edit(text,segments){if(!current?.result)return false;if(text.length>drafts.maxCharacters){status('متن از سقف پیش‌نویس طولانی‌تر است؛ تغییر را کوتاه کنید.',true);return false;}$('editor').value=text;countWords();drafts.edit(current.id,text,segments);return true;},
 notify:message=>status(message,true)
}):null;
function renderDraftRecovery(){
 const entry=drafts.entries.get(current?.id),state=entry?.state;
 $('draft-recovery').classList.toggle('hidden',!['failed','offline','conflict'].includes(state));
 if(!entry?.remote)$('saved-draft-view').classList.add('hidden');
 else{
  const saved=entry.remote;$('saved-draft-meta').textContent=(saved.title||'بدون عنوان')+' · نسخهٔ '+saved.revision.toLocaleString('fa-IR')+' · '+(saved.updated_at?dateLabel(saved.updated_at):'پیش‌نویسی ذخیره نشده است');
  $('saved-draft-text').value=saved.text??entry.initial;$('saved-draft-view').classList.remove('hidden');
 }
 if(entry?.dirty&&entry.rescueFailed)$('draft-status').textContent+=' · بازیابی مرورگر در دسترس نیست؛ صفحه را نبندید.';
}
async function copyCurrentDraft(){
 const id=current?.id,entry=drafts.entries.get(id);if(!entry)return;
 try{await navigator.clipboard.writeText(entry.text);if(current?.id===id)$('draft-status').textContent+=' · متن محلی کپی شد.';}
 catch{if(current?.id===id){$('whole-text-editor').open=true;if($('editor').value!==entry.text)$('editor').value=entry.text;$('editor').focus();$('editor').select();$('copy-status').textContent='کپی خودکار در دسترس نیست؛ متن انتخاب شد. با میان‌بر کپی کنید.';}}
}
$('copy-current-draft').addEventListener('click',copyCurrentDraft);
$('download-current-draft').addEventListener('click',()=>{const entry=drafts.entries.get(current?.id);if(entry)download(JSON.stringify({schema_version:'studio-local-recovery-1.0',job_id:current.id,text:entry.text,title:entry.title,segment_texts:entry.segment_texts,base_revision:entry.revision,simulated:current.result.model.simulated===true},null,2),current.id+'-local-draft.json','application/json;charset=utf-8');});
$('inspect-draft').addEventListener('click',async()=>{
 const id=current?.id;if(!id)return;const saved=await drafts.inspect(id);if(!saved||current?.id!==id)return;
 $('saved-draft-meta').textContent=(saved.title||'بدون عنوان')+' · نسخهٔ '+saved.revision.toLocaleString('fa-IR')+' · '+(saved.updated_at?dateLabel(saved.updated_at):'پیش‌نویسی ذخیره نشده است');
 $('saved-draft-text').value=saved.text??drafts.entries.get(id).initial;$('saved-draft-view').classList.remove('hidden');
});
let pendingDraftReplacement=null;
async function restoreCurrentDraft(expectedRevision){
 const id=current?.id,entry=drafts.entries.get(id);if(!current?.result||!entry)return;
 const generation=entry.generation;
 const saved=expectedRevision===undefined?await drafts.inspect(id):entry.remote;
 if(!saved||current?.id!==id||entry.generation!==generation)return;
 pendingDraftReplacement={id,generation,revision:saved.revision};
 $('draft-replace-description').textContent='نسخهٔ ذخیره‌شدهٔ '+saved.revision.toLocaleString('fa-IR')+' ('+(saved.title||'بدون عنوان')+') جای متن و عنوان محلی را می‌گیرد. ابتدا نسخهٔ محلی را کپی یا دریافت کنید. تأیید می‌کنید؟';
 $('draft-replace-confirm').classList.remove('hidden');$('confirm-draft-replace').focus();
}
$('replace-draft').addEventListener('click',()=>{const remote=drafts.entries.get(current?.id)?.remote;if(remote)return restoreCurrentDraft(remote.revision);});
$('cancel-draft-replace').addEventListener('click',()=>{pendingDraftReplacement=null;$('draft-replace-confirm').classList.add('hidden');});
$('confirm-draft-replace').addEventListener('click',async()=>{
 const pending=pendingDraftReplacement;pendingDraftReplacement=null;$('draft-replace-confirm').classList.add('hidden');
 if(!pending||current?.id!==pending.id)return;
 const entry=drafts.entries.get(pending.id);
 if(entry?.generation!==pending.generation){$('draft-status').textContent='پس از درخواست جایگزینی، ویرایش تازه‌ای انجام شد؛ متن محلی حفظ شد. دوباره نسخه‌ها را بررسی کنید.';return;}
 await drafts.restore(pending.id,pending.revision);renderDraftRecovery();
});
$('session-title').addEventListener('input',()=>{if(current?.result)drafts.title(current.id,$('session-title').value);});
$('history-search').addEventListener('input',renderHistory);
$('history-sort').addEventListener('change',renderHistory);
function openInput(){
 if(lastSubmittedFile && source===lastSubmittedFile){
  $('player').pause();$('player').removeAttribute('src');$('audio-file').value='';
  if(objectURL)URL.revokeObjectURL(objectURL);
  source=null;objectURL=null;lastSubmittedFile=null;recorded=false;capturedSilence=false;
  $('source-preview').classList.add('hidden');enable();
 }
 resetProcessingRoute();$('input-status').textContent='';$('workspace').classList.add('show-input');openPage('input');updateJourney();
}
$('new-session').addEventListener('click',openInput);
$('home-create').addEventListener('click',openInput);
$('align-segments').addEventListener('click',()=>{const w=transcriptWorkspace;if(!w?.result?.segments.length||!window.confirm('متن یکپارچه با متن تمام بخش‌های اصلی جایگزین شود؟ ویرایش فعلی را ابتدا دریافت کنید.'))return;const values=w.result.segments.map(s=>s.edited_text??s.display_text);const texts=Object.fromEntries(values.map((s,i)=>[w.key(i),s]));const text=w.join(values);drafts.edit(current.id,text,texts);$('editor').value=text;w.apply(drafts.entries.get(current.id));countWords();});
for(const kind of ['srt','vtt'])$('edited-'+kind).addEventListener('click',async()=>{
 const id=current?.id;if(!id)return;
 try{await drafts.save(id);const entry=drafts.entries.get(id);if(!entry?.ready||entry.dirty||entry.saving){status('پیش از خروجی، ذخیرهٔ آخرین ویرایش باید تأیید شود.',true);return;}
 const data=await(await api('/api/jobs/'+id+(current.transcript?'/region-subtitles/':'/subtitles/')+kind)).arrayBuffer();download(data,id+'-edited.'+kind,kind==='vtt'?'text/vtt;charset=utf-8':'application/x-subrip;charset=utf-8');}
 catch(e){status('زیرنویس دریافت نشد؛ زمان‌بندی یا ذخیرهٔ ویرایش را بررسی کنید. '+e.message,true);}
});
$('save-draft').addEventListener('click',async()=>{if(current?.result){const entry=drafts.entries.get(current.id);if(entry?.ready&&!entry.dirty){$('draft-status').textContent='تغییر ذخیره‌نشده‌ای ندارید.';return;}await drafts.save(current.id);}});
$('restore-draft').addEventListener('click',()=>restoreCurrentDraft());
$('refresh-history').addEventListener('click',async()=>{try{await refreshInfo();if(info.active_job_id)watch(info.active_job_id);else if(current)watch(current.id);else status('سابقه به‌روز شد.');}catch(e){status(e.message,true);}});
$('cancel-job').addEventListener('click',async()=>{const id=info?.active_job_id;if(!id)return;try{await api('/api/jobs/'+id+'/cancel',{method:'POST'});await refreshInfo();watch(id);}catch(e){status(e.message,true);}});
$('retry-job').addEventListener('click',async()=>{if(!current||busy||info?.active_job_id)return;try{busy=true;enable();const j=await(await api('/api/jobs/'+current.id+'/retry',{method:'POST'})).json();await refreshInfo();watch(j.id);}catch(e){busy=false;status(e.message,true);enable();}});
$('delete-job').addEventListener('click',async()=>{
 const id=current?.id;if(!id||!window.confirm('فایل صوتی، نتیجه و پیش‌نویس این کار برای همیشه حذف شوند؟'))return;
 try{await api('/api/jobs/'+id,{method:'DELETE'});drafts.forget(id);++watchSerial;clearTimeout(timer);clearReviewAudio();current=null;busy=false;checkpointPartial=null;$('checkpoint-panel').classList.add('hidden');$('partial-text').value='';emptyState();$('job-state').textContent='آمادهٔ شروع';$('result').classList.add('hidden');$('empty').classList.remove('hidden');$('simulation').classList.add('hidden');await refreshInfo();$('session-nav').disabled=true;openPage('home');status('کار انتخاب‌شده حذف شد.');if(info.active_job_id)watch(info.active_job_id);}catch(e){status(e.message,true);}
});
$('editor').addEventListener('input',()=>{countWords();if(current?.result){drafts.edit(current.id,$('editor').value);transcriptWorkspace?.wholeText();}});
$('copy-text').addEventListener('click',async()=>{
 if(!current?.result)return;
 const id=current.id,text=(current.result.model.simulated?'[SIMULATED — NOT SPEECH RECOGNITION]\n':'')+$('editor').value;
 try{await navigator.clipboard.writeText(text);if(current?.id===id)$('copy-status').textContent='متن در حافظهٔ موقت کپی شد.';}
 catch{if(current?.id===id){$('copy-status').textContent='کپی خودکار در دسترس نیست؛ متن را انتخاب کنید و با میان‌بر کپی بردارید.';$('editor').focus();$('editor').select();}}
});
window.addEventListener('pagehide',()=>{drafts.flushLocal();recorder.cancel();clearReviewAudio();if(objectURL)URL.revokeObjectURL(objectURL);});
window.addEventListener('beforeunload',e=>{if(recorder.state!=='idle'||drafts.pending()||globalThis.meetingSummary?.reportDirty||globalThis.intelligenceWorkspace?.dirty||globalThis.intelligenceWorkspace?.working){drafts.flushLocal();e.preventDefault();e.returnValue='';}});
$('edited-txt').addEventListener('click',()=>{if(current?.result)download((current.result.model.simulated?'[SIMULATED — NOT SPEECH RECOGNITION]\n':'')+$('editor').value+'\n',current.id+'-edited.txt','text/plain;charset=utf-8')});
$('edited-json').addEventListener('click',()=>{if(current?.result){const entry=drafts.entries.get(current.id);if(current.transcript){download(JSON.stringify({schema_version:'persianasr-transcript-export-1.0',original:current.transcript,draft:{text:$('editor').value,region_texts:entry?.segment_texts??null,revision:entry?.revision??0}},null,2),current.id+'-edited.json','application/json');return;}const r=JSON.parse(JSON.stringify(current.result));r.edited_text=$('editor').value;if(entry?.segment_texts)r.segments.forEach((s,i)=>{s.edited_text=entry.segment_texts[i];});download(JSON.stringify(r,null,2),current.id+'-edited.json','application/json')}});
refreshMicrophones().catch(()=>{});
refreshInfo().then(()=>{if(info.active_job_id){openPage('session',false);watch(info.active_job_id);}else{const latest=info.jobs.at(-1);if(latest)watch(latest.id);else status('آماده است؛ ضبط را شروع کنید یا فایل WAV انتخاب کنید.');}}).catch(e=>status(e.message,true));

if(globalThis.StudioMeetingSummary)globalThis.meetingSummary=new StudioMeetingSummary($,api,(id,region)=>{
 const w=transcriptWorkspace;let i=w?.result?.segments.findIndex(s=>s.id===id);
 if(i<0&&region&&!w.canonical)i=w.result.segments.findIndex(s=>s.raw_text===region.text&&s.start===region.start&&s.end===region.end);
 if(i>=0){showPane('transcript');$('transcript-search').value='';w.filter(false);w.select(i,false);w.rows[i].input.focus();w.rows[i].row.scrollIntoView({block:'center'});return;}
 if(region){showPane('transcript');const editor=$('editor'),at=editor.value.indexOf(region.text);if(at>=0&&editor.value.indexOf(region.text,at+1)<0){$('whole-text-editor').open=true;editor.focus();editor.setSelectionRange(at,at+region.text.length);editor.scrollIntoView({block:'center'});}else status('این بخش در نمای قدیمی قابل انتخاب نیست؛ نقل‌قول منبع در گزارش نمایش داده شده است.',true);}
});
if(globalThis.StudioIntelligence)globalThis.intelligenceWorkspace=new StudioIntelligence($('intelligence'),{
 api,audio:$('result-player'),download,
 session(){
  const entry=drafts.entries.get(current?.id);
  return {job:current?.id,ready:entry?.ready,dirty:entry?.dirty,revision:entry?.revision,
   title:entry?.title,simulated:current?.result?.model.simulated,
   audio:reviewJobId===current?.id&&!!reviewURL&&!$('result-player').error,
   regionIds:current?.transcript?.regions.map(r=>r.id)??[],
   regions:current?.transcript?.regions.map(r=>({id:r.id,text:entry?.segment_texts?.[r.id]??r.text}))??[]};
 },
 jump(region,source){
  const entry=drafts.entries.get(current?.id),w=transcriptWorkspace;
  const i=w?.result?.segments.findIndex(s=>s.id===region.id)??-1;
  if(current?.id!==source.job_id||current.transcript?.result_id!==source.transcript_id||
    !entry?.ready||entry.dirty||entry.revision!==source.draft_revision||i<0||
    w.rows[i].input.value!==region.text)return false;
  showPane('transcript');$('transcript-search').value='';w.filter(false);w.select(i,false);
  requestAnimationFrame(()=>{w.rows[i].input.focus();w.rows[i].row.scrollIntoView({block:'center'});});
  return true;
 }
});
