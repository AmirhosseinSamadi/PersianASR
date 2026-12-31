'use strict';
let librarySerial=0, libraryDelay;
function searchLibrary(){
  const serial=++librarySerial,generation=epoch;
  clearTimeout(libraryDelay);
  libraryDelay=setTimeout(async()=>{
    try{
      const data=await json('/api/library?q='+encodeURIComponent(query));
      if(serial!==librarySerial||generation!==epoch)return;
      info=data;libraryRows();
    }catch(error){if(generation===epoch)notice(error.message);}
  },220);
}
function libraryRows(){
  const jobs=info.jobs.filter(j=>{
    if(Boolean(j.library?.archived)!==(filter==='archive'))return false;
    switch(filter){
      case 'favorite':return j.library?.favorite;
      case 'reviewed':return j.review==='reviewed';
      case 'pending':return j.status==='done'&&j.review!=='reviewed';
      case 'done':return j.status==='done';
      case 'active':return !terminal.has(j.status);
      case 'stopped':return terminal.has(j.status)&&j.status!=='done';
      default:return true;
    }
  });
  jobs.sort((a,b)=>sort==='title'?meetingLabel(a).localeCompare(meetingLabel(b),'fa'):
    (sort==='old'?1:-1)*a.created_at.localeCompare(b.created_at));
  $('#library-list').innerHTML=jobs.map(j=>{
    const meta=[new Date(j.created_at).toLocaleDateString('fa-IR'),
      Number.isFinite(j.duration_seconds)?stamp(j.duration_seconds):'',
      j.status!=='done'?statuses[j.status]:j.review==='reviewed'?'گزارش تأییدشده':
      j.review==='stale'?'متن تغییر کرده':j.review==='unavailable'?'بررسی منبع لازم است':'نیازمند بازبینی',
      ...(j.library?.tags||[])].filter(Boolean).join(' · ');
    return '<div class="book-entry"><button class="library-row" data-act="open" data-val="'+esc(j.id)+'">'+
      '<strong>'+(j.library?.favorite?'★ ':'')+mixedText(meetingLabel(j))+'</strong><small>'+mixedText(meta)+'</small></button>'+
      (j.library?ib('organize','نام، برچسب و بایگانی','more',j.id):'')+'</div>';
  }).join('')||'<p class="subtle">جلسه‌ای با این جست‌وجو پیدا نشد.</p>';
}
const documentRequest=(job,route,value)=>api('/api/jobs/'+job+'/'+route,{
  method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(value)
});
function documentForm(title,markup,submit,label='ذخیره'){
  menu(title,'<form class="publication">'+markup+'<p role="alert"></p><button class="primary" type="submit">'+label+'</button></form>');
  const form=popup.querySelector('form'),generation=epoch;
  form.onsubmit=async event=>{
    event.preventDefault();
    const button=form.querySelector('button[type=submit]');
    button.disabled=true;
    try{
      await submit(new FormData(form));
      if(generation===epoch&&form.isConnected)popup.close();
    }catch(error){form.querySelector('[role=alert]').textContent=error.message;}
    finally{button.disabled=false;}
  };
  return form;
}
async function organizeMeeting(id){
  const gen=epoch;
  const job=(screenName==='library'?info:await json('/api/library')).jobs.find(j=>j.id===id);
  if(epoch!==gen||!job?.library)return;
  const entry=job.library;
  documentForm('تنظیمات جلسه',
    '<label>نام در دفتر<input name="name" maxlength="200" value="'+esc(entry.name||job.title||'')+'"></label>'+
    '<label>برچسب‌ها با ویرگول جدا شوند<input name="tags" value="'+esc(entry.tags.join('، '))+'"></label>'+
    '<label><input name="favorite" type="checkbox" '+(entry.favorite?'checked':'')+'> برگزیده</label>'+
    '<label><input name="archived" type="checkbox" '+(entry.archived?'checked':'')+'> انتقال به بایگانی</label>',
    async data=>{
      const tags=[...new Set(data.get('tags').split(/[,،]/).map(s=>s.trim()).filter(Boolean))];
      if(tags.length>16||tags.some(s=>s.length>40))throw Error('حداکثر ۱۶ برچسب، هر یک تا ۴۰ نویسه.');
      await documentRequest(id,'library-entry',{revision:entry.revision,name:data.get('name').trim(),
        tags,favorite:data.has('favorite'),archived:data.has('archived')});
      if(gen!==epoch)return;
      if(screenName==='library')searchLibrary();
      else {
        activeJob.library_name=data.get('name').trim();
        if(!report.report&&!report.draft&&!reading)report.render();
        toolbar();
      }
      notice('تنظیمات در دفتر جلسه‌ها ذخیره شد.');
    });
}
function editRegion(id){
  if(report.historical||!source?.ready)return notice('برای ویرایش، متن جاری را باز کنید.');
  const item=source.regions.find(r=>r.id===id),job=activeJob.id,revision=source.revision;
  const gen=epoch;
  const form=documentForm('ویرایش رونوشت',
    '<label>متن این بخش<textarea name="text" rows="6" required></textarea></label>'+
    '<p class="panel-note">با ذخیرهٔ نسخهٔ تازه، گزارش و انتساب‌های پیشین به متن قبلی متصل می‌مانند.</p>',
    async data=>{
      const value=data.get('text');
      if(!value.trim()||value===item.text)return;
      const edits=Object.fromEntries(source.regions.map(r=>[r.id,r.id===id?value:r.text]));
      await documentRequest(job,'region-draft',{revision,region_texts:edits,text:Object.values(edits).join('')});
      if(epoch!==gen)return;
      await openJob(job);
      if(activeJob?.id===job&&source?.revision===revision+1){showReader(id);notice('نسخهٔ تازهٔ رونوشت ذخیره شد.');}
    });
  form.elements.text.value=item.text;
}
async function publicationMenu(){
  const job=activeJob.id,gen=epoch,version=report.report,requested=report.summaryRequested;
  const view=version?report.validateSummary(await report.summaryAPI(requested?'?summary='+requested:'?revision='+version.revision),version):null;
  if(gen!==epoch||version!==report.report||requested!==report.summaryRequested)return;
  const ready=!!view?.version?.review_of;
  const identity=version?.source;
  const fingerprint=identity?.fingerprint||report.data?.current_source_fingerprint;
  if(!fingerprint)return notice('برای خروجی، رونوشت بخش‌بندی‌شده لازم است.');
  const templates={minutes:'صورت‌جلسهٔ رسمی',executive:'خلاصهٔ مدیریتی',detailed:'گزارش تفصیلی',actions:'فهرست اقدام‌ها',evidence:'گزارش همراه شواهد',transcript:'رونوشت کامل'};
  const formats={print:'چاپ یا ذخیرهٔ PDF',docx:'سند Word',md:'Markdown',txt:'متن ساده',srt:'زیرنویس SRT',vtt:'زیرنویس WebVTT'};
  const options=values=>Object.entries(values).map(([k,v])=>'<option value="'+k+'">'+v+'</option>').join('');
  const context=version?'گزارش '+digits(version.revision)+' · متن '+digits(identity.draft_revision)+(ready?' · ترکیب '+digits(view.version.revision):''):'متن جاری · نسخهٔ '+digits(source.revision);
  const choices=ready?templates:{transcript:templates.transcript};
  if(version&&report.data.current_source_fingerprint&&fingerprint!==report.data.current_source_fingerprint){
    choices.transcript='رونوشت مبنای گزارش';
    choices.current='رونوشت جاری · نسخهٔ '+digits(source.revision);
  }
  const form=documentForm('خروجی جلسه','<p>'+esc(context)+(view?.historical?' · تاریخی':'')+'</p>'+
    (!ready?'<p class="panel-note">برای خروجی گزارش، ابتدا گزارش را نهایی و ترکیب آن را بازبینی کنید.</p>':'')+
    '<label>نوع سند<select name="template">'+options(choices)+'</select></label>'+
    '<label>قالب فایل<select name="format"></select></label>'+
    '<label><input name="times" type="checkbox"> نمایش زمان شواهد یا رونوشت</label>'+
    '<small>برای PDF، در پنجرهٔ چاپ «ذخیره به‌صورت PDF» را انتخاب کنید.</small>',
    async data=>{
      const format=data.get('format'),current=data.get('template')==='current',template=current?'transcript':data.get('template');
      const payload={format,template,timestamps:data.has('times'),report:version?.revision||0,
        summary:ready?view.version.revision:0,draft:identity?.draft_revision??source.revision,fingerprint};
      if(current)Object.assign(payload,{report:0,summary:0,draft:source.revision,fingerprint:report.data.current_source_fingerprint});
      const response=await documentRequest(job,'publication',payload);
      if(gen!==epoch||version!==report.report||requested!==report.summaryRequested)return;
      if(format==='print'){
        $('#print-sheet')?.remove();
        const frame=document.createElement('iframe');
        frame.id='print-sheet';frame.title='چاپ سند';
        frame.onload=async()=>{
          const doc=frame.contentDocument;
          await doc.fonts.ready;
          if(frame.isConnected&&epoch===gen)frame.contentWindow.print();
        };
        frame.srcdoc=await response.text();document.body.append(frame);
      }else{
        const blob=await response.blob();
        download(blob,job+'-'+template+'-r'+payload.report+'-s'+payload.summary+'-t'+payload.draft+'.'+format,blob.type);
      }
    },'دریافت خروجی');
  const update=()=>{
    const transcript=['current','transcript'].includes(form.elements.template.value);
    const available=Object.entries(formats).filter(([k])=>!['txt','srt','vtt'].includes(k)||transcript&&
      (k==='txt'||activeJob.transcript?.alignment_complete&&(!version||form.elements.template.value==='current'||view.source_state==='current')));
    form.elements.format.innerHTML=options(Object.fromEntries(available));
  };
  form.elements.template.onchange=update;update();
}
