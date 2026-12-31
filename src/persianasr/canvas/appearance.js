'use strict';
const shapes={
 assistant:'<path d="M20 11a7 7 0 0 1-7 7H8l-4 3v-6a7 7 0 0 1 6-11h3a7 7 0 0 1 7 7Z"/><path d="M8 10h8m-8 4h5"/>',
 trash:'<path d="M4 7h16M9 7V4h6v3m3 0-1 13H7L6 7m4 3v6m4-6v6"/>',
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
const identity='<span class="identity" dir="ltr"><svg class="brandmark" aria-hidden="true" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="var(--brand-plum)"/><path d="M16 25C8 23 5 17 6 11c6 0 10 5 10 14Z" fill="var(--brand-petal)"/><path d="M16 25c-2-8 0-15 7-20 1 8-1 15-7 20Z" fill="var(--brand-saffron)"/><path d="M17 25c4-8 8-11 12-10-2 6-6 10-12 10Z" fill="var(--brand-bloom)"/></svg>Persian<span>ASR</span></span>';
const presets={'saffron-dream':'رؤیای زعفران','iris-garden':'باغ زنبق',sorbet:'سوربه',moonlight:'مهتاب',nocturne:'شبانه'};
const covers={
 crocus:{name:'گل زعفران',alt:'گل‌های زعفران با گلبرگ‌های بنفش و رشته‌های سرخ روی کاغذ طلایی'},
 geometry:{name:'هشت‌پر',alt:'نقش‌های هندسی هشت‌پر و قوس‌های ترسیمی با مرکب زنبقی'},
 water:{name:'آبراه',alt:'مسیر شاخه‌شاخهٔ آب میان خطوط تراز یک چاپ دستی'}
};
const accents={iris:'زنبقی',berry:'توتی',ochre:'اُخرایی'};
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
