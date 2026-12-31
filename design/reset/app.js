'use strict';

const app = document.querySelector('#app');
const dialog = document.querySelector('#dialog');
const audio = document.querySelector('#audio');
const concept = document.body.dataset.concept;
const labels = {
  narrative: ['روایت','دفتر جلسه‌ها'],
  listening: ['آوا','آرشیو شنیداری'],
  review: ['سند','فهرست جلسه‌ها'],
};
const icons = {
  search:'<circle cx="10.5" cy="10.5" r="5.5"/><path d="m15 15 4 4"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  back:'<path d="M5 12h14m-6-6 6 6-6 6"/>',
  open:'<path d="M19 12H5m6-6-6 6 6 6"/>',
  play:'<path d="m9 5 11 7-11 7z" fill="currentColor" stroke="none"/>',
  pause:'<path d="M9 5v14m6-14v14" stroke-width="3"/>',
  mic:'<rect x="9" y="3" width="6" height="12" rx="3"/><path d="M6 11a6 6 0 0 0 12 0m-6 6v4"/>',
  file:'<path d="M5 4h10l4 4v12H5zm10 0v5h4M8 13h8m-8 3h6"/>',
  upload:'<path d="M12 16V4m-5 5 5-5 5 5M4 16v4h16v-4"/>',
  close:'<path d="m6 6 12 12M18 6 6 18"/>',
  check:'<path d="m5 12 4 4 10-10"/>',
  edit:'<path d="m5 15-1 5 5-1L19 9l-4-4zM13 7l4 4"/>',
  download:'<path d="M12 4v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
  tick:'<path d="M12 7v5l3 2"/><circle cx="12" cy="12" r="8"/>',
  lines:'<path d="M4 6h16M4 12h12M4 18h16"/>',
  waveform:'<path d="M3 11v2m4-6v10m5-15v20m5-16v12m4-7v2"/>',
};
const icon = name => '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">'+icons[name]+'</svg>';
const escape = value => String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fa = value => String(value).replace(/[0-9]/g, digit=>'۰۱۲۳۴۵۶۷۸۹'[+digit]);
const time = value => [Math.floor(value/60),Math.floor(value%60)].map(n=>String(n).padStart(2,'0')).join(':');
const clock = value => '<bdi class="clock" dir="ltr">'+fa(time(value))+'</bdi>';
const normal = value => value.trim().replace(/[يى]/g,'ی').replace(/ك/g,'ک').replace(/[‌\s]+/g,' ');
const storeKey = 'persianasr-design-reset::'+concept;
let saved = {};
try {saved=JSON.parse(localStorage.getItem(storeKey)||'{}')||{};} catch {}
const library = meetings.map(item=>({...structuredClone(item), findings:saved[item.id]?.findings??structuredClone(item.findings), finalized:!!saved[item.id]?.finalized}));
let meeting=null, view='home', queue=0, speaker=-1, evidence='', editing='', current=0, jobTimer=0, lastFocus=null, recorder=null, recordingStream=null, recordingTimer=0;
const name = labels[concept][0];
const marker = '<span class="mark" aria-hidden="true"><i></i><i></i><i></i><i></i></span>';
const button = (act,title,{glyph='',kind='',value='',attrs=''}={}) =>
  '<button type="button" class="btn '+kind+'" data-act="'+act+'" data-value="'+escape(value)+'" '+attrs+'>'+(glyph?icon(glyph):'')+(title?'<span>'+escape(title)+'</span>':'')+'</button>';
const compact = (act,title,glyph,value='')=>button(act,'',{glyph,value,kind:'icon-btn',attrs:'aria-label="'+escape(title)+'" title="'+escape(title)+'"'});
const statusNames={pending:'در انتظار بررسی',accepted:'تأییدشده',rejected:'ردشده'};
const pending=()=>meeting.findings.filter(item=>item.status==='pending');
const accepted=()=>meeting.findings.filter(item=>item.status==='accepted');
const find=id=>meeting.findings.find(item=>item.id===id);
const source=id=>meeting.segments.find(item=>item.id===id);
const save=()=>{
  if(meeting.local) return;
  saved[meeting.id]={findings:meeting.findings,finalized:meeting.finalized};
  try {localStorage.setItem(storeKey,JSON.stringify(saved));} catch {}
};
function announce(message) {
  const toast=document.querySelector('#toast'); toast.textContent=message;
  clearTimeout(announce.timer); announce.timer=setTimeout(()=>toast.textContent='',2600);
}
function go(next,focus=true,scroll=true) {
  view=next;
  if(scroll) window.scrollTo(0,0);
  render();
  if(focus) document.querySelector('main')?.focus({preventScroll:true});
}
function openMeeting(id){
  const next=library.find(item=>item.id===id);
  if(!next)return;
  if(meeting!==next){
    audio.pause();
    audio.src=next.source??'../assets/timing-preview.wav';
    current=0;
  }
  meeting=next; speaker=-1; evidence=''; editing='';
  queue=concept==='review'?Math.max(0,next.findings.findIndex(item=>item.status==='pending')):0;
  go(next.local?'local':concept==='narrative'?'recap':concept==='listening'?'transcript':next.finalized?'report':'review');
}
function initials(id){
  const person=meeting.people[id];
  return '<span class="initials '+person.tone+'">'+person.initials+'</span>';
}
function shell(){
  const atHome=view==='home';
  return '<header class="masthead"><button class="brand" data-act="home" aria-label="بازگشت به آغاز">'+marker+'<b>'+name+'</b></button>'+
    (!atHome?'<div class="breadcrumb">'+button('home','جلسه‌ها',{glyph:'back',kind:'quiet'})+'<span class="slash">/</span><span class="trail">'+escape(meeting?.title||'جلسهٔ تازه')+'</span></div>':'')+
    '<div class="top-actions">'+button('search','جست‌وجو',{glyph:'search',kind:'quiet',attrs:'aria-keyshortcuts="Control+k Meta+k"'})+
    (atHome?button('intake','جلسهٔ تازه',{glyph:'plus',kind:'primary'}):'')+'</div></header>';
}
function rows(list=library){
  if(!list.length)return '<p class="empty">جلسه‌ای با این عبارت پیدا نشد.</p>';
  return list.map(item=>'<button class="archive-row" data-act="meeting" data-value="'+escape(item.id)+'"><span class="row-main"><strong>'+escape(item.title)+'</strong><small>'+escape(item.team)+'</small></span><span class="row-date">'+escape(item.date)+'</span><span class="row-time">'+(item.id==='library'?'<span class="state-dot"></span>':'')+clock(item.duration)+'</span>'+icon('open')+'</button>').join('');
}
function wave(dense=false, levels=null){
  const count=dense?152:126;
  return '<span class="wave-bars" aria-hidden="true">'+Array.from({length:count},(_,i)=>{
    if(levels)return '<i style="--amp:'+levels[Math.floor(i*levels.length/count)]+'%"></i>';
    const span=Math.sin(i*1.77)**2, gap=(Math.cos(i*.28)+1)/2;
    return '<i style="--amp:'+Math.round(9+(35+span*57)*(.35+gap*.65))+'%"></i>';
  }).join('')+'</span>';
}
function home(){
  const first=library.find(item=>item.id==='library');
  const remaining=first.findings.filter(item=>item.status==='pending').length;
  const resume=first.finalized?'گزارش نهایی آماده است':remaining?fa(remaining)+' گزاره در انتظار بررسی':'آمادهٔ نهایی‌کردن';
  if(concept==='narrative') return '<main tabindex="-1" class="home narrative-home"><section class="entrance"><div class="hero-copy"><span class="eyebrow">دفتر جلسه‌ها</span><h1>جلسه‌ها<span>.</span></h1><p>صدا، متن و تصمیم‌های جلسه در یک روایت پیوسته.</p>'+button('meeting','ادامهٔ مرور',{glyph:'open',kind:'primary',value:first.id})+'<small>'+escape(first.title)+'</small></div><figure class="cover"><img src="'+first.image+'" alt="پلکان و نور در فضای کتابخانه"><figcaption><span>جلسهٔ اخیر</span><b>'+escape(first.team)+'</b></figcaption></figure></section><section class="archive"><header><h2>جلسه‌های اخیر</h2>'+button('search','پیدا کردن جلسه',{glyph:'search',kind:'quiet'})+'</header><div>'+rows()+'</div></section></main>';
  if(concept==='listening') return '<main tabindex="-1" class="home listening-home"><div class="listening-heading"><div><span class="eyebrow">آرشیو شنیداری</span><h1>صدای جلسه‌ها</h1></div><p>از یک جمله در متن، دوباره به همان لحظه برگردید.</p></div><section class="listen-feature"><div class="feature-content"><div><span class="eyebrow">ادامهٔ شنیدن</span><h2>'+escape(first.title)+'</h2><p>'+escape(first.date)+' <span class="bullet">·</span> '+fa(first.people.length)+' گویندهٔ نمونه</p></div>'+button('meeting','باز کردن جلسه',{glyph:'play',kind:'primary',value:first.id})+'</div><div class="feature-wave" dir="ltr">'+wave(true)+'<div class="wave-ends">'+clock(0)+clock(first.duration)+'</div></div></section><section class="archive"><header><h2>ضبط‌های اخیر</h2></header>'+rows()+'</section></main>';
  return '<main tabindex="-1" class="home review-home"><div class="index-head"><section><span class="eyebrow">فهرست جلسه‌ها</span><h1>جلسه‌ای پیدا کنید</h1><div class="index-input">'+icon('search')+'<input id="index-query" aria-label="جست‌وجوی عنوان و متن جلسه" placeholder="نام جلسه، گوینده یا بخشی از متن"><kbd>Ctrl K</kbd></div></section><button class="resume-file" data-act="meeting" data-value="library"><small>'+(first.finalized?'دیدن گزارش':'ادامهٔ بازبینی')+'</small><strong>'+escape(first.title)+'</strong><span>'+resume+' '+icon('open')+'</span></button></div><section class="archive"><header><h2>جلسه‌های ثبت‌شده</h2><span class="muted">تاریخ جلسه</span></header><div id="index-results">'+rows()+'</div></section></main>';
}
function nav(currentView){
  const sections=[['recap','مرور جلسه'],['transcript','متن و صدا'],['review','بازبینی گزاره‌ها'],['report','گزارش']];
  return '<nav class="section-nav" aria-label="بخش‌های جلسه">'+sections.map(([key,label])=>button('view',label,{value:key,kind:key===currentView?'selected':'quiet',attrs:key===currentView?'aria-current="page"':''})).join('')+'</nav>';
}
function documentTitle(kicker='مرور جلسه'){
  return '<header class="doc-heading"><span class="eyebrow">'+kicker+'</span><h1>'+escape(meeting.title)+'</h1><div class="doc-meta"><span>'+escape(meeting.date)+'</span><span>'+clock(meeting.duration)+'</span><span>'+escape(meeting.team)+'</span></div></header>';
}
function player(large=false){
  const playing=!audio.paused;
  const waveform=meeting.local?wave(large,meeting.audioShape??[4]):wave(large);
  return '<section class="player '+(large?'large-player':'')+'" aria-label="پخش صدا"><div class="player-line"><div class="player-controls">'+button('play','',{glyph:playing?'pause':'play',kind:'transport',attrs:'id="play-toggle" aria-label="'+(playing?'مکث':'پخش')+'" aria-keyshortcuts="Space"'})+compact('skip','۱۰ ثانیه عقب','back','-10')+compact('skip','۱۰ ثانیه جلو','open','10')+'</div><div class="track" dir="ltr">'+waveform+'<span class="playhead"></span><input id="scrub" aria-label="موقعیت پخش" type="range" min="0" max="'+Math.max(1,meeting.duration)+'" step=".1" value="'+current+'"></div><div class="player-time" dir="ltr"><bdi id="elapsed" class="clock">'+fa(time(current))+'</bdi><span> / </span>'+clock(meeting.duration)+'</div></div><div class="player-caption"><span>'+(meeting.local?'صدای محلی':'صوت راهنما · نمایشی')+'</span>'+button('speed',fa(audio.playbackRate)+'×',{kind:'quiet speed',attrs:'aria-label="سرعت پخش"'})+'</div></section>';
}
function factsList(items,withStatus=false){
  return '<div class="facts">'+items.map(item=>'<article class="fact"><div class="fact-copy"><div class="fact-kind">'+escape(item.kind)+(withStatus?' <span>· '+statusNames[item.status]+' · '+origin(item)+'</span>':'')+'</div><p>'+escape(item.text)+'</p>'+qualifiers(item)+'</div><div class="fact-tools">'+item.refs.map(id=>button('evidence',fa(time(source(id).start)),{value:id,glyph:'tick',kind:'citation',attrs:'aria-label="شاهد در '+fa(time(source(id).start))+'"'})).join('')+'</div></article>'+(concept==='narrative'&&item.refs.includes(evidence)?evidenceBlock(source(evidence),true):'')).join('')+'</div>';
}
function qualifiers(item){
  const values=[];
  if(item.condition)values.push(['شرط اجرا',item.condition]);
  if(item.kind==='اقدام')values.push(['مسئول',item.owner||'نامشخص'],['موعد',item.deadline||'تعیین نشده']);
  return values.length?'<dl class="qualifiers">'+values.map(([key,value])=>'<div><dt>'+key+'</dt><dd>'+escape(value)+'</dd></div>').join('')+'</dl>':'';
}
function recap(){
  return documentTitle()+'<section class="recap-body"><h2>خلاصهٔ مدیریتی</h2><p class="lead">'+escape(meeting.recap)+'</p></section>'+
    '<section class="recap-findings"><header><h2>نتیجه‌ها و پیگیری‌ها</h2>'+button('view',pending().length?'بازبینی '+fa(pending().length)+' گزاره':'دیدن گزارش',{value:pending().length?'review':'report',glyph:'open',kind:'quiet'})+'</header>'+factsList(accepted())+'</section>';
}
function evidenceBlock(segment,inline=false){
  return '<div class="evidence-block '+(inline?'inline-evidence':'')+'"><div class="evidence-meta"><span>'+initials(segment.speaker)+escape(meeting.people[segment.speaker].name)+'</span>'+clock(segment.start)+'<span class="muted">متن جلسهٔ نمونه</span></div><blockquote>«'+escape(segment.text)+'»</blockquote><div class="actions">'+button('cue','پخش این بخش',{value:segment.id,glyph:'play',kind:'quiet'})+(inline?button('evidence-close','بستن شاهد',{kind:'quiet'}):'')+'</div></div>';
}
function transcript(){
  const filtered=meeting.segments.filter(line=>speaker<0||line.speaker===speaker);
  const firstInTopic=new Map();
  for(const line of meeting.segments)if(!firstInTopic.has(line.topic))firstInTopic.set(line.topic,line);
  const chapters=[...firstInTopic.values()];
  const chapterNav='<nav class="chapter-nav" aria-label="موضوع‌های گفت‌وگو">'+chapters.map(line=>'<button class="btn quiet" data-act="chapter" data-value="'+line.id+'">'+clock(line.start)+'<span>'+escape(line.topic)+'</span></button>').join('')+'</nav>';
  return (concept==='listening'?'<header class="audio-title"><div><span class="eyebrow">متن و صدا</span><h1>'+escape(meeting.title)+'</h1></div>'+button('view','خواندن خلاصه',{value:'recap',glyph:'open',kind:'quiet'})+'</header><div class="audio-stage">'+player(true)+chapterNav+'</div>':documentTitle('متن و صدا')+player())+
    '<section class="transcript"><div class="transcript-head"><h2>گفت‌وگو</h2><div class="speakers"><span class="muted">گویندگان نمایشی</span>'+button('speaker','همه',{value:'-1',kind:speaker<0?'chosen':'quiet',attrs:'aria-pressed="'+(speaker<0)+'"'})+meeting.people.map((person,i)=>'<button data-act="speaker" data-value="'+i+'" class="btn '+(speaker===i?'chosen':'quiet')+'" aria-pressed="'+(speaker===i)+'">'+initials(i)+escape(person.name)+'</button>').join('')+'</div></div>'+
    filtered.map(line=>'<article class="transcript-line" data-segment="'+line.id+'"><div class="line-identity">'+initials(line.speaker)+'<span>'+escape(meeting.people[line.speaker].name)+'</span></div><p>'+escape(line.text)+'</p>'+button('cue',fa(time(line.start)),{glyph:'play',value:line.id,kind:'citation'})+'</article>').join('')+
    '</section>';
}
function review(){
  const items=meeting.findings, active=items[queue];
  if(concept!=='review') return documentTitle('بازبینی گزاره‌ها')+'<div class="review-intro"><p>'+fa(pending().length)+' گزاره برای بررسی مانده است.</p>'+button('view','خواندن گزارش',{value:'report',glyph:'open',kind:'quiet'})+'</div>'+
    ['pending','accepted','rejected'].flatMap(status=>items.filter(item=>item.status===status)).map(item=>'<section class="review-list-row">'+factsList([item],true)+reviewButtons(item)+'</section>').join('');
  const segment=source(active.refs[0]);
  return '<div class="review-flow"><header class="review-top"><div><span class="eyebrow">بازبینی گزاره‌ها</span><h1>'+escape(meeting.title)+'</h1></div><div class="queue-navigation">'+compact('queue','گزارهٔ قبلی','back','-1')+'<bdi>'+fa(queue+1)+' / '+fa(items.length)+'</bdi>'+compact('queue','گزارهٔ بعدی','open','1')+'</div></header><div class="review-meter" aria-label="پیشرفت بازبینی"><span style="width:'+((items.length-pending().length)/items.length*100)+'%"></span></div>'+
    '<div class="review-pair"><section class="claim"><div class="claim-label">'+escape(active.kind)+' <span>· '+statusNames[active.status]+'</span></div>'+
    (editing===active.id?editForm(active,true):'<h2>'+escape(active.text)+'</h2>'+qualifiers(active)+'<div class="claim-origin">'+origin(active)+'</div>')+'</section>'+
    '<section class="source-paper"><header><h2>شاهد جلسه</h2>'+clock(segment.start)+'</header>'+evidenceBlock(segment)+'</section></div>'+
    '<div class="review-dock">'+(editing?'<span></span>':reviewButtons(active))+'<span class="muted">'+fa(pending().length)+' گزاره در انتظار بررسی</span></div></div>';
}
const origin=item=>item.origin==='ai'?'پیشنهاد ماشینی · نمایشی':item.origin==='edited'?'اصلاح انسانی':'ثبت انسانی';
function reviewButtons(item){
  if(meeting.finalized)return '<div class="actions"><span class="muted">در گزارش نهایی ثبت شده</span></div>';
  return '<div class="actions review-actions">'+button('accept','تأیید گزاره',{value:item.id,glyph:'check',kind:'primary',attrs:item.status==='accepted'?'disabled':''})+
    button('edit','اصلاح',{value:item.id,glyph:'edit',kind:'outline'})+
    button('reject','رد گزاره',{value:item.id,glyph:'close',kind:'quiet reject',attrs:item.status==='rejected'?'disabled':''})+'</div>';
}
function report(){
  const finalized=meeting.finalized;
  return '<article class="report-paper">'+documentTitle(finalized?'گزارش نهایی':'پیش‌نویس گزارش')+
    '<div class="report-tools">'+(finalized?button('export','دریافت گزارش',{glyph:'download',kind:'primary'}):
      pending().length?button('view','تکمیل بازبینی',{value:'review',glyph:'check',kind:'primary'}):
        button('finalize','نهایی‌کردن گزارش',{glyph:'check',kind:'primary'}))+'</div>'+
    '<p class="report-note">'+(finalized?'گزاره‌های تأییدشده و شواهد جلسه':'پیش‌نمایش گزاره‌های تأییدشده تا این مرحله')+'</p>'+
    ['تصمیم‌ها','اقدام‌ها','پرسش‌های باز'].map((heading,i)=>{
      const items=accepted().filter(item=>i===0?item.kind.startsWith('تصمیم'):i===1?item.kind==='اقدام':item.kind==='پرسش باز');
      return '<section class="report-section"><h2>'+heading+'</h2>'+(items.length?factsList(items):'<p class="muted">موردی ثبت نشده است.</p>')+'</section>';
    }).join('')+'</article>';
}
function render(){
  document.body.dataset.view=view;
  const content=view==='home'?home():view==='local'?'<main tabindex="-1" class="workspace">'+documentTitle('آشنایی با صوت')+player(true)+'<p class="lead">صدای این جلسه آمادهٔ پخش است. پردازش متن در این نمونهٔ تعاملی شبیه‌سازی می‌شود.</p>'+button('meeting','دیدن جلسهٔ نمونه',{value:'library',glyph:'open',kind:'primary'})+'</main>':
    '<main tabindex="-1" class="workspace '+view+'-view">'+
    (concept==='narrative'?'<div class="narrative-layout"><div class="written">'+({recap,transcript,review,report}[view]())+'</div><aside class="folio"><h2>در این جلسه</h2>'+nav(view)+'<div class="folio-people">'+meeting.people.map((person,i)=>'<button data-act="person-transcript" data-value="'+i+'">'+initials(i)+escape(person.name)+'</button>').join('')+'</div></aside></div>':
      '<div class="meeting-nav">'+nav(view)+'</div>'+({recap,transcript,review,report}[view]()))+
    (concept==='listening'&&view!=='transcript'?player():concept==='narrative'&&view!=='transcript'&&view!=='report'?player():concept==='review'&&view==='review'?player():'')+'</main>';
  app.innerHTML=shell()+content+'<footer class="footer"><span dir="ltr">PersianASR</span><span>نمونهٔ تعاملی آفلاین</span></footer>';
  updateClock();
}
function updateClock(){
  const elapsed=document.querySelector('#elapsed');
  if(elapsed)elapsed.textContent=fa(time(current));
  const scrub=document.querySelector('#scrub');
  if(scrub && document.activeElement!==scrub)scrub.value=current;
  document.querySelector('.track')?.style.setProperty('--at',(current/Math.max(1,meeting?.duration||1)*100)+'%');
  const active=meeting?.segments.find(line=>current>=line.start&&current<line.end);
  for(const node of document.querySelectorAll('[data-segment]'))node.classList.toggle('playing-line',node.dataset.segment===active?.id);
}
function seek(seconds,play=false){
  const value=Math.max(0,Math.min(meeting.duration,seconds));
  current=value;
  audio.currentTime=value;
  updateClock();
  if(play) audio.play().catch(()=>announce('صوت آمادهٔ پخش نیست.'));
}
function togglePlay(){
  if(audio.paused)audio.play().catch(()=>announce('صوت آمادهٔ پخش نیست.'));
  else audio.pause();
}
function updateTransport(){
  const play=document.querySelector('#play-toggle');if(!play)return;
  play.innerHTML=icon(audio.paused?'play':'pause');
  play.setAttribute('aria-label',audio.paused?'پخش':'مکث');
}
audio.addEventListener('timeupdate',()=>{current=audio.currentTime;updateClock();});
audio.addEventListener('play',updateTransport);
audio.addEventListener('pause',updateTransport);
audio.addEventListener('loadedmetadata',()=>{
  if(meeting?.local&&Number.isFinite(audio.duration)&&audio.duration>0){
    meeting.duration=audio.duration;render();
  }
});
function modal(title,body,kind=''){
  if(!dialog.open)lastFocus=document.activeElement;
  dialog.className=kind;
  dialog.innerHTML='<header class="dialog-head"><h2 id="modal-title">'+escape(title)+'</h2>'+compact('close','بستن','close')+'</header>'+body;
  dialog.setAttribute('aria-labelledby','modal-title');
  if(!dialog.open)dialog.showModal();
  const target=dialog.querySelector('[data-focus]')||dialog.querySelector('button');
  target?.focus();
}
function matching(query){
  return library.filter(item=>normal([item.title,item.team,...item.people.map(s=>s.name),...item.segments.map(s=>s.text)].join(' ')).includes(normal(query)));
}
function search(){
  modal('پیدا کردن جلسه','<label class="search-input">'+icon('search')+'<input id="query" data-focus aria-label="جست‌وجوی جلسه" placeholder="عنوان، گوینده یا عبارتی از جلسه"><kbd>Esc</kbd></label><div id="results" class="search-results">'+rows()+'</div>','search-dialog');
}
function intake(){
  modal('جلسهٔ تازه','<div class="intake"><button class="intake-choice" data-act="choose-file">'+icon('upload')+'<span><strong>وارد کردن فایل صوتی</strong><small>پخش محلی صدا در همین مرورگر</small></span>'+icon('open')+'</button><button class="intake-choice" data-act="record">'+icon('mic')+'<span><strong>ضبط با میکروفون</strong><small>با اجازهٔ مرورگر</small></span>'+icon('open')+'</button><input id="audio-file" type="file" accept="audio/*,.wav,.m4a,.mp3,.ogg,.webm" hidden><div class="intake-demo">'+button('demo-process','دیدن مراحل پردازش نمونه',{kind:'quiet',glyph:'open'})+'</div></div>');
}
function process(file=null, duration=0){
  if(jobTimer)clearInterval(jobTimer);
  if(file&&!file.type.startsWith('audio/')&&!/\.(wav|mp3|m4a|ogg|webm|flac|aac)$/i.test(file.name)){announce('یک فایل صوتی انتخاب کنید.');return;}
  const parts=['آماده‌سازی صدا','آماده‌سازی متن','آماده‌سازی مرور جلسه'];
  modal('آماده‌سازی جلسه','<section class="processing"><p class="process-name">'+escape(file?.name||meetings[0].title)+'</p><p class="muted">نمایش مرحله‌های پردازش</p><div class="progressbar" role="progressbar" aria-label="پیشرفت نمایشی" aria-valuenow="0"><span></span></div><ol>'+parts.map(title=>'<li>'+escape(title)+'</li>').join('')+'</ol><div class="actions">'+button('cancel-process','انصراف',{kind:'outline'})+'</div></section>','processing-dialog');
  let step=0;
  const update=()=>{
    step++;
    dialog.querySelector('.progressbar').setAttribute('aria-valuenow',String(Math.round(step*12.5)));
    dialog.querySelector('.progressbar span').style.width=Math.min(100,step*12.5)+'%';
    dialog.querySelectorAll('li').forEach((li,i)=>li.dataset.step=i<Math.floor((step-1)/2.65)?'done':i===Math.floor((step-1)/2.65)?'active':'later');
    if(step<8)return;
    clearInterval(jobTimer);jobTimer=0;dialog.close();
    if(!file){openMeeting('library');return;}
    const id='local-'+Date.now();
    const item={id,title:file.name.replace(/\.[^.]+$/,''),date:'همین حالا',team:'صدای محلی',duration,people:[],segments:[],findings:[],local:true,source:URL.createObjectURL(file)};
    library.unshift(item);
    openMeeting(id);
    // Keep playback independent of decoding support and memory cost.
    if(file.size<=16*1024*1024)readWave(file,item);
  };
  update();jobTimer=setInterval(update,415);
}
async function readWave(file,item){
  if(!window.AudioContext)return;
  const context=new AudioContext();
  try{
    const buffer=await context.decodeAudioData(await file.arrayBuffer());
    const samples=buffer.getChannelData(0), bins=152;
    const levels=Array.from({length:bins},(_,i)=>{
      const start=Math.floor(samples.length*i/bins), end=Math.floor(samples.length*(i+1)/bins);
      let peak=0;
      for(let index=start;index<end;index+=16)peak=Math.max(peak,Math.abs(samples[index]));
      return peak;
    });
    const max=Math.max(.02,...levels);
    item.audioShape=levels.map(level=>Math.round(4+94*Math.sqrt(level/max)));
    if(meeting===item&&view==='local'){
      const preview=document.querySelector('.track .wave-bars');
      if(preview)preview.outerHTML=wave(true,item.audioShape);
    }
  }catch{}finally{await context.close();}
}
async function record(){
  modal('ضبط جلسه','<div class="record-view"><p class="muted">در انتظار اجازهٔ میکروفون…</p><p class="new-status" role="status"></p></div>');
  try{
    const stream=await navigator.mediaDevices.getUserMedia({audio:true});
    if(!dialog.open||!dialog.querySelector('.new-status')){stream.getTracks().forEach(track=>track.stop());return;}
    recordingStream=stream; recorder=new MediaRecorder(stream);
    const started=Date.now();
    const parts=[];
    recorder.ondataavailable=event=>{if(event.data.size)parts.push(event.data);};
    recorder.onstop=()=>{
      stream.getTracks().forEach(track=>track.stop()); recordingStream=null;
      if(parts.length)process(new File(parts,'ضبط جلسه.webm',{type:recorder.mimeType||'audio/webm'}),Math.max(1,(Date.now()-started)/1000));
    };
    recorder.start();
    modal('در حال ضبط','<div class="record-view"><span class="record-light"></span><bdi class="record-time" dir="ltr">۰۰:۰۰</bdi><p class="muted">میکروفون فعال است</p>'+button('stop-record','پایان ضبط',{kind:'primary'})+'</div>');
    recordingTimer=setInterval(()=>{
      const value=dialog.querySelector('.record-time');
      if(value)value.textContent=fa(time((Date.now()-started)/1000));
    },250);
  }catch{
    if(dialog.open&&dialog.querySelector('.new-status'))modal('دسترسی به میکروفون','<div class="record-view"><p>مرورگر اجازهٔ ضبط نداد یا میکروفون در دسترس نبود.</p>'+button('intake','بازگشت به وارد کردن صدا',{kind:'outline'})+'</div>');
  }
}
function change(item,status){
  item.status=status;save();
  announce(status==='accepted'?'گزاره تأیید شد.':'گزاره از گزارش کنار گذاشته شد.');
  if(concept==='review'){const next=meeting.findings.findIndex(row=>row.status==='pending');if(next>=0)queue=next;}
  go('review',true,false);
}
function editForm(item,inline=false){
  const refs=item.refs.map(id=>source(id));
  return '<form id="edit-form" data-id="'+item.id+'"><label>متن گزاره<textarea name="text" data-focus rows="3" maxlength="400" required>'+escape(item.text)+'</textarea></label>'+
    (item.kind==='اقدام'?'<div class="field-pair"><label>مسئول<input name="owner" value="'+escape(item.owner)+'"></label><label>موعد<input name="deadline" value="'+escape(item.deadline)+'"></label></div>':'')+
    (item.condition?'<label>شرط اجرا<input name="condition" value="'+escape(item.condition)+'" required></label>':'')+
    (inline?'':'<div class="edit-source"><span class="muted">شاهد پیوست‌شده</span>'+refs.map(ref=>'<p>«'+escape(ref.text)+'»</p>').join('')+'</div>')+
    '<p id="form-error" class="form-error" role="alert"></p><div class="actions"><button type="submit" class="btn primary">ذخیرهٔ اصلاح</button>'+button(inline?'cancel-edit':'close','انصراف',{kind:'quiet'})+'</div></form>';
}
function edit(item){
  if(concept!=='review'){modal('اصلاح گزاره',editForm(item),'edit-dialog');return;}
  editing=item.id;go('review',false,false);
  document.querySelector('#edit-form textarea').focus();
}
function exportReport(){
  if(!meeting.finalized)return;
  const sections=accepted().map(item=>'- **'+item.kind+'** '+item.text+
    (item.condition?' | شرط: '+item.condition:'')+
    (item.kind==='اقدام'?' | مسئول: '+(item.owner||'نامشخص')+' | موعد: '+(item.deadline||'تعیین نشده'):'')+
    '\n'+item.refs.map(id=>{const ref=source(id); return '  > '+time(ref.start)+' · '+ref.text;}).join('\n'));
  const blob=new Blob(['# '+meeting.title+'\n\n'+meeting.date+' · نمونهٔ نمایشی\n\n'+sections.join('\n\n')],{type:'text/markdown;charset=utf-8'});
  const url=URL.createObjectURL(blob);
  const link=document.createElement('a');link.href=url;link.download='PersianASR-'+meeting.id+'.md';link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1200);announce('گزارش برای دریافت آماده شد.');
}
dialog.addEventListener('close',()=>{
  if(jobTimer){clearInterval(jobTimer);jobTimer=0;}
  if(recordingStream){
    clearInterval(recordingTimer);
    if(recorder&&recorder.state==='recording'){recorder.onstop=null;recorder.stop();}
    recordingStream.getTracks().forEach(track=>track.stop());recordingStream=null;
  }
  if(lastFocus?.isConnected)lastFocus.focus();
});
document.addEventListener('click',event=>{
  const node=event.target.closest('button[data-act]');if(!node)return;
  const act=node.dataset.act,value=node.dataset.value;
  switch(act){
    case 'home': audio.pause();go('home');break;
    case 'meeting': if(dialog.open)dialog.close();openMeeting(value);break;
    case 'view': evidence='';editing='';go(value);break;
    case 'search': search();break;
    case 'intake': intake();break;
    case 'choose-file': dialog.querySelector('#audio-file').click();break;
    case 'demo-process': process();break;
    case 'cancel-process':
    case 'close': dialog.close();break;
    case 'record': record();break;
    case 'stop-record': clearInterval(recordingTimer);recorder.stop();break;
    case 'play': togglePlay();break;
    case 'skip': seek(current+Number(value));break;
    case 'speed':{
      const rates=[1,1.25,1.5,2], rate=rates[(rates.indexOf(audio.playbackRate)+1)%rates.length];
      audio.playbackRate=rate;node.querySelector('span').textContent=fa(rate)+'×';break;
    }
    case 'speaker': speaker=Number(value);go('transcript',false,false);document.querySelector('[data-act=speaker][data-value="'+speaker+'"]')?.focus();break;
    case 'person-transcript': speaker=Number(value);go('transcript');break;
    case 'chapter': {
      speaker=-1;go('transcript',false,false);
      seek(source(value).start,true);
      document.querySelector('[data-segment="'+value+'"]')?.scrollIntoView({block:'center'});
      document.querySelector('[data-act=chapter][data-value="'+value+'"]')?.focus({preventScroll:true});
      break;
    }
    case 'cue': seek(source(value).start,true);announce('پخش از '+fa(time(source(value).start)));break;
    case 'evidence': {
      if(concept==='narrative'){
        evidence=evidence===value?'':value;go(view,false,false);document.querySelector('.inline-evidence button')?.focus();
      }else modal('شاهد جلسه',evidenceBlock(source(value))+(view==='report'?'':button('source-transcript','رفتن به متن',{value,glyph:'lines',kind:'quiet'})),'evidence-dialog');
      break;
    }
    case 'evidence-close':evidence='';go(view,true,false);break;
    case 'source-transcript': dialog.close();speaker=-1;go('transcript');seek(source(value).start);document.querySelector('[data-segment="'+value+'"]')?.scrollIntoView({block:'center'});break;
    case 'queue': editing='';queue=(queue+Number(value)+meeting.findings.length)%meeting.findings.length;go('review',true,false);break;
    case 'accept': change(find(value),'accepted');break;
    case 'reject': modal('رد گزاره','<div class="decision-dialog"><p>«'+escape(find(value).text)+'»</p><p class="muted">از گزارش کنار می‌رود و در سابقهٔ بازبینی می‌ماند.</p><div class="actions">'+button('reject-confirm','ثبت رد',{value,kind:'primary'})+button('close','انصراف',{kind:'quiet'})+'</div></div>');break;
    case 'reject-confirm':dialog.close();change(find(value),'rejected');break;
    case 'edit':edit(find(value));break;
    case 'cancel-edit': editing='';go('review',false,false);document.querySelector('[data-act=edit]')?.focus();break;
    case 'finalize':modal('نهایی‌کردن گزارش','<form id="final-form"><label class="checkbox"><input type="checkbox" required> گزاره‌های تأییدشده و شواهد را بررسی کردم.</label><div class="actions"><button type="submit" class="btn primary">ثبت گزارش نهایی</button></div></form>');break;
    case 'export':exportReport();break;
  }
});
document.addEventListener('input',event=>{
  const input=event.target;
  if(input.id==='query'||input.id==='index-query'){
    const result=document.querySelector(input.id==='query'?'#results':'#index-results');
    result.innerHTML=rows(matching(input.value));
  }
  if(input.id==='scrub')seek(Number(input.value));
});
document.addEventListener('change',event=>{
  if(event.target.id==='audio-file'&&event.target.files[0])process(event.target.files[0]);
});
document.addEventListener('submit',event=>{
  if(!['edit-form','final-form'].includes(event.target.id))return;
  event.preventDefault();
  if(event.target.id==='final-form'){
    if(!pending().length){meeting.finalized=true;save();dialog.close();go('report');}
    return;
  }
  const item=find(event.target.dataset.id), fields=new FormData(event.target);
  const quote=item.refs.map(id=>normal(source(id).text)).join(' ');
  const text=fields.get('text').trim();
  const deadline=fields.get('deadline')?.trim()??'';
  const owner=fields.get('owner')?.trim()??'';
  const condition=fields.get('condition')?.trim()??'';
  const literal=value=>!value||quote.includes(normal(value));
  if(!text||!literal(deadline)||!literal(condition)){
    event.target.querySelector('#form-error').textContent='عبارت موعد و شرط را مطابق شاهد ثبت کنید.';return;
  }
  if(owner&&normal(owner)!==normal(meeting.people[source(item.refs[0]).speaker].name)&&!literal(owner)){
    event.target.querySelector('#form-error').textContent='مسئول باید با گوینده یا متن شاهد هم‌خوان باشد.';return;
  }
  Object.assign(item,{text,owner,deadline,condition,origin:'edited',status:'pending'});
  editing='';save();if(dialog.open)dialog.close();go('review');announce('اصلاح ذخیره شد. گزاره آمادهٔ تأیید است.');
});
document.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&editing&&!dialog.open){
    document.querySelector('[data-act=cancel-edit]')?.click();
    return;
  }
  if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){
    event.preventDefault();
    if(!dialog.open)search();
    return;
  }
  const active=document.activeElement;
  if(active?.id==='query'||active?.id==='index-query'){
    if(event.key==='ArrowDown'||event.key==='Enter'){
      const first=document.querySelector(active.id==='query'?'#results button':'#index-results button');
      if(first){event.preventDefault();if(event.key==='Enter')first.click();else first.focus();}
    }
  }else if(active?.classList.contains('archive-row')&&['ArrowDown','ArrowUp','Enter'].includes(event.key)){
    event.preventDefault();
    if(event.key==='Enter')active.click();
    else (event.key==='ArrowDown'?active.nextElementSibling:active.previousElementSibling)?.focus();
  }else if(event.code==='Space'&&meeting&&!dialog.open&&active?.tagName==='MAIN'){
    event.preventDefault();togglePlay();
  }
});
render();
