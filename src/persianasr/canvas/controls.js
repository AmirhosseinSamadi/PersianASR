'use strict';
function fileOptions(){
  const names={'small-cpu':'سبک · پردازنده','legacy-large-cpu':'دقیق · پردازنده','small-gpu-strict':'سبک · کارت گرافیک','turbo-gpu-strict':'سریع · کارت گرافیک'};
  if(info.file_profiles?.length)return info.file_profiles.map(p=>({value:'profile='+encodeURIComponent(p.id),label:names[p.id]||p.id,ok:p.available,preferred:p.id===info.default_file_profile}));
  return info.models.filter(m=>m.id!=='mock'&&!m.simulated).map(m=>({value:'backend='+encodeURIComponent(m.id),label:m.id.includes('/small')?'سبک · محلی':m.id.includes('turbo')?'سریع · محلی':'دقیق · محلی',ok:m.installed&&!m.failure,preferred:m.id===info.default_backend}));
}
async function intake(){
  if(!safeToLeave())return;const gen=resetScreen('intake');history.replaceState(null,'','/#new');
  paper.innerHTML='<p role="status">در حال بررسی ظرفیت ضبط و رونویسی…</p>';
  try{const data=await json('/api/info');if(epoch!==gen)return;info=data;}catch(e){if(gen===epoch)failure(e,'new');return;}
  const options=fileOptions(),preferred=options.find(o=>o.preferred);
  paper.innerHTML=coverFigure()+'<div class="paper-body home"><div class="doc-kicker">دفتر جلسه‌ها</div><h1>جلسهٔ جدید</h1><p>صدای ضبط‌شده را وارد کنید یا با میکروفن همین دستگاه ضبط کنید.</p>'+
    '<section class="section"><h2>صدای جلسه</h2><label class="file-label">انتخاب فایل WAV<input id="file" type="file" accept=".wav,audio/wav,audio/x-wav"></label>'+
    '<div class="actions">'+btn('record','ضبط با میکروفن','audio')+btn('stop','پایان ضبط','check','','','hidden')+btn('discard-record','لغو ضبط','close','','','hidden')+'</div><p id="record-status" role="status"></p><audio id="preview" controls hidden></audio></section>'+
    '<section class="section"><label>روش رونویسی<select id="native-model">'+(!preferred?.ok?'<option value="">یک روش در دسترس انتخاب کنید</option>':'')+options.map(o=>'<option value="'+esc(o.value)+'" '+(o.ok?'':'disabled')+' '+(o.preferred&&o.ok?'selected':'')+'>'+esc(o.label)+(o.ok?'':' · در دسترس نیست')+'</option>').join('')+'</select></label>'+
    '<p class="panel-note" id="intake-note">'+(info.active_job_id?'یک جلسه در حال پردازش است.':options.some(o=>o.ok)?'فایل صوتی روی همین دستگاه پردازش می‌شود.':'هیچ روش رونویسی محلی آماده نیست.')+'</p>'+
    btn('submit','شروع رونویسی','forward','','primary','disabled')+'</section></div>';
  refreshRecording();toolbar();drawPanel();
}
function refreshRecording(){
  if(screenName!=='intake'||!$('#file'))return;
  const busy=recorder.state!=='idle';
  $('#file').disabled=busy||submitting;
  $('[data-act=record]').hidden=busy;
  $('[data-act=record]').disabled=submitting||!info.recording?.available||!!info.active_job_id;
  $('[data-act=stop]').hidden=recorder.state!=='recording';
  $('[data-act=discard-record]').hidden=!busy;
  $('#record-status').textContent=recordingMessage||(!info.recording?.available?'ضبط در این نشست در دسترس نیست. یک فایل WAV انتخاب کنید.':'');
  $('[data-act=submit]').disabled=busy||submitting||!chosenFile||!$('#native-model').value||!!info.active_job_id;
}
function chooseFile(blob,label){
  if(!blob||blob.size>info.max_bytes||blob.size<44){notice('فایل خالی یا بزرگ‌تر از ظرفیت مجاز است.');return;}
  if(previewUrl)URL.revokeObjectURL(previewUrl);
  chosenFile=blob;previewUrl=URL.createObjectURL(blob);$('#preview').src=previewUrl;$('#preview').hidden=false;
  recordingMessage=label;refreshRecording();
}
const recorder=new StudioRecorder({
  state(s){recordingMessage={requesting:'در انتظار اجازهٔ میکروفن…',recording:'در حال ضبط',stopping:'در حال ذخیرهٔ صدا…',idle:''}[s];refreshRecording();},
  level(){},time(s){recordingTime=s;recordingMessage='در حال ضبط · '+stamp(s);refreshRecording();},
  silence(on){if(on)notice('هنوز سیگنال صدا دریافت نشده است.');},
  error(message){recordingMessage=message;refreshRecording();},
  complete(blob,secs,limited,interrupted,details){chooseFile(blob,(interrupted?'ضبط قطع شد':limited?'به سقف ضبط رسیدید':'ضبط آماده است')+' · '+stamp(secs)+(details.digitalSilence?' · صدا کاملاً ساکت است':''));}
});
async function submitAudio(){
  if(submitting||!chosenFile||recorder.state!=='idle')return;
  const choice=$('#native-model').value;if(!fileOptions().some(o=>o.ok&&o.value===choice))return;
  submitting=true;refreshRecording();$('#intake-note').textContent='در حال ارسال فایل به پردازشگر محلی…';
  try{const value=await json('/api/jobs?'+choice+'&mode=auto',{method:'POST',headers:{'Content-Type':'audio/wav'},body:chosenFile});chosenFile=null;submitting=false;await openJob(value.id);}
  catch(e){$('#intake-note').textContent=e.message;}finally{submitting=false;refreshRecording();}
}
function showOutline(){
  menu('فهرست سند',Object.entries(labels).map(([v,n])=>btn('section',n,'doc',v,'menuitem')).join('')+
    (originFold.length?btn('origin','بازگشت به جای قبلی','history','','menuitem'):''));
}
function openSection(key){
  const node=$('#s-'+CSS.escape(key));if(!node)return;
  folded.delete(key);node.querySelector('.section-content').hidden=false;node.querySelector('[data-act=fold]').setAttribute('aria-expanded','true');
  node.scrollIntoView({block:'start'});node.querySelector('button').focus({preventScroll:true});
}
async function handle(action,v,b){
  if(action!=='close'&&popup.open)popup.close();
  switch(action){
    case 'library':return library();
    case 'new':return intake();
    case 'open':return openJob(v);
    case 'close':return popup.close();
    case 'settings':panelMode='appearance';panelOpen=true;break;
    case 'panel':panelOpen=!panelOpen;break;
    case 'mode':panelMode=v;panelOpen=true;if(v==='assistant')return openAssistant();break;
    case 'people':panelMode='people';panelOpen=true;break;
    case 'speaker-start':return startSpeakers();
    case 'speaker-cancel':await json(speakerPath()+'/speaker-cancel',{method:'POST'});return scheduleSpeakerPoll();
    case 'speaker-manage':return speakerEditor('track',v);
    case 'speaker-region':return speakerEditor('region',v);
    case 'speaker-history':return loadSpeakers(v);
    case 'speaker-review':return applySpeakerEdit({operation:'mark_reviewed'});
    case 'speaker-rebind':return applySpeakerEdit({operation:'rebind'});
    case 'speaker-play':return playSpeakerTurn(v);
    case 'theme':case 'width':case 'type':case 'coverSize':case 'accent':return applyPrefs({[action]:v});
    case 'art':return applyPrefs({art:v,image:'',cover:true});
    case 'cover-library':return menu('انتخاب جلد',Object.entries(covers).map(([key,c])=>'<button class="cover-print" data-act="art" data-val="'+key+'" aria-pressed="'+(!prefs.image&&currentArt()===key)+'"><img alt="" src="assets/cover-'+key+'.jpg"><span>'+c.name+(recommended[prefs.theme]===key?' · پیشنهاد این بوم':'')+'</span></button>').join('')+btn('upload-cover','انتخاب تصویر از دستگاه…','folder','','menuitem'));
    case 'upload-cover':return $('#cover-file').click();
    case 'record':{const budget=info.recording;if(!budget?.available)return;$('#preview').pause();return recorder.start(budget.max_seconds,budget.max_bytes,inputDevice,{chunkSeconds:budget.chunk_seconds,maxChunks:budget.max_chunks});}
    case 'stop':return recorder.stop();
    case 'discard-record':recorder.cancel();recordingMessage='ضبط لغو شد.';return refreshRecording();
    case 'submit':return submitAudio();
    case 'cancel':case 'retry':{const id=activeJob.id,gen=epoch;b.disabled=true;try{const result=await json('/api/jobs/'+id+'/'+action,{method:'POST'});if(epoch===gen)return openJob(action==='retry'?result.id:id);}finally{b.disabled=false;}break;}
    case 'reader':if(report.historical){notice('رونوشتِ کامل مربوط به جلسهٔ جاری است. شاهد تاریخی را از خود گزارش باز کنید.');return;}return showReader();
    case 'return-doc':return backToDoc();
    case 'sound':if(await loadAudio())attachAudio();return;
    case 'play-region':{const r=source.regions.find(x=>x.id===v);if(!Number.isFinite(r?.start)||!Number.isFinite(r.end))return;
      if(await loadAudio()){attachAudio();await ensureMetadata();if(!reading||!source?.regions.includes(r))return;if(r.end<=audio.duration+.001){audio.currentTime=r.start;await audio.play();}}return;}
    case 'linked':{const f=report.factById(v);if(!f)return;backToDoc();const row=paper.querySelector('[data-fact="'+CSS.escape(v)+'"]');if(row){const section=row.closest('.section');if(section)openSection(section.id.slice(2));row.scrollIntoView({block:'center'});row.querySelector('button')?.focus();}return;}
    case 'fold':{const body=b.closest('.section').querySelector('.section-content');body.hidden=!body.hidden;if(body.hidden)folded.add(v);else folded.delete(v);b.setAttribute('aria-expanded',String(!body.hidden));return;}
    case 'outline':return showOutline();
    case 'section':originScroll=canvas.scrollTop;originFold=[true,...folded];if(phone.matches){panelOpen=false;drawPanel();}return openSection(v);
    case 'origin':folded.clear();originFold.slice(1).forEach(k=>folded.add(k));originFold=[];report.render();canvas.scrollTop=originScroll;return;
    case 'report-menu':return menu('کارهای گزارش',btn('mode','پرسش از جلسه','assistant','assistant','menuitem')+btn('reader','صدا و رونوشت','audio','','menuitem')+(source?.ready?btn('rename','نام جلسه در دفتر','edit','','menuitem'):'')+(report.report?btn('versions','تاریخچهٔ گزارش','history','','menuitem')+btn('changes','ردها و اصلاح‌ها','history','','menuitem'):'')+btn('library','بازگشت به دفتر','folder','','menuitem'));
    case 'rename':return organizeMeeting(activeJob.id);
    case 'versions':return report.openHistory(b);
    case 'changes':return report.openFindingHistory(b);
    case 'latest':return openJob(activeJob.id);
    case 'metadata':return report.edit();
    case 'finalize':return report.openReview(b);
    case 'add':return report.openFindingEditor(b,null,v);
    case 'export':return publicationMenu();
    case 'organize':return organizeMeeting(v);
    case 'edit-region':return editRegion(v);
    default:return;
  }
  toolbar();drawPanel();
}
function ensureMetadata(){
  if(audio.readyState>=1)return Promise.resolve();
  return new Promise((resolve,reject)=>{const done=()=>{clearTimeout(timer);audio.removeEventListener('loadedmetadata',ok);audio.removeEventListener('error',bad);};
    const ok=()=>{done();resolve();},bad=()=>{done();reject(Error('صدای منبع قابل خواندن نیست.'));};
    const timer=setTimeout(bad,10000);audio.addEventListener('loadedmetadata',ok);audio.addEventListener('error',bad);});
}
document.addEventListener('click',event=>{const b=event.target.closest('button[data-act]');if(!b||b.dataset.act.startsWith('assistant-'))return;
  handle(b.dataset.act,b.dataset.val,b).catch(e=>notice(e.message));});
document.addEventListener('input',e=>{if(e.target.id==='library-query'){query=e.target.value;searchLibrary();}
  if(e.target.id==='reader-query'){readerQuery=e.target.value;readerLines();}});
document.addEventListener('change',async e=>{
  const el=e.target;
  if(el.dataset.pref)applyPrefs({[el.dataset.pref]:el.checked});
  if(el.id==='sort'){sort=el.value;libraryRows();}
  if(el.id==='filter'){filter=el.value;libraryRows();}
  if(el.id==='follow')follow=el.checked;
  if(el.id==='native-model')refreshRecording();
  if(el.id==='file'&&el.files[0])chooseFile(el.files[0],el.files[0].name);
  if(el.id==='cover-file'&&el.files[0]){
    const f=el.files[0];el.value='';
    if(!['image/png','image/jpeg','image/webp'].includes(f.type)||f.size>16*1024*1024)return notice('یک تصویر PNG، JPG یا WebP کوچک‌تر از ۱۶ مگابایت انتخاب کنید.');
    try{const im=await createImageBitmap(f);const c=document.createElement('canvas'),s=Math.min(1,1400/im.width,1000/im.height);
      c.width=Math.max(1,Math.round(im.width*s));c.height=Math.max(1,Math.round(im.height*s));c.getContext('2d').drawImage(im,0,0,c.width,c.height);im.close();applyPrefs({image:c.toDataURL('image/jpeg',.84),cover:true});}
    catch{notice('خواندن تصویر ممکن نشد.');}
  }
});
document.addEventListener('keydown',e=>{if(document.querySelector('dialog[open]'))return;
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();if(reading)$('#reader-query').focus();else if(screenName==='library')$('#library-query')?.focus();else if(screenName==='document'&&!report.historical){showReader();$('#reader-query').focus();}}
  if(e.key==='Escape'){if(reading)backToDoc();else if(panelOpen){panelOpen=false;drawPanel();toolbar();}}
});
window.addEventListener('beforeunload',e=>{if(submitting||report.working||report.dirty||paper.querySelector('.inline-editor')||recorder.state!=='idle'){e.preventDefault();e.returnValue='';}});
phone.addEventListener('change',()=>{panelOpen=!phone.matches;toolbar();drawPanel();});
short.addEventListener('change',()=>document.documentElement.dataset.coverSize=effectiveCover());
applyPrefs();
const direct=location.hash.match(/^#meeting=([0-9a-f-]{36})$/);
if(direct)openJob(direct[1]);else if(location.hash==='#new')intake();else library();

