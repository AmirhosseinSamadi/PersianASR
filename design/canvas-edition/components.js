'use strict';
const shapes={
 expand:'<path d="M4 10V4h6m4 0h6v6M20 14v6h-6m-4 0H4v-6"/>',
 leaf:'<path d="M4 20c0-9 5-15 16-16-1 11-7 16-16 16Zm1-1L16 8"/>',
 back:'<path d="m14 6-6 6 6 6"/>',forward:'<path d="m10 6 6 6-6 6"/>',
 folder:'<path d="M3 7V5h7l2 3h9v12H3Z"/>',doc:'<path d="M6 3h9l4 4v14H6zM14 3v5h5M9 12h7m-7 4h6"/>',
 more:'<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
 search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
 export:'<path d="M12 15V3m-4 4 4-4 4 4M5 13v7h14v-7"/>',
 panel:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M15 4v16"/>',
 style:'<path d="m5 17 10-12 4 4L9 20H5Zm8-10 4 4"/>',
 evidence:'<path d="M9 15l6-6M7 10l-2 2a4 4 0 0 0 6 6l3-3m-4-6 3-3a4 4 0 0 1 6 6l-2 2"/>',
 people:'<circle cx="10" cy="8" r="3"/><path d="M3 19c0-7 14-7 14 0m-1-14c4 0 5 6 1 7m2 2q3 1 3 5"/>',
 audio:'<path d="M3 10v4m4-8v12m5-15v18m5-14v10m4-7v4"/>',
 finding:'<path d="M5 4h14v16H5zM8 9l2 2 4-5m-6 9h8"/>',
 close:'<path d="m6 6 12 12M18 6 6 18"/>',down:'<path d="m7 10 5 5 5-5"/>',
 check:'<path d="m4 12 5 5L20 6"/>',plus:'<path d="M12 5v14M5 12h14"/>',
 calendar:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18"/>',
 clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
 quote:'<path d="M4 15h5v-5H5q0-3 4-5m5 10h5v-5h-4q0-3 4-5"/>',
 play:'<path d="m8 5 11 7-11 7Z" fill="currentColor" stroke="none"/>',pause:'<path d="M9 5v14m6-14v14" stroke-width="3"/>',
 sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/>',
 moon:'<path d="M20 14A8 8 0 0 1 10 4a8 8 0 1 0 10 10Z"/>',
 image:'<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="9" r="1.5"/><path d="m4 18 5-5 3 3 4-6 5 6"/>',
 history:'<path d="M4 11a8 8 0 1 1 2 7M4 5v6h6m2-4v5l3 2"/>',
 edit:'<path d="m5 16 11-12 4 4L9 20H5zM14 6l4 4"/>',
 list:'<path d="M8 6h12M8 12h12M8 18h12M3 6h1m-1 6h1m-1 6h1"/>',
 flag:'<path d="M5 21V4m0 1c5-4 8 4 15 0v9c-7 4-10-4-15 0"/>',
 volume:'<path d="M3 9h4l5-4v14l-5-4H3zm12-1q4 4 0 8m3-11q7 7 0 14"/>'
};
function mixedText(value){
 const tokens=String(value??'').split(/([A-Za-z][A-Za-z0-9._/-]*|[۰-۹0-9]{1,2}:[۰-۹0-9]{2})/g);
 return tokens.map((token,i)=>i%2?'<bdi dir="ltr">'+esc(token)+'</bdi>':esc(token)).join('');
}
const ico=n=>'<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">'+shapes[n]+'</svg>';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const digits=s=>String(s).replace(/\d/g,c=>'۰۱۲۳۴۵۶۷۸۹'[+c]);
const stamp=s=>digits([Math.floor(s/60),Math.floor(s%60)].map(n=>String(n).padStart(2,'0')).join(':'));
const time=s=>'<bdi dir="ltr">'+stamp(s)+'</bdi>';
function btn(act,label,icon='',value='',cls='',attrs=''){
 return '<button type="button" class="'+cls+'" data-act="'+act+'" data-val="'+esc(value)+'" '+attrs+'>'+(icon?ico(icon):'')+(label?'<span>'+mixedText(label)+'</span>':'')+'</button>';
}
const ib=(act,label,icon,value='',extra='')=>btn(act,'',icon,value,'ib','aria-label="'+esc(label)+'" title="'+esc(label)+'" '+extra);
const speakerName=i=>active().aliases?.[i]||people[i].name;
const avatar=i=>'<span class="avatar '+people[i].tone+'" aria-hidden="true">'+people[i].initial+'</span>';
function toolbarView(u){
 const identity='<span class="identity" dir="ltr"><svg class="brandmark" aria-hidden="true" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="var(--brand-plum)"/><path d="M16 25C8 23 5 17 6 11c6 0 10 5 10 14Z" fill="var(--brand-petal)"/><path d="M16 25c-2-8 0-15 7-20 1 8-1 15-7 20Z" fill="var(--brand-saffron)"/><path d="M17 25c4-8 8-11 12-10-2 6-6 10-12 10Z" fill="var(--brand-bloom)"/></svg>Persian<span>ASR</span></span>';
 if(reading.focused)return '<div class="brandgroup">'+identity+'</div><div class="crumb">'+ico('audio')+'رونوشت جلسه</div><div class="tools">'+btn('reader-return','بازگشت به سند','back','','export')+'</div>';
 return '<div class="brandgroup">'+identity+'<i class="divider"></i>'+ib('back','نمای قبلی','back','',u.at===0?'disabled':'')+ib('forward','نمای بعدی','forward','',u.at===u.trail.length-1?'disabled':'')+'</div>'+
 '<div class="crumb" dir="rtl">'+ico('folder')+'<span>'+meeting.folder+'</span>'+ico('back')+'<strong>'+meetingTitle+'</strong></div>'+
 '<div class="tools">'+(reading.resume?ib('resume-reading','بازگشت به رونوشت','audio'):'')+ib('outline','فهرست بخش‌های سند','list','','aria-haspopup="dialog" aria-expanded="false"')+ib('search','جست‌وجو در سند (Ctrl+K)','search')+ib('menu','کارهای سند','more')+'<i class="divider"></i>'+btn('export','خروجی','export','','export','aria-label="خروجی سند" title="خروجی سند"')+ib('panel','نمایش یا بستن ابزار سند','panel','','aria-expanded="'+u.open+'"')+'</div>';
}
const section=(id,title,html,closed,controls='')=>'<section id="s-'+id+'" class="section"><header>'+btn('fold',title,'down',id,'section-title','aria-expanded="'+!closed.has(id)+'"')+controls+'</header><div class="section-content" '+(closed.has(id)?'hidden':'')+'>'+html+'</div></section>';
function statusText(f){return statusName[f.status]+' · '+originName[f.origin];}
function findingRow(f,locked){
 return '<div class="finding-row" id="f-'+esc(f.id)+'"><div class="finding-main">'+btn('finding',f.text,f.kind==='action'?'finding':f.kind==='decision'?'flag':'quote',f.id,'finding-link')+
 (f.condition?'<p class="condition">شرط اجرا · '+esc(f.condition)+'</p>':'')+
 (f.kind==='action'?'<small>'+esc(f.owner||'مسئول نامشخص')+' <span>·</span> '+esc(f.due||'موعد نامشخص')+'</small>':'')+
 '<small class="review-state" data-status="'+esc(f.status)+'">'+ico({accepted:'check',pending:'clock',rejected:'close'}[f.status])+statusText(f)+'</small></div>'+
 btn('evidence',stamp(timing.starts[f.refs[0]]),'evidence',f.id,'source-link')+'</div>';
}
function paperView(model,p,u){
 const locked=model.final, findings=model.findings;
 const add=kind=>locked?'':ib('add','افزودن '+typeName[kind],'plus',kind);
 function rows(kind){const items=findings.filter(f=>f.kind===kind&&(!locked||f.status==='accepted'));return items.map(f=>u.edit===f.id?editView(f):findingRow(f,locked)).join('') || '<p class="subtle">موردی ثبت نشده است.</p>';}
 const summaryEdit=u.edit==='summary'?'<form id="summary-form"><label>خلاصهٔ جلسه<textarea name="summary" required>'+esc(model.summary)+'</textarea></label><div class="actions"><button class="primary">ذخیره</button>'+btn('cancel-edit','انصراف')+'</div></form>':'<p class="summary-text">'+esc(model.summary).replace('حفظ درخت‌های قدیمی','<strong>حفظ درخت‌های قدیمی</strong>')+'</p>';
 const head='<div class="doc-kicker"><span class="kicker-mark"></span>'+meeting.label+'<span class="kicker-line"></span><span class="revision">'+(locked?'نسخهٔ نهایی':'پیش‌نویس بازبینی')+'</span></div>'+
 (p.title?'<h1>'+meetingTitle+'</h1>':'')+
 (p.meta?'<div class="meta"><span>'+ico('calendar')+''+meeting.date+'</span><span>'+ico('clock')+''+digits(meeting.minutes)+' دقیقه</span><button class="meta-people" data-act="mode" data-val="people"><span class="avatar-stack">'+people.map((_,i)=>avatar(i)).join('')+'</span>'+digits(people.length)+' شرکت‌کننده</button></div>':'');
 const cited=excerpts[meeting.quote];
 const quote='<blockquote>'+ico('quote')+'<div><p>«'+mixedText(cited.text)+'»</p><footer>'+esc(speakerName(cited.who))+' <span>·</span> '+people[cited.who].role+' '+btn('ref',stamp(timing.starts[meeting.quote]),'evidence',meeting.quote,'source-link')+'</footer></div></blockquote>';
 const topics='<table><thead><tr><th>موضوع</th><th>نتیجهٔ گفت‌وگو</th></tr></thead><tbody>'+meeting.topics.map(([title,note])=>'<tr><td>'+mixedText(title)+'</td><td>'+mixedText(note)+'</td></tr>').join('')+'</tbody></table>';
 return (p.cover?'<figure class="cover"><img alt="'+(p.image?'تصویر انتخاب‌شده برای روی جلد':covers[currentArt()].alt)+'" src="'+esc(coverURL())+'"></figure>':'')+
 '<div class="paper-body">'+head+
 section('summary',sections.summary,summaryEdit+quote,u.closed,locked?'':ib('edit-summary','ویرایش خلاصه','edit'))+
 section('topics',sections.topics,topics,u.closed)+
 section('decisions',sections.decisions,rows('decision'),u.closed,add('decision'))+
 section('actions',sections.actions,rows('action'),u.closed,add('action'))+
 section('questions',sections.questions,rows('question'),u.closed,add('question'))+
 (u.edit==='new'?editView(null,u.newKind):'')+
 '<footer class="doc-foot"><span>'+ico('doc')+' نسخهٔ '+digits(model.version)+'</span>'+btn('history','تاریخچهٔ سند','history')+(locked?'':btn('finalize','نهایی‌کردن گزارش','check','','primary'))+'</footer></div>';
}
function editView(f,kind='action'){
 const k=f?.kind||kind;
 const choices=excerpts.map((x,i)=>'<option value="'+i+'" '+(f?.refs.includes(i)?'selected':'')+'>'+esc(speakerName(x.who))+' · '+stamp(timing.starts[i])+' · '+esc(x.text)+'</option>').join('');
 return '<form id="finding-form" class="inline-editor" data-id="'+esc(f?.id||'new')+'" data-kind="'+k+'"><strong>'+(f?'اصلاح ':'افزودن ')+typeName[k]+'</strong><label>متن '+typeName[k]+'<textarea name="text" required maxlength="500">'+esc(f?.text)+'</textarea></label>'+
 (k==='action'?'<div class="pair"><label>مسئول<input name="owner" value="'+esc(f?.owner)+'"></label><label>موعد<input name="due" value="'+esc(f?.due)+'"></label></div>':'')+
 (f?.condition?'<label>شرط اجرا<input name="condition" required value="'+esc(f.condition)+'"></label>':'')+
 (f?'<div class="edit-quote">«'+esc(excerpts[f.refs[0]].text)+'»</div>':'<label>شاهد جلسه<select name="ref">'+choices+'</select></label>')+
 '<p class="error" role="alert"></p><div class="actions"><button class="primary">ذخیرهٔ تغییر</button>'+btn('cancel-edit','انصراف')+'</div></form>';
}
function segmented(action,current,options){
 return '<div class="seg">'+Object.entries(options).map(([v,n])=>btn(action,n,'',v,v===current?'on':'','aria-pressed="'+(v===current)+'"')).join('')+'</div>';
}
function toggle(k,title,on){return '<label class="toggle-row"><span>'+title+'</span><input type="checkbox" class="switch" data-pref="'+k+'" '+(on?'checked':'')+'></label>';}
function appearanceView(p){
 return '<div class="group"><h3>زمینهٔ بوم</h3><div class="swatches">'+Object.entries(presets).map(([k,name])=>'<button class="preset" data-act="theme" data-val="'+k+'" aria-pressed="'+(p.theme===k)+'"><span class="mini" style="background-image:url(assets/'+k+'.jpg)"></span><span>'+name+'</span></button>').join('')+'</div></div>'+
 '<div class="group"><h3>تصویر روی جلد</h3><div class="cover-option"><img src="'+esc(coverURL())+'" alt=""><div><strong>'+(p.image?'تصویر شخصی':covers[currentArt()].name)+'</strong>'+btn('cover-library','تغییر تصویر…','','','','aria-haspopup="dialog"')+'</div></div>'+toggle('cover','نمایش روی جلد',p.cover)+(p.cover?segmented('coverSize',effectiveCover(),{compact:'فشرده',standard:'معمولی',immersive:'تمام‌نما'}):'')+'</div>'+
 '<div class="group"><h3>خواندن سند</h3><label class="field-label">عرض صفحه</label>'+segmented('width',p.width,{narrow:'باریک',standard:'معمولی',wide:'عریض'})+'<label class="field-label">اندازهٔ نوشته</label>'+segmented('type',p.type,{compact:'فشرده',normal:'معمولی',reading:'درشت'})+'</div>'+
 '<div class="group short">'+toggle('title','عنوان جلسه',p.title)+toggle('meta','اطلاعات جلسه',p.meta)+'</div>'+
 '<div class="group short">'+toggle('dark','نمای تیره',p.dark)+'<div class="accent-row"><span>رنگ ابزارها</span><div role="group" aria-label="رنگ ابزارها">'+Object.entries(accents).map(([key,name])=>btn('accent','','',key,'accent-dot','aria-label="'+name+'" title="'+name+'" aria-pressed="'+(p.accent===key)+'"')).join('')+'</div></div></div>';
}
function sourceCard(i){
 const x=excerpts[i];
 return '<div class="source-card"><div class="personline">'+avatar(x.who)+'<div><strong>'+esc(speakerName(x.who))+'</strong><small>'+esc(people[x.who].role)+'</small></div></div><p>«'+mixedText(x.text)+'»</p>'+(canPlay(i)?btn('excerpt','شنیدن از '+stamp(timing.starts[i]),'play',i,'soft-button'):btn('read-line','خواندن در رونوشت','list',i,'soft-button'))+'</div>';
}
function contextView(m,p,u){
 let content='';
 const f=m.findings.find(x=>x.id===u.selected)||m.findings[0];
 if(u.mode==='appearance')content=appearanceView(p);
 if(u.mode==='evidence')content='<p class="panel-note">عبارت‌های پیوندخورده به سند</p>'+(u.ref!==null?[u.ref]:f.refs).map(sourceCard).join('')+btn('read-line','باز کردن رونوشت','audio',u.ref??f.refs[0],'text-link');
 if(u.mode==='people')content='<p class="panel-note">گویندگان و زمان‌ها در این نمونه شبیه‌سازی شده‌اند.</p>'+people.map((x,i)=>{
 const seconds=excerpts.reduce((n,s,j)=>n+(s.who===i?(timing.starts[j+1]??timing.duration)-timing.starts[j]:0),0);
 return '<div class="speaker-card"><div class="personline">'+avatar(i)+'<div><strong>'+esc(speakerName(i))+'</strong><small>'+x.role+'</small></div>'+time(seconds)+'</div><div class="speaker-bar"><i class="'+x.tone+'" style="width:'+100*seconds/timing.duration+'%"></i></div>'+(u.rename===i&&!m.final?'<form id="rename-form" data-person="'+i+'"><label>نام نمایشی<input name="alias" maxlength="50" required value="'+esc(speakerName(i))+'"></label><button class="primary">ثبت نام</button></form>':'')+btn('speaker','بخش‌های این گوینده','audio',i,'text-link')+(m.final?'':ib('rename','ویرایش نام نمایشی','edit',i))+'</div>';}).join('');
 if(u.mode==='finding')content='<div class="detail"><span class="label">'+typeName[f.kind]+'</span><h3>'+esc(f.text)+'</h3><p class="panel-note">'+statusText(f)+'</p>'+
 (f.condition?'<p>شرط اجرا · '+esc(f.condition)+'</p>':'')+(f.kind==='action'?'<p>مسئول · '+esc(f.owner||'نامشخص')+'<br>موعد · '+esc(f.due||'نامشخص')+'</p>':'')+
 (m.final?'':u.edit===f.id?'<p class="panel-note">در حال اصلاح در سند</p>':'<div class="actions">'+btn('accept','تأیید','check',f.id,'primary',f.status==='accepted'?'disabled':'')+btn('reject','رد','close',f.id,'reject',f.status==='rejected'?'disabled':'')+btn('edit','اصلاح','edit',f.id)+'</div>')+'</div><h3 class="field-label">شاهد پیوست</h3>'+f.refs.map(sourceCard).join('');
 if(u.mode==='audio')content=audioView(false);
 const icons={appearance:'style',evidence:'evidence',people:'people',finding:'finding',audio:'audio'};
 return '<nav class="modebar" aria-label="ابزارها">'+Object.keys(modeName).map(k=>ib('mode',modeName[k],icons[k],k,'aria-pressed="'+(u.mode===k)+'"')).join('')+'</nav><div class="panel-scroll"><header class="inspect-title"><h2>'+modeName[u.mode]+'</h2>'+ib('panel','بستن ابزار','close')+'</header>'+content+'</div>';
}

