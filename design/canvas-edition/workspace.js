'use strict';
const $=s=>document.querySelector(s);
const paper=$('#paper'),panel=$('#inspector'),pop=$('#popover'),audio=$('#sound'),canvas=$('#canvas');
const load=(key,fallback)=>{try{return JSON.parse(localStorage.getItem('canvas-edition:'+key))??fallback;}catch{return fallback;}};
const initial={version:1,final:false,summary:meeting.summary,findings:initialFindings};
const prefsKey='saffron-iris:prefs';
const prefs={...defaultPrefs,...load(prefsKey,load('prefs',{}))};
if(!Object.hasOwn(presets,prefs.theme))prefs.theme=defaultPrefs.theme;
if(!Object.hasOwn(accents,prefs.accent))prefs.accent=defaultPrefs.accent;
function currentArt(){return Object.hasOwn(covers,prefs.art)?prefs.art:meeting.id==='technical'?'water':'crocus';}
function coverURL(){return prefs.image||'assets/cover-'+currentArt()+'.jpg';}
const bookKey=meeting.id==='garden'?'book':'book-'+meeting.id;
let book=load(bookKey,{current:structuredClone(initial),history:[]});
document.title=meetingTitle+' · PersianASR';
if(meeting.id==='garden')audio.src='assets/garden.wav';
const shortScreen=matchMedia('(max-height:800px) and (min-width:741px)');
function effectiveCover(){return prefs.coverSize||(shortScreen.matches?'compact':'standard');}
const mobile=matchMedia('(max-width:740px)');
const ui={open:!mobile.matches,mode:'appearance',selected:initialFindings[0].id,ref:null,speaker:-1,edit:'',newKind:'action',closed:new Set(),trail:[],at:0,historic:0};
let clipEnd=null,popReturn=null,outlineOrigin=null;
const active=()=>ui.historic?book.history.find(e=>e.version===ui.historic):book.current;
function notice(message){$('#notice').textContent=message;clearTimeout(notice.timer);notice.timer=setTimeout(()=>$('#notice').textContent='',2800);}
function save(key,value){try{localStorage.setItem('canvas-edition:'+key,JSON.stringify(value));return true;}catch{notice('ذخیرهٔ محلی ممکن نشد. فضای مرورگر را بررسی کنید.');return false;}}
function changeBook(update){
 if(ui.historic||book.current.final)return false;
 const next=structuredClone(book);update(next.current,next);
 if(!save(bookKey,next))return false;
 book=next;return true;
}
function changeAppearance(changes){
 const next={...prefs,...changes};if(!save(prefsKey,next))return;
 Object.assign(prefs,next);render();
}
function snapshot(){return {open:ui.open,mode:ui.mode,selected:ui.selected,ref:ui.ref,speaker:ui.speaker,historic:ui.historic,folded:[...ui.closed],scroll:canvas.scrollTop};}
function remember(){
 const entry=snapshot();
 if(JSON.stringify({...entry,scroll:0})===JSON.stringify({...ui.trail[ui.at],scroll:0}))return;
 ui.trail.splice(ui.at+1);ui.trail.push(entry);ui.at=ui.trail.length-1;
}
function context(mode,values={}){
 if(mode==='audio'&&ui.mode!=='audio'&&!reading.focused)reading.returnPoint=documentPoint();
 ui.trail[ui.at].scroll=canvas.scrollTop;Object.assign(ui,{mode,open:true},values);
 remember();render();
 const scrollArea=panel.querySelector('.panel-scroll');
 if(scrollArea)scrollArea.scrollTop=0;
}
function nav(delta){
 const i=ui.at+delta;if(i<0||i>=ui.trail.length)return;
 ui.trail[ui.at].scroll=canvas.scrollTop;ui.at=i;
 Object.assign(ui,ui.trail[i],{edit:'',closed:new Set(ui.trail[i].folded)});render();canvas.scrollTop=ui.trail[i].scroll;
}
function render(){
 const editing=ui.edit==='summary'?$('#summary-form'):$('#finding-form')?.dataset.id===ui.edit?$('#finding-form'):null;
 const draft=editing?new FormData(editing):null;
 const old=document.activeElement;
 const target=old?.matches('[data-act]')?'[data-act="'+CSS.escape(old.dataset.act)+'"][data-val="'+CSS.escape(old.dataset.val||'')+'"]':null;
 const region=old?.closest('#inspector')?panel:old?.closest('#paper')?paper:old?.closest('#toolbar')?$('#toolbar'):null;
 const s=active(),root=document.documentElement;
 Object.assign(root.dataset,{theme:prefs.theme,accent:prefs.accent,coverSize:effectiveCover(),type:prefs.type,width:prefs.width,dark:String(prefs.dark)});
 $('#toolbar').innerHTML=toolbarView(ui);
 paper.innerHTML=(ui.historic?'<div class="history-note">نسخهٔ بایگانی‌شده '+digits(ui.historic)+' '+btn('current','بازگشت به نسخهٔ جاری','forward')+'</div>':'')+paperView(s,prefs,ui);
 if(draft){
   const form=$('#'+editing.id);
   if(form&&form.dataset.kind===editing.dataset.kind){
     for(const [name,value] of draft){
       const field=form.elements.namedItem(name);
       if(field)field.value=value;
     }
   }
 }
 const reader=$('#reader');
 reader.hidden=!reading.focused;
 $('#workspace').inert=reading.focused;
 $('#workspace').classList.toggle('behind-reader',reading.focused);
 panel.hidden=!ui.open||reading.focused;
 panel.innerHTML=panel.hidden?'':contextView(s,prefs,ui);
 reader.innerHTML=reading.focused?audioView(true):'';
 $('#dismiss-inspector').hidden=!mobile.matches||panel.hidden;

 canvas.inert=mobile.matches&&ui.open;
 if(region&&target&&(!panel.hidden||region!==panel))region.querySelector(target)?.focus({preventScroll:true});
 syncAudio();
}
function jump(selector){
 const el=$(selector);if(!el)return;
 el.scrollIntoView({block:'center',behavior:'instant'});el.classList.remove('jump');void el.offsetWidth;el.classList.add('jump');
}
function gotoFinding(id){
 const f=active().findings.find(x=>x.id===id);if(!f)return;
 ui.closed.delete({action:'actions',decision:'decisions',question:'questions'}[f.kind]);render();jump('#f-'+id);
}
function popup(title,html,anchor){
 if(pop.hidden)popReturn=anchor||document.activeElement;
 delete pop.dataset.outline;
 pop.innerHTML='<header><strong>'+esc(title)+'</strong>'+ib('close-pop','بستن','close')+'</header>'+html;
 pop.hidden=false;(pop.querySelector('[data-focus]')||pop.querySelector('button'))?.focus();
}
function closePop(focus=true){delete pop.dataset.outline;$('[data-act=outline]')?.setAttribute('aria-expanded','false');pop.hidden=true;pop.innerHTML='';if(focus&&popReturn?.isConnected)popReturn.focus();}
function showOutline(){
 if(!pop.hidden&&pop.dataset.outline){closePop();return;}
 const top=canvas.getBoundingClientRect().top+55;
 const current=Object.keys(sections).filter(id=>$('#s-'+id).getBoundingClientRect().top<=top).at(-1)||'summary';
 const entries=Object.entries(sections).map(([id,label])=>btn('outline-jump',label,id===current?'check':'',''+id,'menuitem',id===current?'aria-current="location"':'')).join('');
 popup('فهرست سند',entries+(outlineOrigin?btn('outline-return','بازگشت به جای قبلی','history','','menuitem'):''),$('[data-act=outline]'));
 pop.dataset.outline='true';$('[data-act=outline]').setAttribute('aria-expanded','true');
}
function jumpFromOutline(id){
 outlineOrigin=documentPoint();ui.trail[ui.at]=snapshot();closePop(false);ui.closed.delete(id);
 if(mobile.matches)ui.open=false;
 render();$('#s-'+id).scrollIntoView({block:'start'});$('#s-'+id+' .section-title').focus({preventScroll:true});
 ui.trail.splice(ui.at+1);ui.trail.push(snapshot());ui.at++;$('#toolbar').innerHTML=toolbarView(ui);
}
function showSearch(){
 popup('جست‌وجو در جلسه','<input id="query" data-focus placeholder="موضوع، گزاره یا نام گوینده…" aria-label="عبارت جست‌وجو"><div id="results"></div>');searchResults('');
}
const normal=s=>String(s).replace(/[يى]/g,'ی').replace(/ك/g,'ک').replace(/[\s‌]+/g,' ').trim();
function searchResults(q){
 const results=[...Object.entries(sections).map(([v,n])=>['jump-section',v,n,'doc']),...active().findings.map(f=>['jump-finding',f.id,f.text,'flag']),...excerpts.map((x,i)=>['ref',String(i),speakerName(x.who)+' · '+x.text,'audio'])];
 $('#results').innerHTML=results.filter(x=>normal(x[2]).includes(normal(q))).slice(0,12).map(([act,id,t,ic])=>btn(act,t,ic,id,'menuitem')).join('')||'<p class="panel-note">موردی پیدا نشد.</p>';
}
function showMenu(){popup('کارهای سند',btn('switch-fixture',meeting.id==='garden'?'جلسهٔ فنی آبیاری':'جلسهٔ باغ‌راه نارون','folder','','menuitem')+btn('history','تاریخچهٔ گزارش','history','','menuitem')+(active().final?(ui.historic?btn('current','نسخهٔ جاری','doc','','menuitem'):btn('new-version','ساخت نسخهٔ تازه','plus','','menuitem')):btn('add','افزودن اقدام','plus','action','menuitem')+btn('finalize','نهایی‌کردن گزارش','check','','menuitem'))+btn('mode','صدا و رونوشت','audio','audio','menuitem'));}
function showHistory(){
 const rows=[...book.history].reverse();
 popup('تاریخچهٔ گزارش','<p>نسخهٔ جاری '+digits(book.current.version)+' · '+(book.current.final?'نهایی':'پیش‌نویس')+'</p>'+
 (rows.length?rows.map(m=>btn('past','نسخهٔ '+digits(m.version)+' · نهایی · '+digits(m.findings.filter(x=>x.status==='accepted').length)+' یافته','history',m.version,'menuitem')).join(''):'<p class="panel-note">با نهایی‌کردن گزارش، یک نسخهٔ خواندنی در اینجا ثبت می‌شود.</p>')+
 (book.current.final&&!ui.historic?btn('new-version','ساخت نسخهٔ تازه','plus','','menuitem'):''));
}
function showFinalize(){
 if(active().final)return;
 const left=active().findings.filter(f=>f.status==='pending');
 const checks=active().findings.map(f=>btn('jump-finding',f.text+' · '+statusName[f.status],{accepted:'check',pending:'finding',rejected:'close'}[f.status],f.id,'menuitem')).join('');
 popup('نهایی‌کردن گزارش',left.length?'<p>'+digits(left.length)+' یافته در انتظار بازبینی است.</p>'+checks:'<p>'+esc(reportSummary(active()))+'</p><label class="seal-check"><input id="seal-check" type="checkbox">خلاصه و شواهد این نسخه را مرور کردم.</label>'+btn('seal','ثبت نسخهٔ نهایی','check','','primary','disabled'));
}
function startEdit(id,kind){
 if(active().final)return;
 closePop(false);ui.edit=id;ui.newKind=kind||'action';
 if(id==='summary')ui.closed.delete('summary');
 else if(id!=='new'){const f=active().findings.find(x=>x.id===id);ui.closed.delete({action:'actions',decision:'decisions',question:'questions'}[f.kind]);}
 if(mobile.matches)ui.open=false;
 render();const form=id==='summary'?'#summary-form':'#finding-form';jump(form);$(form+' textarea')?.focus({preventScroll:true});
}
function decide(id,status){
 if(!changeBook(m=>{m.findings.find(f=>f.id===id).status=status;}))return;
 ui.edit='';closePop(false);render();notice(status==='accepted'?'یافته تأیید شد.':'یافته از گزارش نهایی کنار گذاشته شد.');
}
function reportSummary(m){
 if(m.humanSummary)return m.summary;
 return m.findings.filter(f=>f.status==='accepted').map(f=>{
   const subject=f.text.replace(/[.؟]+$/,'');
   if(f.kind==='action')return subject+'؛ مسئول: '+(f.owner||'نامشخص')+'، موعد: '+(f.due||'نامشخص')+'.';
   if(f.kind==='question')return 'پرسش باز: '+subject+'؟';
   return subject+(f.condition?'، به شرط '+f.condition:'')+'.';
 }).join(' ')||'یافتهٔ تأییدشده‌ای ثبت نشده است.';
}
function exportDoc(){
 const m=active(),rows=m.findings.filter(f=>f.status==='accepted');
 const lines=['# '+meetingTitle,'نسخهٔ '+digits(m.version)+' · '+(m.final?'نهایی':'پیش‌نویس')+' · نمونهٔ نمایشی',reportSummary(m),...rows.map(f=>'## '+typeName[f.kind]+' · '+f.text+'\n'+[f.condition&&'شرط: '+f.condition,f.kind==='action'&&'مسئول: '+(f.owner||'نامشخص'),f.kind==='action'&&'موعد: '+(f.due||'نامشخص'),originName[f.origin]].filter(Boolean).join(' · ')+'\n'+f.refs.map(i=>'> '+speakerName(excerpts[i].who)+' · '+stamp(timing.starts[i])+' · '+excerpts[i].text).join('\n'))];
 const url=URL.createObjectURL(new Blob([lines.join('\n\n')],{type:'text/markdown;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=(meeting.id==='garden'?'Narvan-v':'Irrigation-v')+m.version+'.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);closePop();notice('گزارش برای دریافت آماده شد.');
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button[data-act]');
 if(!b){if(!pop.hidden&&!pop.contains(e.target))closePop(false);if(mobile.matches&&ui.open&&canvas.contains(e.target)){ui.open=false;render();}return;}
 const act=b.dataset.act,v=b.dataset.val;
 if(!pop.hidden&&!pop.contains(b)&&act!=='outline')closePop(false);
 switch(act){
 case 'back':nav(-1);break;case 'forward':nav(1);break;
 case 'panel':ui.open=!ui.open;remember();render();if(ui.open)panel.querySelector('[aria-pressed=true]')?.focus();else $('#toolbar [data-act=panel]').focus();break;
 case 'mode':closePop(false);context(v,{ref:null});break;
 case 'cover-library':popup('انتخاب جلد',Object.entries(covers).map(([key,item])=>'<button class="cover-print" data-act="art" data-val="'+key+'" aria-pressed="'+(!prefs.image&&currentArt()===key)+'"><img alt="" src="assets/cover-'+key+'.jpg"><span>'+item.name+'</span>'+(!prefs.image&&currentArt()===key?ico('check'):'')+'</button>').join('')+btn('choose','انتخاب تصویر از دستگاه…','folder','','menuitem'),b);break;
 case 'art':closePop(false);changeAppearance({art:v,image:'',cover:true});panel.querySelector('[data-act=cover-library]')?.focus({preventScroll:true});break;
 case 'accent':case 'theme':case 'coverSize':case 'width':case 'type':
   changeAppearance({[act]:v});
   panel.querySelector('[data-act="'+act+'"][data-val="'+v+'"]')?.focus({preventScroll:true});break;
 case 'choose':closePop();$('#cover-file').click();break;
 case 'fold':ui.closed.has(v)?ui.closed.delete(v):ui.closed.add(v);render();$('[data-act=fold][data-val="'+v+'"]').focus({preventScroll:true});break;
 case 'ref':closePop(false);context('evidence',{ref:+v});break;
 case 'evidence':context('evidence',{selected:v,ref:null});break;
 case 'finding':context('finding',{selected:v,ref:null});break;
 case 'rename':ui.rename=+v;render();$('#rename-form input').focus();break;
 case 'speaker':context('audio',{speaker:+v});break;
 case 'excerpt':cue(+v);break;
 case 'play':toggleAudio();break;
 case 'rate':{const rates=[1,1.25,1.5,.75];audio.playbackRate=rates[(rates.indexOf(audio.playbackRate)+1)%rates.length];break;}
 case 'to-doc':fromReadingToDocument(+v);break;
 case 'outline':showOutline();break;
 case 'outline-jump':jumpFromOutline(v);break;
 case 'outline-return':closePop(false);restorePoint(outlineOrigin);outlineOrigin=null;break;
 case 'expand-reader':enterReader(ui.ref??null);break;
 case 'resume-reading':enterReader(null,true);break;
 case 'read-line':enterReader(+v);break;
 case 'reader-return':returnToDocument();break;
 case 'turn-next':moveTurn(1);break;
 case 'turn-prev':moveTurn(-1);break;
 case 'switch-fixture':{const url=new URL(location.href);if(meeting.id==='garden')url.searchParams.set('meeting','technical');else url.searchParams.delete('meeting');location.assign(url);break;}
 case 'menu':showMenu();break;case 'history':showHistory();break;
 case 'search':showSearch();break;case 'close-pop':closePop();break;
 case 'jump-section':closePop(false);ui.closed.delete(v);if(mobile.matches)ui.open=false;render();jump('#s-'+v);break;
 case 'jump-finding':closePop(false);context('finding',{selected:v,ref:null});gotoFinding(v);break;
 case 'add':startEdit('new',v);break;case 'edit':startEdit(v);break;case 'edit-summary':startEdit('summary');break;
 case 'cancel-edit':ui.edit='';render();break;
 case 'accept':decide(v,'accepted');break;case 'reject':popup('رد پیشنهاد','<p>'+esc(active().findings.find(f=>f.id===v).text)+'</p>'+btn('confirm-reject','ثبت رد پیشنهاد','close',v,'reject'));break;
 case 'confirm-reject':decide(v,'rejected');break;
 case 'finalize':showFinalize();break;
 case 'seal':if(active().findings.some(f=>f.status==='pending'))break;if(changeBook((m,bk)=>{m.summary=reportSummary(m);m.final=true;bk.history.push(structuredClone(m));})){ui.edit='';closePop(false);render();notice('نسخهٔ نهایی ثبت شد.');}break;
 case 'new-version':{if(!book.current.final||ui.historic)break;const next=structuredClone(book);next.current.version++;next.current.final=false;if(save(bookKey,next)){book=next;closePop(false);render();notice('نسخهٔ تازه برای ویرایش آماده است.');}break;}
 case 'past':closePop(false);ui.edit='';context('appearance',{historic:+v,selected:initialFindings[0].id});canvas.scrollTop=0;break;
 case 'current':closePop(false);context('appearance',{historic:0,selected:initialFindings[0].id});break;
 case 'export':popup('خروجی سند','<p>گزارش شامل یافته‌های تأییدشده و شواهد پیوست است.</p>'+btn('download','دریافت فایل Markdown','export','','primary'));break;
 case 'download':exportDoc();break;
 }
});
document.addEventListener('submit',e=>{
 e.preventDefault();const form=e.target,d=new FormData(form);
 if(form.id==='rename-form'){
 const i=+form.dataset.person,alias=d.get('alias').trim();
 if(alias&&changeBook(m=>{m.aliases={...m.aliases,[i]:alias};})){ui.rename=null;render();notice('نام نمایشی ذخیره شد.');}return;
 }
 if(form.id==='summary-form'){const text=d.get('summary').trim();if(text&&changeBook(m=>{m.summary=text;m.humanSummary=true;})){ui.edit='';render();}return;}
 if(form.id!=='finding-form'||active().final)return;
 const id=form.dataset.id,old=active().findings.find(f=>f.id===id);
 const refs=old?.refs||[+d.get('ref')],owner=String(d.get('owner')||'').trim(),due=String(d.get('due')||'').trim(),condition=String(d.get('condition')||'').trim(),text=d.get('text').trim();
 const quote=normal(refs.map(i=>excerpts[i].text).join(' '));
 if(!text||(due&&!quote.includes(normal(due)))||(condition&&!quote.includes(normal(condition)))||(owner&&!refs.some(i=>people[excerpts[i].who].name===owner)&&!quote.includes(normal(owner)))){
 form.querySelector('.error').textContent='متن، مسئول، شرط و موعد را با عبارت شاهد تطبیق دهید.';return;}
 const f={id:old?.id||'user-'+crypto.randomUUID(),kind:form.dataset.kind,text,refs,owner,due,condition,status:'pending',origin:old?.origin==='human'||!old?'human':'edited'};
 if(!changeBook(m=>{if(old)m.findings[m.findings.findIndex(x=>x.id===id)]=f;else m.findings.push(f);}))return;
 ui.edit='';context('finding',{selected:f.id,ref:null});gotoFinding(f.id);notice('یافته برای بازبینی ذخیره شد.');
});
document.addEventListener('input',e=>{if(e.target.id==='query')searchResults(e.target.value);if(e.target.id==='transcript-query'){reading.query=e.target.value;refreshResults();}if(e.target.matches('[data-seek]')){clipEnd=null;audio.currentTime=Number(e.target.value);syncAudio();}});
document.addEventListener('change',async e=>{
 const el=e.target;
 if(el.id==='seal-check')pop.querySelector('[data-act=seal]').disabled=!el.checked;
 if(el.dataset.pref){changeAppearance({[el.dataset.pref]:el.checked});panel.querySelector('[data-pref="'+el.dataset.pref+'"]')?.focus({preventScroll:true});}
 if(el.id==='filter'){
   if(reading.focused){ui.speaker=+el.value;refreshResults();}
   else context('audio',{speaker:+el.value});
 }
 if(el.id==='follow-audio')reading.follow=el.checked;
 if(el.id==='cover-file'&&el.files[0]){
 const file=el.files[0];el.value='';
 if(!['image/jpeg','image/webp','image/png'].includes(file.type)){notice('یک تصویر JPG، PNG یا WebP انتخاب کنید.');return;}
 try{const img=await createImageBitmap(file);const c=document.createElement('canvas'),scale=Math.min(1,1400/img.width,1000/img.height);c.width=Math.max(1,img.width*scale);c.height=Math.max(1,img.height*scale);c.getContext('2d').drawImage(img,0,0,c.width,c.height);img.close();changeAppearance({image:c.toDataURL('image/jpeg',.84),cover:true});}catch{notice('خواندن تصویر ممکن نشد.');}}
});
document.addEventListener('keydown',e=>{
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();if(reading.focused)$('#transcript-query').focus();else showSearch();}
 if(e.key==='Escape'){if(!pop.hidden)closePop();else if(reading.focused)returnToDocument();else if(ui.edit){ui.edit='';render();}else if(ui.open){ui.open=false;render();$('#toolbar [data-act=panel]').focus();}}
 if(e.key==='Enter'&&e.target.id==='query')$('#results button')?.click();
 if(e.key==='ArrowDown'&&e.target.id==='query'){e.preventDefault();$('#results button')?.focus();}
});
mobile.addEventListener('change',e=>{ui.open=!e.matches;render();});
audio.addEventListener('timeupdate',()=>{if(clipEnd!==null&&audio.currentTime>=clipEnd){audio.pause();clipEnd=null;}syncAudio();});
for(const event of ['play','pause','ended','ratechange'])audio.addEventListener(event,syncAudio);
shortScreen.addEventListener('change',()=>{if(!prefs.coverSize)render();});
ui.trail=[snapshot()];render();

