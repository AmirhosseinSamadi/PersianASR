/* Meeting report review. All provider text is rendered as text, never HTML. */
(() => {
  class MeetingSummary {
    constructor(get, api, evidence) {
      this.get=get; this.api=api; this.evidence=evidence; this.epoch=0;
      get('meeting-reload').addEventListener('click',()=>this.load(this.id,true));
      get('meeting-generate').addEventListener('click',()=>this.generate());
      this.timers=new Map();
      get('meeting-cancel').addEventListener('click',async()=>{
        try{await this.api('/api/jobs/'+this.id+'/meeting-cancel',{method:'POST'});}
        catch(e){this.get('meeting-status').textContent=e.message;}
      });
    }
    async load(id,force=false) {
      if(this.id===id&&!force)return;
      if(this.timers.has(this.id))globalThis.clearTimeout?.(this.timers.get(this.id));
      this.id=id; const epoch=++this.epoch;
      this.get('meeting-content').replaceChildren();
      this.get('meeting-status').textContent='در حال بارگذاری گزارش…';
      try {
        const data=await(await this.api('/api/jobs/'+id+'/meeting-report')).json();
        if(epoch!==this.epoch)return;
        this.get('meeting-status').textContent=data.source_changed?'متن منبع تغییر کرده است؛ بازبینی و ذخیره مسدود است.':data.blocker;
        this.sourceRegions=data.source_regions||[];
        this.report=data.report;
        this.reportDirty=false;
        this.get('meeting-generate').disabled=!data.generation_available||data.report?.review_status==='reviewed';
        this.get('meeting-generate').textContent=data.generation_available?'تولید خلاصه با '+data.model:'تولید خلاصه (مدل تنظیم نشده)';
        if(data.report)this.render(data.report,data.source_changed||["queued","running"].includes(data.analysis?.status));
        if(['queued','running'].includes(data.analysis?.status))this.poll(id);
      } catch(e) {if(epoch===this.epoch)this.get('meeting-status').textContent=e.message;}
    }
    async generate() {
      const id=this.id;
      if(this.reportDirty){this.get('meeting-status').textContent='پیش از تولید دوباره، ویرایش گزارش را ذخیره کنید.';return;}
      if(this.report && !globalThis.confirm('نسخهٔ تازه ساخته می‌شود؛ نسخه‌های قبلی و ویرایش‌های ذخیره‌شده حفظ می‌شوند. ادامه می‌دهید؟'))return;
      try {
        await this.api('/api/jobs/'+id+'/meeting-report',{method:'POST'});
        this.get('meeting-content').querySelectorAll?.('textarea,button').forEach(e=>e.disabled=true);
        this.poll(id);
      }catch(e){this.get('meeting-status').textContent=e.message;}
    }
    async poll(id) {
      try {
        const data=await(await this.api('/api/jobs/'+id+'/meeting-analysis')).json();
        if(this.id!==id)return;
        this.get('meeting-cancel').disabled=!['queued','running'].includes(data.status);
        if(['queued','running'].includes(data.status)) {
          this.get('meeting-generate').disabled=true;
          this.get('meeting-cancel').disabled=false;
          this.get('meeting-status').textContent='در حال تحلیل جلسه · '+(data.stage||data.status)+(data.batch?' · '+data.batch+'/'+data.total_batches:'');
          this.timers.set(id,setTimeout(()=>this.poll(id),1000));
        } else if(data.status==='completed')await this.load(id,true);
        else {await this.load(id,true);this.get('meeting-status').textContent=data.error||data.status;}
      }catch(e){if(this.id===id)this.get('meeting-status').textContent=e.message;}
    }
    render(report, stale) {
      const root=this.get('meeting-content');
      const add=(tag,text)=>{const el=document.createElement(tag);el.textContent=text;root.append(el);return el;};
      add('p',report.provider.simulated?'SIMULATED TEST — خروجی آزمایشی، خلاصهٔ هوش مصنوعی نیست':'گزارش نیازمند بازبینی انسانی');
      add('p',`${report.provider.provider} / ${report.provider.model} / ${report.provider.revision} · ${report.review_status} · revision ${report.revision}`);
      add('p','ارجاع و نقل‌قول معتبر، درستی معنایی ادعا را اثبات نمی‌کند.');
      if(report.synthesis_status==='fallback_needs_review')add('p','نسخهٔ محافظه‌کارانه؛ پیشنهاد نثر نیازمند بازبینی بود.');
      const evidence=(refs,parent=root)=>{
        let more;
        refs.forEach((ref,i)=>{
          if(i===8){more=document.createElement('details');const s=document.createElement('summary');s.textContent=`${refs.length-8} شاهد دیگر`;more.append(s);parent.append(more);}
          const b=document.createElement('button');b.textContent=ref.region_id+' — '+ref.quote;b.type='button';b.disabled=stale;
          b.addEventListener('click',()=>this.evidence(ref.region_id,this.sourceRegions.find(r=>r.id===ref.region_id)));
          (i<8?parent:more).append(b);
        });
      };
      add('h4','خلاصهٔ مدیریتی');add('p',report.executive_summary);
      if(report.summary_evidence?.length){const sources=add('details','');const s=document.createElement('summary');s.textContent='شواهد جمله‌های خلاصه';sources.append(s);for(const sentence of report.summary_evidence){const p=document.createElement('p');p.textContent=sentence.text;sources.append(p);evidence(sentence.evidence,sources);}}
      for(const [key,title] of [['main_topics','موضوع‌ها'],['decisions','تصمیم‌های جاری'],['action_items','کارها']]) {
        add('h4',title);
        for(const claim of report[key]) {
          add('p',claim.text+' · '+claim.support+(key==='action_items'?` · مسئول: ${claim.responsible_person??'نامشخص'} · موعد: ${claim.due_date??'نامشخص'}`:''));
          evidence(claim.evidence);
        }
      }
      const previous=(report.findings||[]).filter(f=>f.superseded_by?.length);
      if(previous.length){add('h4','مصوبه‌های پیشین · جایگزین‌شده');for(const f of previous){add('p',f.text);evidence(f.evidence);}}
      const notes=add('details','');const notesTitle=document.createElement('summary');notesTitle.textContent='یادداشت‌ها و محدودیت‌های تحلیل';notes.append(notesTitle);
      for(const warning of [...report.warnings,...(report.limitations||[])]){const p=document.createElement('p');p.textContent=warning;notes.append(p);}
      if(report.findings?.length) {
        const ledger=add('details','');
        const title=document.createElement('summary');title.textContent='یافته‌ها و وضعیت شواهد (تأیید انسانی نیست)';ledger.append(title);
        for(const finding of report.findings) {
          const row=document.createElement('p');row.textContent=`${finding.kind} · ${finding.verification} · ${finding.text} · ${finding.reason}${finding.superseded_by?.length?' · superseded: '+finding.superseded_by.join(', '):''}`;ledger.append(row);
          for(const ref of finding.evidence) {
            const b=document.createElement('button');b.type='button';b.textContent=ref.region_id+' — '+ref.quote;b.disabled=stale;
            b.addEventListener('click',()=>this.evidence(ref.region_id,this.sourceRegions.find(r=>r.id===ref.region_id)));ledger.append(b);
          }
        }
      }
      add('p','ویرایش ساختاریافتهٔ گزارش (JSON)؛ شناسه‌ها و نسخهٔ منبع حفظ می‌شوند.');
      const editor=add('textarea','');editor.setAttribute('aria-label','ویرایش گزارش جلسه');
      const body={};for(const key of ['revision','source_fingerprint','executive_summary','main_topics','decisions','action_items','warnings','review_status','findings','summary_evidence','synthesis_status'])body[key]=report[key];
      editor.value=JSON.stringify(body,null,2);editor.dir='ltr';editor.disabled=stale;editor.addEventListener('input',()=>this.reportDirty=true);
      const save=add('button','ذخیرهٔ بازبینی');save.disabled=stale;
      const id=this.id, epoch=this.epoch;
      save.addEventListener('click',async()=>{
        try {
          const value=JSON.parse(editor.value);
          if(value.revision!==report.revision||value.source_fingerprint!==report.source_fingerprint)throw new Error('نسخه و منبع را تغییر ندهید.');
          await this.api('/api/jobs/'+id+'/meeting-report',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(value)});
          if(epoch===this.epoch)await this.load(id,true);
        }catch(e){if(epoch===this.epoch)this.get('meeting-status').textContent=e.message;}
      });
    }
  }
  globalThis.StudioMeetingSummary=MeetingSummary;
  if(typeof module!=='undefined')module.exports={MeetingSummary};
})();
