'use strict';
let speakerView=null,speakerFilter='',speakerTimer,speakerBusy=false,turnClip;

const speakerPath=()=>'/api/jobs/'+activeJob.id;
const liveSpeakers=()=>speakerView?.status==='ready'&&speakerView.revision?.source.draft_revision===source?.revision;
const latestSpeakers=()=>liveSpeakers()&&speakerView.revision.revision===speakerView.latest_revision;
const currentTracks=()=>speakerView?.tracks?.filter(track=>!track.merged_into)??[];
const trackLabel=track=>track.label||'گویندهٔ '+digits(track.ordinal);
const trackById=id=>speakerView?.tracks?.find(track=>track.id===id);
const speakerTitle=id=>{const track=trackById(id);return track?trackLabel(track):'نامشخص';};
const speakerDuration=seconds=>seconds<60?digits(seconds.toFixed(2)).replace('.','٫')+' ثانیه':time(seconds);
const attributionStates={single:'',unknown:'نامشخص',ambiguous:'انتساب مبهم',overlap:'هم‌پوشانی'};
const speakerOps={rename:'نام‌گذاری',merge:'ادغام',split:'جداسازی',reassign:'اصلاح انتساب',mark_reviewed:'ثبت بازبینی گویندگان',rebind:'اتصال به نسخهٔ جاری'};

function resetSpeakers(){
  speakerView=null;speakerFilter='';speakerBusy=false;clearTimeout(speakerTimer);turnClip?.abort();
}
async function loadSpeakers(revision){
  const generation=epoch;
  const view=await json(speakerPath()+'/speakers'+(revision?'?revision='+revision:''));
  if(epoch!==generation)return;
  speakerView=view;paintSpeakers();
  if(['running','cancelling'].includes(view.task?.status))scheduleSpeakerPoll();
}
function paintSpeakers(){
  if(reading){
    const tools=$('#speaker-tools');
    if(tools){tools.innerHTML=speakerReaderTools();readerLines();}
  }else if(screenName==='document'&&['people','evidence'].includes(panelMode))drawPanel();
  refreshAssistantSources();
}
function scheduleSpeakerPoll(){
  clearTimeout(speakerTimer);
  const generation=epoch;
  speakerTimer=setTimeout(async()=>{
    try{
      const task=await json(speakerPath()+'/speaker-analysis');
      if(epoch!==generation)return;
      if(['running','cancelling'].includes(task.status)){speakerView.task=task;paintSpeakers();scheduleSpeakerPoll();}
      else {await loadSpeakers();if(epoch===generation){speakerView.task=task;paintSpeakers();}}
    }catch(error){if(epoch===generation)notice(error.message);}
  },950);
}
async function startSpeakers(){
  if(speakerBusy)return;
  const field=$('#speaker-count'),count=field?.value.trim();
  if(count&&(!field.checkValidity()||!/^[0-9]+$/.test(count)))return notice('تعداد گویندگان باید بین ۱ تا ۱۶ باشد.');
  const generation=epoch;
  speakerBusy=true;
  try{
    const task=await json(speakerPath()+'/speaker-analysis'+(count?'?count='+count:''),{method:'POST'});
    if(epoch!==generation)return;
    speakerView.task=task;paintSpeakers();scheduleSpeakerPoll();
  }finally{if(epoch===generation)speakerBusy=false;}
}
function speakerChip(id){
  const track=trackById(id);
  if(!track)return '';
  return '<span class="speaker-chip" data-speaker-color="'+((track.ordinal-1)%6+1)+'"><span aria-hidden="true">'+digits(track.ordinal)+'</span>'+mixedText(trackLabel(track))+'</span>';
}
function attributionMarkup(region,correction=false){
  const item=liveSpeakers()&&speakerView.attribution[region.id];
  if(!item)return '';
  return item.speakers.map(speakerChip).join('')+
    (attributionStates[item.state]?'<small>'+attributionStates[item.state]+'</small>':'')+
    (item.origin==='human'?'<small>اصلاح انسانی</small>':'')+
    (correction&&latestSpeakers()?ib('speaker-region','اصلاح گویندهٔ متن','edit',region.id):'');
}
function speakerMatches(region){
  if(!liveSpeakers()||!speakerFilter)return true;
  const row=speakerView.attribution[region.id];
  return speakerFilter.startsWith('@')?row?.state===speakerFilter.slice(1):row?.speakers.includes(speakerFilter);
}
function speakerInspector(){
  const view=speakerView;
  if(!view)return '<p class="panel-note">در حال خواندن وضعیت گویندگان…</p>';
  const status=view.task?.status,working=['running','cancelling'].includes(status);
  const note=working?'در حال تفکیک محلی صدا…':status==='failed'?'تفکیک صدا انجام نشد. ظرفیت حافظه و وضعیت منبع را بررسی کنید.':status==='cancelled'?'تفکیک صدا لغو شد.':'';
  const taskMarkup=(note?'<p role="status">'+note+'</p>':'')+(status==='running'?btn('speaker-cancel','لغو تفکیک','close'):'');
  if(view.status==='unavailable'){
    const launch=view.enabled&&view.eligible&&!working&&!report.historical;
    return taskMarkup+'<p class="panel-note">'+(launch?'برای تفکیک محلی صدا، پردازش را آغاز کنید.':'تفکیک گویندگان برای این جلسه در دسترس نیست.')+'</p>'+
      (launch?'<label>تعداد گویندگان (اختیاری)<input id="speaker-count" type="number" min="1" max="16" placeholder="خودکار"></label>'+btn('speaker-start','تفکیک گویندگان','people','','primary'):'');
  }
  const active=currentTracks(), seconds=active.reduce((a,t)=>a+t.seconds,0);
  const trackRows=active.map(track=>'<li>'+speakerChip(track.id)+
    (view.audio_bound?'<small>'+time(track.seconds)+(seconds?' · '+digits(Math.round(100*track.seconds/seconds))+'٪':'')+'</small>':'')+
    (latestSpeakers()&&!report.historical?ib('speaker-manage','ویرایش '+trackLabel(track),'edit',track.id):'')+'</li>').join('');
  const history=view.history.slice().reverse().map(rev=>btn('speaker-history','نسخهٔ '+digits(rev.revision)+' · '+(rev.event?speakerOps[rev.event.edit.operation]:'نتیجهٔ محلی'),'history',rev.revision,'menuitem')).join('');
  return taskMarkup+'<p class="panel-note">'+(view.status==='stale'?'انتساب این نسخه به متن جاری متصل نیست.':view.reviewed?'انتساب بازبینی‌شده':'انتساب ماشینی و اصلاحات · در انتظار بازبینی')+'</p>'+
    '<ul class="speaker-list">'+trackRows+'</ul>'+
    (view.audio_bound&&active.length?'<p class="panel-note">هم‌پوشانی '+speakerDuration(view.overlap_seconds)+' · سهم از مجموع زمان منتسب به گویندگان</p>':'')+
    (liveSpeakers()&&!report.historical?btn('reader','رونوشت و خط زمانی','audio'):'')+
    (latestSpeakers()&&!view.reviewed&&!report.historical?btn('speaker-review','ثبت بازبینی گویندگان','check'):'')+
    (view.status==='stale'&&view.audio_bound&&view.revision.revision===view.latest_revision&&!report.historical?btn('speaker-rebind','اتصال به متن جاری','evidence'):'')+
    (view.revision.revision!==view.latest_revision?btn('speaker-history','بازگشت به انتساب جاری','history'):'')+
    '<details class="topic"><summary>تاریخچهٔ انتساب</summary>'+history+'</details>';
}
function speakerOptions(active,selected=''){
  return active.map(track=>'<option value="'+esc(track.id)+'" '+(track.id===selected?'selected':'')+'>'+esc(trackLabel(track))+'</option>').join('');
}
function speakerReaderTools(){
  if(!liveSpeakers())return '<p class="reader-info">متن جاری · انتساب گوینده در دسترس نیست</p>';
  const active=currentTracks();
  const options=Object.entries(attributionStates).filter(([name])=>name!=='single').map(([key,label])=>'<option value="@'+key+'" '+(speakerFilter==='@'+key?'selected':'')+'>'+label+'</option>').join('');
  const tracks=active.map(track=>{
    const turns=speakerView.turns.filter(t=>t.speaker_id===track.id);
    return '<li>'+speakerChip(track.id)+'<div>'+turns.map(turn=>btn('speaker-play',stamp(turn.start_frame/speakerView.sample_rate),'play',turn.id,'source-link')).join('')+'</div></li>';
  }).join('');
  return '<label class="sr-only" for="speaker-filter">فیلتر بر اساس گوینده</label><select id="speaker-filter"><option value="">همهٔ گویندگان</option>'+speakerOptions(active,speakerFilter)+options+'</select>'+
    '<details class="speaker-timeline"><summary>خط زمانی گویندگان</summary><ul class="speaker-list">'+tracks+'</ul></details>';
}
function speakerEditor(kind,id){
  const active=currentTracks();
  const speaker=trackById(id);
  if(!latestSpeakers()||report.historical)return;
  let content='';
  if(kind==='region'){
    content='<label>انتساب گوینده<select name="target"><option value="">نامشخص</option>'+speakerOptions(active)+'</select></label>'+
      '<label>دلیل اصلاح<input name="note" required maxlength="400"></label>';
  }else if(speaker){
    const turns=speakerView.turns.filter(t=>t.speaker_id===id);
    content='<label>عملیات<select name="operation"><option value="rename">نام‌گذاری</option>'+
      (active.length>1?'<option value="merge">ادغام</option>':'')+
      (turns.length?'<option value="split">جداسازی بازه</option><option value="reassign">انتساب مجدد بازه</option>':'')+'</select></label>'+
      '<div data-speaker-fields="rename"><label>نام نمایشی<input name="label" maxlength="80" value="'+esc(speaker.label||'')+'"></label></div>'+
      '<div data-speaker-fields="target" hidden><label>گویندهٔ مقصد<select name="target"><option value="">نامشخص</option>'+speakerOptions(active.filter(t=>t.id!==id))+'</select></label></div>'+
      '<div data-speaker-fields="turn" hidden><label>بازه<select name="turn">'+turns.map(turn=>'<option value="'+esc(turn.id)+'">'+esc(stamp(turn.start_frame/speakerView.sample_rate)+' – '+stamp(turn.end_frame/speakerView.sample_rate))+'</option>').join('')+'</select></label></div>';
  }
  menu(kind==='region'?'اصلاح انتساب متن':speakerTitle(id),'<form id="speaker-edit" data-kind="'+kind+'" data-id="'+esc(id)+'">'+content+'<button class="primary">ثبت نسخهٔ تازه</button></form>');
}
async function applySpeakerEdit(edit){
  if(speakerBusy||report.historical||!speakerView?.revision)return;
  const generation=epoch, view=speakerView;
  speakerBusy=true;
  try{
    const result=await json(speakerPath()+'/speakers',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({
      expected_revision:view.revision.revision,expected_audio_sha256:view.revision.audio_sha256,
      expected_source_fingerprint:view.current_source_fingerprint,edit
    })});
    if(epoch!==generation)return;
    speakerView=result;popup.close();paintSpeakers();notice('نسخهٔ تازهٔ انتساب ذخیره شد.');
  }finally{if(epoch===generation)speakerBusy=false;}
}
async function playSpeakerTurn(id){
  if(!liveSpeakers()||!reading)return;
  const selection=speakerView,generation=epoch,turn=selection.turns.find(t=>t.id===id);
  if(!turn||!selection.audio_bound)return;
  const path=speakerPath()+'/speaker-audio?revision='+selection.revision.revision;
  const blob=await (await api(path)).blob();
  if(epoch!==generation||!reading||speakerView!==selection)return;
  turnClip?.abort();audio.pause();
  if(mediaUrl)URL.revokeObjectURL(mediaUrl);
  mediaUrl=URL.createObjectURL(blob);audioJob=activeJob.id;audio.src=mediaUrl;attachAudio();
  await ensureMetadata();
  if(epoch!==generation||!reading||speakerView!==selection)return;
  const start=turn.start_frame/selection.sample_rate,end=turn.end_frame/selection.sample_rate;
  if(Math.abs(audio.duration-selection.frame_count/selection.sample_rate)>.05||end>audio.duration+.001)throw Error('زمان شاهد صوتی معتبر نیست.');
  audio.currentTime=start;
  turnClip=new AbortController();
  const clip=turnClip;
  audio.addEventListener('timeupdate',()=>{if(audio.currentTime>=end)audio.pause();},{signal:clip.signal});
  audio.addEventListener('pause',()=>clip.abort(),{signal:clip.signal,once:true});
  try {await audio.play();}
  catch(error){if(error.name!=='AbortError')throw error;}
}
document.addEventListener('change',event=>{
  if(event.target.id==='speaker-filter'){speakerFilter=event.target.value;readerLines();}
  if(event.target.name==='operation'&&event.target.form?.id==='speaker-edit'){
    const operation=event.target.value;
    for(const node of event.target.form.querySelectorAll('[data-speaker-fields]')){
      node.hidden=!(node.dataset.speakerFields==='rename'?operation==='rename':
        node.dataset.speakerFields==='target'?['merge','reassign'].includes(operation):['split','reassign'].includes(operation));
    }
  }
});
document.addEventListener('submit',event=>{
  const form=event.target;
  if(form.id!=='speaker-edit')return;
  event.preventDefault();
  const values=new FormData(form),target=values.get('target')||null,id=form.dataset.id;
  const operation=values.get('operation');
  const edit=form.dataset.kind==='region'?{operation:'reassign',region:id,target,note:values.get('note')}:
    operation==='rename'?{operation,speaker:id,label:values.get('label')}:
    operation==='merge'?{operation,speaker:id,target}:
    operation==='split'?{operation,speaker:id,turns:[values.get('turn')]}:
    {operation:'reassign',turns:[values.get('turn')],target};
  applySpeakerEdit(edit).catch(error=>notice(error.message));
});
