'use strict';
const $=s=>document.querySelector(s);
const paper=$('#paper'),canvas=$('#canvas'),panel=$('#inspector'),audio=$('#audio'),popup=$('#popover');
const phone=matchMedia('(max-width:740px)'),short=matchMedia('(min-width:741px) and (max-height:800px)');
const prefKey='persianasr:studio:canvas-appearance:v1';
const defaults={theme:'saffron-dream',accent:'iris',art:null,cover:true,coverSize:null,width:'standard',type:'normal',title:true,meta:true,dark:false,image:''};
let prefs={...defaults};
try{Object.assign(prefs,JSON.parse(localStorage.getItem(prefKey)||'{}'));}catch{}
if(typeof prefs.image!=='string'||!prefs.image.startsWith('data:image/jpeg;base64,'))prefs.image='';
const recommended={'saffron-dream':'crocus','iris-garden':'geometry',sorbet:'crocus',moonlight:'water',nocturne:'geometry'};
const currentArt=()=>Object.hasOwn(covers,prefs.art)?prefs.art:'crocus';
const coverURL=()=>prefs.image||'assets/cover-'+currentArt()+'.jpg';
const effectiveCover=()=>prefs.coverSize||(short.matches?'compact':'standard');
const coverFigure=()=>prefs.cover?'<figure class="cover"><img alt="'+esc(prefs.image?'تصویر شخصی':covers[currentArt()].alt)+'" src="'+esc(coverURL())+'"></figure>':'';
const statuses={queued:'در صف رونویسی',uploading:'در حال دریافت صدا',running:'در حال رونویسی',cancelling:'در حال لغو',done:'آمادهٔ مطالعه',failed:'رونویسی ناموفق',cancelled:'لغوشده',interrupted:'متوقف‌شده'};
const terminal=new Set(['done','failed','cancelled','interrupted']);
const labels={summary:'خلاصهٔ جلسه',topics:'محورهای گفت‌وگو',decisions:'تصمیم‌ها',actions:'اقدام‌ها',questions:'پرسش‌های باز'};
const folded=new Set();
let info,activeJob=null,source=null,screenName='loading',epoch=0,timer,mediaUrl='',audioJob='',panelMode='appearance',panelOpen=!phone.matches;
let chosenFile=null,previewUrl='',submitting=false,query='',sort='new',filter='all',originScroll=0,originFold=[],readerScroll=0,readerQuery='',readerReturn=null,reading=false,follow=true;
let inputDevice='',recordingMessage='',recordingTime=0;
function notice(message){$('#notice').textContent=message;clearTimeout(notice.timer);notice.timer=setTimeout(()=>$('#notice').textContent='',4500);}
async function api(url,options={}){
  const res=await fetch(url,{...options,cache:'no-store',headers:{...options.headers,'X-PersianASR-Token':document.querySelector('meta[name=studio-token]').content}});
  if(!res.ok){
    const message={400:'اطلاعات ارسالی پذیرفته نشد.',403:'نشست معتبر نیست. صفحه را دوباره باز کنید.',404:'این مورد در دسترس نیست.',409:'منبع یا نسخه تغییر کرده است. آخرین نسخه را باز کنید.',413:'اندازهٔ فایل از ظرفیت مجاز بیشتر است.',415:'یک فایل WAV با صدای PCM انتخاب کنید.',429:'کار دیگری در حال اجراست.',503:'این قابلیت در حال حاضر در دسترس نیست.'};
    const e=new Error(message[res.status]||'پاسخ سرور محلی قابل دریافت نیست.');e.status=res.status;throw e;
  }
  return res;
}
const json=async(path,opts)=>(await api(path,opts)).json();
function download(text,name,type){const url=URL.createObjectURL(new Blob([text],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);}
function meetingLabel(j){return j.library_name||j.title||'جلسهٔ '+new Date(j.created_at).toLocaleString('fa-IR',{month:'long',day:'numeric',hour:'2-digit',minute:'2-digit'});}
function session(){
  return {job:activeJob?.id,ready:!!source?.ready,dirty:false,revision:source?.revision,title:source?.title||activeJob?.library_name,
    libraryName:activeJob?.library_name,
    simulated:!!activeJob?.result?.model?.simulated,audio:audioJob===activeJob?.id&&!!mediaUrl&&!audio.error,
    regions:source?.regions??[],regionIds:(source?.regions??[]).map(r=>r.id)};
}
const report=new CanvasReport(paper,{api,audio,session,download,jump(region,identity){
  const match=source?.regions.find(r=>r.id===region.id&&r.text===region.text);
  if(!match||activeJob?.id!==identity.job_id||activeJob.transcript?.result_id!==identity.transcript_id||source.revision!==identity.draft_revision)return false;
  showReader(match.id);return true;
}});
function applyPrefs(changes={}){
  if(Object.keys(changes).length){const next={...prefs,...changes};try{localStorage.setItem(prefKey,JSON.stringify(next));prefs=next;}catch{notice('تنظیمات ذخیره نشد. ظرفیت حافظهٔ مرورگر را بررسی کنید.');return;}}
  Object.assign(document.documentElement.dataset,{theme:prefs.theme,accent:prefs.accent,coverSize:effectiveCover(),width:prefs.width,type:prefs.type,dark:String(prefs.dark)});
  const pos=canvas.scrollTop;
  if(screenName==='document'&&!reading&&report.data&&!paper.querySelector('.inline-editor')&&!report.draft)report.render();
  else if(screenName==='library')libraryPage();
  else {
    if(paper.querySelector('.paper-body')){
      paper.querySelector(':scope > .cover')?.remove();
      paper.insertAdjacentHTML('afterbegin',coverFigure());
    }
    drawPanel();
  }
  canvas.scrollTop=pos;
}
function toolbar(){
  const doc=screenName==='document',library=screenName==='library';
  $('#toolbar').innerHTML='<div class="brandgroup">'+identity+(!library?ib('library','بازگشت به دفتر جلسه‌ها','folder'):'')+'</div><div class="crumb">'+ico(doc?'doc':'folder')+'<span>'+esc(doc?(report.report?.overview.title||source?.title||meetingLabel(activeJob)):'دفتر جلسه‌ها')+'</span></div><div class="tools">'+
    (reading?btn('return-doc','بازگشت به سند','back'):doc?ib('outline','فهرست بخش‌های سند','list')+ib('reader','صدا و رونوشت','audio')+ib('report-menu','کارهای گزارش','more')+btn('export','خروجی','export','','export','title="خروجی گزارش" aria-label="خروجی گزارش"'):library?btn('new','جلسهٔ جدید','plus','','primary'):'')+
    (!reading?ib('panel','ظاهر و ابزارها','panel','','aria-expanded="'+panelOpen+'"'):'')+'</div>';
}
function drawPanel(){
  const previousMode=panel.dataset.mode,previousScroll=panel.querySelector('.panel-scroll')?.scrollTop||0;
  const control=panel.contains(document.activeElement)?document.activeElement:null;
  panel.hidden=!panelOpen||reading;$('#dismiss-inspector').hidden=panel.hidden||!phone.matches;
  canvas.inert=reading||(phone.matches&&!panel.hidden);
  if(panel.hidden)return;
  const doc=screenName==='document';
  const tabs=doc?[['appearance','ظاهر سند','style'],['evidence','شواهد','evidence'],['people','گویندگان','people'],['audio','صدا و رونوشت','audio'],['assistant','پرسش از جلسه','assistant']]:[['appearance','ظاهر دفتر','style']];
  if(!doc)panelMode='appearance';
  panel.dataset.mode=panelMode;
  const title=tabs.find(t=>t[0]===panelMode)?.[1]||'ابزار سند';
  panel.innerHTML='<nav class="modebar">'+tabs.map(([k,t,i])=>ib('mode',t,i,k,'aria-pressed="'+(k===panelMode)+'"')).join('')+'</nav><div class="panel-scroll"><header class="inspect-title"><h2>'+title+'</h2>'+ib('panel','بستن ابزار','close')+'</header><div id="panel-body"></div></div>';
  const b=$('#panel-body');
  if(panelMode==='appearance')b.innerHTML=appearanceView(prefs);
  else if(panelMode==='people')b.innerHTML=speakerInspector();
  else if(panelMode==='audio')b.innerHTML=btn('reader','باز کردن صدا و رونوشت','expand','','expand-reader');
  else if(panelMode==='assistant')drawAssistant(b);
  else if(report.selection)report.renderEvidence(b,false);
  else b.innerHTML='<p class="panel-note">شاهد یک یافته را در سند انتخاب کنید.</p>';
  if(previousMode===panelMode)panel.querySelector('.panel-scroll').scrollTop=previousScroll;
  if(control?.dataset.act||control?.dataset.pref){
    const restored=[...panel.querySelectorAll('button,input')].find(n=>n.dataset.act===control.dataset.act&&n.dataset.val===control.dataset.val&&n.dataset.pref===control.dataset.pref);
    restored?.focus({preventScroll:true});
  }
}
function menu(title,body){if(popup.open)popup.close();popup.innerHTML='<header><strong>'+esc(title)+'</strong>'+ib('close','بستن','close')+'</header>'+body;popup.showModal();}
function safeToLeave(){
  if(submitting||report.working){notice('لطفاً تا پایان ذخیره صبر کنید.');return false;}
  const busy=report.dirty||paper.querySelector('.inline-editor')||recorder.state!=='idle'||(screenName==='intake'&&chosenFile);
  if(busy&&!confirm('از این صفحه خارج شوید؟ تغییر یا ضبط ذخیره‌نشده کنار گذاشته می‌شود.'))return false;
  return true;
}
function resetScreen(name){
  resetSpeakers();
  resetAssistant();
  clearTimeout(timer);epoch++;report.serial++;report.evidenceSerial++;report.main=null;report.selection=null;report.data=null;report.job=null;report.drafts.clear();
  if(popup.open)popup.close();audio.pause();audio.removeAttribute('src');audio.load();
  if(mediaUrl)URL.revokeObjectURL(mediaUrl);mediaUrl='';audioJob='';
  if(previewUrl)URL.revokeObjectURL(previewUrl);previewUrl='';chosenFile=null;
  if(recorder.state!=='idle')recorder.cancel();recordingMessage='';
  reading=false;readerReturn=null;readerScroll=0;readerQuery='';$('#reader').hidden=true;$('#workspace').inert=false;$('#workspace').classList.remove('behind-reader');
  source=null;activeJob=null;screenName=name;panelMode='appearance';panelOpen=!phone.matches;$('#print-sheet')?.remove();folded.clear();originFold=[];canvas.scrollTop=0;toolbar();drawPanel();return epoch;
}
async function library(){
  if(!safeToLeave())return;query='';const gen=resetScreen('library');history.replaceState(null,'','/');
  paper.innerHTML='<p role="status">در حال دریافت جلسه‌ها…</p>';
  try{const value=await json('/api/library');if(epoch!==gen)return;info=value;libraryPage();}
  catch(e){if(epoch===gen)failure(e,'library');}
}
function failure(e,retry){paper.innerHTML='<div class="paper-body home"><h1>باز کردن این بخش ممکن نشد</h1><p role="alert">'+esc(e.message)+'</p>'+btn(retry,'تلاش دوباره','forward',activeJob?.id||'')+btn('library','دفتر جلسه‌ها','folder')+'</div>';}
function libraryPage(){
  if(!info)return;
  const jobs=info.jobs.filter(j=>j.backend!=='mock'&&!j.model?.simulated);
  paper.innerHTML=coverFigure()+'<div class="paper-body home"><div class="doc-kicker">دفتر شخصی</div><h1>جلسه‌های من</h1>'+
    (!jobs.length?'<p>برای ساخت اولین صورت‌جلسه، یک فایل صوتی انتخاب کنید یا صدای جلسه را ضبط کنید. صدا و متن روی همین دستگاه ذخیره می‌شوند.</p>'+btn('new','ساخت اولین جلسه','plus','','primary'):
    '<div class="library-tools"><input id="library-query" type="search" aria-label="جست‌وجوی نام، برچسب یا متن" placeholder="جست‌وجوی نام، برچسب یا متن…" value="'+esc(query)+'"><select id="sort" aria-label="ترتیب جلسه‌ها"><option value="new">تازه‌ترین</option><option value="old">قدیمی‌ترین</option><option value="title">عنوان</option></select><select id="filter" aria-label="وضعیت جلسه"><option value="all">جلسه‌های جاری</option><option value="favorite">برگزیده‌ها</option><option value="reviewed">گزارش تأییدشده</option><option value="pending">نیازمند بازبینی</option><option value="archive">بایگانی</option><option value="done">آماده</option><option value="active">در حال پردازش</option><option value="stopped">متوقف یا ناموفق</option></select></div><div id="library-list"></div>')+
    '<footer class="doc-foot"><a href="/classic">ورود به Studio کلاسیک</a>'+btn('settings','تنظیمات ظاهر','style')+'</footer></div>';
  if(jobs.length){$('#sort').value=sort;$('#filter').value=filter;libraryRows();}
  toolbar();drawPanel();
}
async function openJob(id){
  if(!safeToLeave())return;
  const gen=resetScreen('progress');activeJob={id};history.replaceState(null,'','/#meeting='+encodeURIComponent(id));
  paper.innerHTML='<p role="status">در حال باز کردن جلسه…</p>';
  function resourceAdvice(error){
    const match=/^Insufficient (RAM|commit) before Small CPU load: (None|\d+) bytes, need (\d+)/.exec(error||'');
    if(!match)return '<p>نسخهٔ کامل ثبت نشد. برای تلاش دوباره، فایل WAV و فضای خالی دستگاه را بررسی کنید.</p>';
    const mib=n=>digits(Math.ceil(Number(n)/1048576));
    const label=match[1]==='RAM'?'حافظهٔ آزاد':'ظرفیت تعهد حافظهٔ ویندوز';
    return '<p role="alert">'+label+' برای شروع کافی نیست. مقدار لازم '+mib(match[3])+
      ' مگابایت دودویی است. '+(match[2]==='None'?'مقدار آزاد قابل اندازه‌گیری نبود.':'حداقل '+mib(match[3]-match[2])+
      ' مگابایت دودویی دیگر آزاد کنید. سپس دوباره تلاش کنید.')+'</p>';
  }
  async function poll(){
    try{
      const j=await json('/api/jobs/'+encodeURIComponent(id));if(epoch!==gen)return;
      if(j.backend==='mock'||j.result?.model?.simulated)throw Error('این رکورد نمایشی است و در دفتر اصلی باز نمی‌شود.');
      activeJob=j;
      if(j.status==='done'){await documentOpen(j,gen);return;}
      paper.innerHTML=coverFigure()+'<div class="paper-body home"><div class="doc-kicker">رونویسی محلی</div><h1>'+esc(statuses[j.status])+'</h1>'+
        (j.total_chunks?'<progress max="'+Number(j.total_chunks)+'" value="'+Number(j.completed_chunks)+'"></progress><p>'+digits(j.completed_chunks)+' از '+digits(j.total_chunks)+' بخش ذخیره شد.</p>':'')+
        (terminal.has(j.status)?resourceAdvice(j.error)+btn('retry','تلاش دوباره','forward'):btn('cancel','لغو رونویسی','close','','',' '+(j.status==='cancelling'?'disabled':'')))+
        btn('library','دفتر جلسه‌ها','folder')+'</div>';
      if(!terminal.has(j.status))timer=setTimeout(poll,950);
    }catch(e){if(epoch===gen)failure(e,'open');}
  }
  await poll();
}
async function documentOpen(j,gen){
  let draft=null,warning='';
  if(j.transcript){try{draft=await json('/api/jobs/'+j.id+'/region-draft');}catch(e){warning=e.message;}}
  if(gen!==epoch)return;
  const aligned=draft&&(draft.region_texts||draft.text===null||draft.text===j.transcript?.raw_text);
  source={ready:!!aligned,revision:draft?.revision,title:draft?.title,warning,raw:draft?.text??j.result.raw_text,
    regions:aligned?j.transcript.regions.map(r=>({...r,text:draft.region_texts?.[r.id]??r.text})):[]};
  screenName='document';toolbar();drawPanel();
  await report.open(j.id);
  if(gen===epoch)try {await loadSpeakers();} catch {if(gen===epoch)notice('خواندن وضعیت گویندگان ممکن نشد.');}
}
async function loadAudio(){
  if(mediaUrl)return true;const id=activeJob?.id,gen=epoch;if(!id)return false;
  const blob=await (await api('/api/jobs/'+id+'/audio')).blob();
  if(gen!==epoch||id!==activeJob?.id)return false;
  if(!mediaUrl){mediaUrl=URL.createObjectURL(blob);audioJob=id;audio.src=mediaUrl;}
  return true;
}
function showReader(at){
  if(report.working)return;
  if(!reading)readerReturn={scroll:canvas.scrollTop,panel:panelOpen,mode:panelMode};
  reading=true;$('#workspace').inert=true;$('#workspace').classList.add('behind-reader');$('#reader').hidden=false;
  toolbar();drawPanel();
  $('#reader').innerHTML='<article class="reader-sheet"><header class="reader-head"><div class="doc-kicker">صدا و رونوشت</div><h1>'+mixedText(source?.title||meetingLabel(activeJob))+'</h1><p class="reader-info">متن جاری · گویندگان مشخص نشده‌اند</p><input type="search" id="reader-query" aria-label="جست‌وجو در متن" placeholder="جست‌وجو در رونوشت…" value="'+esc(readerQuery)+'"></header><div id="transcript-scroll" class="transcript-scroll" tabindex="0"></div><footer class="reader-foot">'+btn('sound','بارگذاری صدای جلسه','audio')+'<span id="audio-slot"></span><label class="follow"><input id="follow" type="checkbox" '+(follow?'checked':'')+'>دنبال‌کردن پخش</label></footer></article>';
  const holder=document.createElement('div');holder.id='speaker-tools';holder.innerHTML=speakerReaderTools();
  $('#reader .reader-head').replaceChild(holder,$('#reader .reader-info'));
  readerLines();$('#transcript-scroll').scrollTop=readerScroll;
  if(mediaUrl)attachAudio();
  if(at){readerQuery='';speakerFilter='';$('#reader-query').value='';holder.innerHTML=speakerReaderTools();readerLines();$('#reader [data-region="'+CSS.escape(at)+'"]')?.scrollIntoView({block:'center'});}
  $('#reader').focus({preventScroll:true});
}
function readerLines(){
  const target=$('#transcript-scroll');if(!target)return;
  const rows=(source?.regions||[]).filter(r=>r.text.includes(readerQuery)&&speakerMatches(r));
  target.innerHTML=source?.regions.length?'<div class="lines">'+(rows.map(r=>'<section data-region="'+esc(r.id)+'"><div class="line-meta">'+
    (Number.isFinite(r.start)&&Number.isFinite(r.end)?btn('play-region',stamp(r.start),'play',r.id,'source-link','title="پخش این بخش"'): '<small>بدون زمان معتبر</small>')+
    attributionMarkup(r,true)+ib('edit-region','ویرایش متن این بخش','edit',r.id)+'</div><p>'+mixedText(r.text)+'</p>'+(!report.historical&&report.current&&report.report?.source.draft_revision===source.revision?(report.report.facts.filter(f=>f.evidence.some(e=>e.region_id===r.id)).map(f=>btn('linked',f.text,'evidence',f.id,'text-link')).join('')):'')+'</section>').join('')||'<p>بخشی پیدا نشد.</p>')+'</div>':
    '<p class="panel-note">شاهد بخش‌بندی‌شده برای این متن در دسترس نیست.</p><p>'+mixedText(source?.raw?.includes(readerQuery)?source.raw:'')+'</p>';
}
function attachAudio(){if(!reading)return;$('#audio-slot').append(audio);audio.controls=true;$('#reader [data-act=sound]').hidden=true;}
function backToDoc(){
  if(!reading)return;readerScroll=$('#transcript-scroll').scrollTop;audio.pause();audio.controls=false;document.body.append(audio);reading=false;$('#reader').hidden=true;$('#reader').replaceChildren();$('#workspace').inert=false;$('#workspace').classList.remove('behind-reader');
  if(readerReturn){panelMode=readerReturn.mode;panelOpen=readerReturn.panel;}toolbar();drawPanel();canvas.scrollTop=readerReturn?.scroll??0;
  (panelMode==='assistant'?$('#inspector [data-val=assistant]'):$('#toolbar [data-act=reader]'))?.focus({preventScroll:true});
}
audio.addEventListener('timeupdate',()=>{if(!reading)return;const t=audio.currentTime;
  const r=source.regions.find(x=>Number.isFinite(x.start)&&x.start<=t&&t<x.end);
  const old=$('#reader .current'),next=r&&$('#reader [data-region="'+CSS.escape(r.id)+'"]');
  if(old!==next){old?.classList.remove('current');if(next){next.classList.add('current');if(follow&&!audio.paused)next.scrollIntoView({block:'nearest'});}}
});

