'use strict';

// Garden has a continuous narrated reel. The technical meeting has six individually
// voiced excerpts on an authored meeting clock. A text-only turn has no play control.
const reading = {
  focused:false, query:'', cursor:-1, clip:null, returnPoint:null, listScroll:0,
  resume:false, follow:true, lastPlaying:-1
};

function canPlay(i) {
  return meeting.id==='garden' || Boolean(technicalClips[excerpts[i]?.voice]);
}
function selectedMedia() {
  if(meeting.id==='garden')return {url:'assets/garden.wav',duration:timing.duration,waveform:timing.waveform};
  return technicalClips[excerpts[reading.clip]?.voice];
}
function matchesTranscript(i) {
  const turn=excerpts[i];
  return (ui.speaker<0||ui.speaker===turn.who) &&
    (!reading.focused || normal([turn.text,speakerName(turn.who),turn.topic].join(' ')).includes(normal(reading.query)));
}
function matchedTurns() {
  return excerpts.map((_,i)=>i).filter(matchesTranscript);
}
function documentPoint() {
  return {...snapshot(),closed:[...ui.closed],panelScroll:panel.querySelector('.panel-scroll')?.scrollTop||0};
}
function restorePoint(point) {
  if(!point)return;
  Object.assign(ui,{open:point.open,mode:point.mode,selected:point.selected,ref:point.ref,historic:point.historic,speaker:point.speaker});
  ui.closed=new Set(point.closed);
  render();canvas.scrollTop=point.scroll;
  const scroll=panel.querySelector('.panel-scroll');
  if(scroll)scroll.scrollTop=point.panelScroll;
}
function enterReader(i=null,resume=false) {
  if(!reading.returnPoint||(!resume&&ui.mode!=='audio'))reading.returnPoint=documentPoint();
  reading.focused=true;
  if(i!==null){
    reading.cursor=i;
    if(!matchesTranscript(i)){ui.speaker=-1;reading.query='';}
  }
  reading.resume=false;closePop(false);render();
  $('#reader').focus({preventScroll:true});
  if(resume)$('#transcript-scroll').scrollTop=reading.listScroll;
  else if(i!==null)locateTurn(i);
}
function returnToDocument() {
  reading.focused=false;reading.resume=false;audio.pause();
  const point=reading.returnPoint;reading.returnPoint=null;
  restorePoint(point);
  const target=ui.open?panel.querySelector('[aria-pressed=true]'):canvas;
  target?.focus({preventScroll:true});
}
function fromReadingToDocument(i) {
  const expanded=reading.focused;
  if(expanded){
    reading.listScroll=$('#transcript-scroll').scrollTop;
    reading.focused=false;reading.resume=true;reading.cursor=i;
  }
  const linked=active().findings.filter(f=>(!active().final||f.status==='accepted')&&f.refs.includes(i));
  const f=linked.find(item=>item.id===ui.selected)||linked[0];
  if(f){
    context('evidence',{selected:f.id,ref:i,open:!mobile.matches});
    gotoFinding(f.id);
  }else{
    // A discussion-only utterance is never assigned to an unrelated finding.
    context('evidence',{ref:i,open:!mobile.matches});ui.closed.delete('topics');render();jump('#s-topics');
  }
}
function transcriptLines(expanded,indices) {
  if(!indices.length)return '<p class="transcript-empty">بخشی با این جست‌وجو پیدا نشد.</p>';
  let previousTopic='';
  return indices.map(i=>{
    const line=excerpts[i],who=line.who;
    const topic=expanded&&line.topic&&line.topic!==previousTopic?'<h3 class="chapter">'+esc(line.topic)+'</h3>':'';
    previousTopic=line.topic;
    const audioButton=canPlay(i)?btn('excerpt',stamp(timing.starts[i]),'play',i,'source-link','dir="ltr" title="پخش این عبارت"'):time(timing.starts[i]);
    const linked=active().findings.some(f=>f.refs.includes(i)&&(!active().final||f.status==='accepted'));
    const link=linked?btn('to-doc','یافتهٔ مرتبط','doc',i,'text-link'):'';
    return topic+'<section data-line="'+i+'" class="'+(expanded&&i===reading.cursor?'located':'')+'"><div class="line-meta"><span class="byline">'+avatar(who)+'<b>'+esc(speakerName(who))+'</b></span>'+audioButton+'</div><p>'+mixedText(line.text)+'</p>'+link+'</section>';
  }).join('');
}
function playerView() {
  const media=selectedMedia();
  if(!media)return '';
  return '<div class="transport">'+btn('play','','play','','play','aria-label="پخش"')+
    '<div class="wave" dir="ltr">'+media.waveform.map(n=>'<i style="height:'+Math.max(4,n)+'%"></i>').join('')+
    '<b id="needle"></b><input type="range" min="0" max="'+media.duration+'" step=".01" data-seek id="seek" aria-label="موقعیت پخش گزیده"></div></div>'+
    '<div class="player-meta"><span dir="ltr"><bdi id="elapsed">۰۰:۰۰</bdi> / '+stamp(media.duration)+'</span>'+btn('rate','۱×','','','','title="تغییر سرعت پخش"')+'</div>';
}
function speakerFilter() {
  return '<label class="speaker-filter"><span>گوینده</span><select id="filter"><option value="-1">همهٔ گویندگان</option>'+
    people.map((p,i)=>'<option value="'+i+'" '+(ui.speaker===i?'selected':'')+'>'+esc(speakerName(i))+'</option>').join('')+'</select></label>';
}
function audioView(expanded) {
  const indices=matchedTurns();
  const note=meeting.id==='garden'?'گویندگان نمایشی · گزیدهٔ بازسازی‌شده':'۶ گویندهٔ نمایشی · ۶ گزیدهٔ بازسازی‌شده';
  const lines='<div class="lines" id="transcript-lines">'+transcriptLines(expanded,indices)+'</div>';
  if(!expanded)return btn('expand-reader','خواندن رونوشت در نمای گسترده','expand','','expand-reader')+
    '<p class="panel-note">'+note+'</p>'+playerView()+speakerFilter()+lines;
  return '<article class="reader-sheet"><header class="reader-head"><div class="reader-heading"><div><span class="doc-kicker">صدا و رونوشت</span><h1>'+meetingTitle+'</h1></div></div>'+
    '<p class="reader-info">'+digits(meeting.minutes)+' دقیقه <span>·</span> '+note+'</p>'+
    '<div class="reader-controls"><label class="reader-search">'+ico('search')+'<input type="search" id="transcript-query" aria-label="جست‌وجو در رونوشت" placeholder="جست‌وجو در رونوشت…" value="'+esc(reading.query)+'"></label>'+speakerFilter()+'</div>'+
    '<div class="result-nav"><span id="result-count" aria-live="polite">'+digits(indices.length)+' بخش</span><div>'+ib('turn-prev','بخش قبلی در نتایج','forward')+ib('turn-next','بخش بعدی در نتایج','back')+'</div></div></header>'+
    '<div class="transcript-scroll" id="transcript-scroll" tabindex="0" aria-label="متن گفت‌وگو">'+lines+'</div>'+
    '<footer class="reader-foot"><div class="reader-transport" id="reader-transport">'+playerView()+'</div>'+
    (selectedMedia()?'<label class="follow"><input id="follow-audio" type="checkbox" '+(reading.follow?'checked':'')+'> دنبال‌کردن پخش</label>':'<span class="panel-note">برای شنیدن گزیده، زمانِ دارای نشان پخش را انتخاب کنید.</span>')+'</footer></article>';
}
function refreshResults() {
  const indices=matchedTurns();
  if(!indices.includes(reading.cursor))reading.cursor=indices[0]??-1;
  $('#transcript-lines').innerHTML=transcriptLines(true,indices);
  $('#result-count').textContent=digits(indices.length)+' بخش';
  $('[data-act=turn-prev]').disabled=$('[data-act=turn-next]').disabled=!indices.length;
  $('#transcript-scroll').scrollTop=0;syncAudio();
}
function locateTurn(i) {
  const row=$('#reader [data-line="'+i+'"]');
  if(!row)return;
  $('#reader .located')?.classList.remove('located');
  row.classList.add('located');reading.cursor=i;
  row.scrollIntoView({block:'nearest',behavior:'instant'});
}
function moveTurn(offset) {
  const list=matchedTurns();
  if(!list.length)return;
  locateTurn(list[(list.indexOf(reading.cursor)+offset+list.length)%list.length]);
}
function syncAudio() {
  const media=selectedMedia();
  if(!media||!$('#elapsed'))return;
  const t=audio.currentTime;
  $('#elapsed').textContent=stamp(t);$('#needle').style.left=Math.min(100,t/media.duration*100)+'%';$('#seek').value=t;
  const play=$('[data-act=play]');
  play.innerHTML=ico(audio.paused?'play':'pause');play.setAttribute('aria-label',audio.paused?'پخش':'مکث');
  $('[data-act=rate]').textContent=digits(audio.playbackRate).replace('.', '٫')+'×';
  const i=meeting.id==='garden'?timing.starts.findLastIndex(s=>s<=t):reading.clip;
  document.querySelectorAll('[data-line].current').forEach(row=>row.classList.remove('current'));
  document.querySelector('[data-line="'+i+'"]')?.classList.add('current');
  if(reading.focused&&reading.follow&&!audio.paused&&i!==reading.lastPlaying)locateTurn(i);
  reading.lastPlaying=i;
}
async function play() {
  try{await audio.play();}catch{notice('پخش گزیده در این مرورگر ممکن نشد.');}
}
function toggleAudio() {clipEnd=null;if(audio.paused)play();else audio.pause();}
function cue(i) {
  if(!canPlay(i)){enterReader(i);return;}
  if(!reading.returnPoint)reading.returnPoint=documentPoint();
  let start;
  if(meeting.id==='garden'){start=timing.starts[i];clipEnd=timing.starts[i+1]??timing.duration;}
  else {
    start=0;clipEnd=null;reading.clip=i;
    const url=new URL(selectedMedia().url,location.href).href;
    if(audio.src!==url)audio.src=url;
  }
  reading.cursor=i;
  if(reading.focused){
    const scrolled=$('#transcript-scroll').scrollTop;
    render();$('#transcript-scroll').scrollTop=scrolled;locateTurn(i);
  }else context('audio',{ref:i});
  audio.currentTime=start;play();
}

