/* Meeting report review. All provider text is rendered as text, never HTML. */
(() => {
  class MeetingSummary {
    reportLabels(report, origin) {
      if(report.provider.simulated)return ['SIMULATED TEST — خروجی آزمایشی، خلاصهٔ هوش مصنوعی نیست'];
      const labels=[];
      if(report.review_status==='reviewed')labels.push('بازبینی انسانی ثبت‌شده توسط کاربر؛ این وضعیت، تأیید مستقل کیفیت فارسی نیست.');
      else labels.push('نیازمند بازبینی انسانی؛ پذیرش خودکار به معنی تأیید انسانی نیست.');
      if(report.synthesis_status==='edited_needs_review'||report.review_status==='edited')labels.push('نسخهٔ ویرایش‌شده؛ متن فعلی تأیید خودکار تازه‌ای ندارد.');
      if(origin==='fallback_needs_review')labels.push('منشأ گزارش: نسخهٔ محافظه‌کارانه؛ نثر پیشنهادی در اعتبارسنجی رد شد.');
      else if(origin==='evidence_composed')labels.push('گزارش استنادی خودکار؛ نثر پیشنهادی پذیرفته نشد.');
      else if(origin==='draft')labels.push('منشأ گزارش: پیش‌نویس پذیرفته‌شده در بررسی خودکار؛ تأیید انسانی نیست.');
      else if(origin==='extractive')labels.push('منشأ گزارش: خلاصهٔ استخراجی از متن منبع.');
      else labels.push('منشأ تولید در دسترس نیست؛ پذیرش خودکار نثر را فرض نکنید.');
      return labels;
    }
    diagnosticHints(warnings) {
      const text=(warnings||[]).join('\n'),hints=[];
      if(/output\/context limit|output limit|no partial report/i.test(text))hints.push('پیشنهاد نثر کامل نشد؛ خروجی ناقص پذیرفته نشده است.');
      if(/topic coverage incomplete|omitted.*coverage/i.test(text))hints.push('پوشش برخی موضوع‌های منبع کامل نبود.');
      if(/uncertainty\/condition lost|temporary.*qualifier lost/i.test(text))hints.push('تردید، شرط یا موقت بودن گفتهٔ منبع در پیشنهاد حفظ نشد.');
      if(/numbers\/alternatives omitted|extra numbers|numerical alternatives/i.test(text))hints.push('عددها یا احتمال‌های عددی منبع درست حفظ نشدند.');
      if(/unsupported causal|converted into an observed outcome|audit rejected/i.test(text))hints.push('پشتیبانی معنایی برخی ادعاها تأیید نشد.');
      if(/رم آزاد|حافظهٔ آزاد|RAM|VRAM|memory.*budget/i.test(text))hints.push('هشدار منابع ثبت شده است؛ پذیرش منابع را فرض نکنید.');
      return hints;
    }
    analysisMessage(data) {
      const stages={queued:'در صف تحلیل',releasing_asr:'آزادسازی مدل گفتار',loading_model:'بارگذاری مدل جلسه',analyzing:'تحلیل متن',extracting_facts:'استخراج تصمیم‌ها و کارها',repairing_summary:'بازبینی پیشنهاد خلاصه',synthesizing_persian:'نگارش خلاصهٔ فارسی',checking_synthesis:'اعتبارسنجی خلاصه و شواهد',saved:'گزارش ذخیره شد'};
      if(data.status==='failed'){
        const reason=/memory|VRAM|RAM|حافظه|رم آزاد/i.test(data.error||'')?'حافظهٔ کافی برای تحلیل در دسترس نبود.':'تحلیل کامل نشد.';
        return reason+' متن جلسه و نسخه‌های ذخیره‌شده حفظ شده‌اند.';
      }
      if(data.status==='cancelled')return 'تحلیل لغو شد؛ فایل جلسه و گزارش‌های ذخیره‌شده حفظ شده‌اند.';
      return (stages[data.stage]||stages[data.status]||'در حال تحلیل جلسه')+(data.batch&&data.total_batches?' · '+data.batch+'/'+data.total_batches:'');
    }
    constructor(get, api, evidence) {
      this.get=get; this.api=api; this.evidence=evidence; this.epoch=0;
      get('meeting-reload').addEventListener('click',()=>{if(this.mayDiscard())this.load(this.id,true);});
      get('meeting-generate').addEventListener('click',()=>this.generate());
      this.timers=new Map();
      get('meeting-cancel').addEventListener('click',async()=>{
        try{await this.api('/api/jobs/'+this.id+'/meeting-cancel',{method:'POST'});}
        catch(e){this.get('meeting-status').textContent=e.message;}
      });
    }
    mayDiscard() {
      return !this.reportDirty || globalThis.confirm('ویرایش گزارش هنوز روی سرور ذخیره نشده است. از این نما خارج می‌شوید؟');
    }
    async load(id,force=false) {
      if(this.id===id&&!force)return;
      if(this.timers.has(this.id))globalThis.clearTimeout?.(this.timers.get(this.id));
      this.get('analysis-error-details').hidden=true; this.id=id; this.report=null; this.reportDirty=false; this.get('meeting-generate').disabled=true; this.get('meeting-cancel').disabled=true; const epoch=++this.epoch;
      this.get('meeting-content').replaceChildren();
      this.get('meeting-status').textContent='در حال بارگذاری گزارش…';
      try {
        const data=await(await this.api('/api/jobs/'+id+'/meeting-report')).json();
        if(epoch!==this.epoch)return;
        this.get('meeting-status').textContent=data.source_changed?'متن منبع تغییر کرده است؛ بازبینی و ذخیره مسدود است.':data.generation_available===false?'تولید گزارش در این راه‌اندازی غیرفعال است. گزارش ذخیره‌شده را می‌توانید بازبینی کنید.':data.blocker;
        if(data.report && data.generation_available && !data.source_changed)this.get('meeting-status').textContent='';
        if(!data.source_changed&&['failed','cancelled'].includes(data.analysis?.status))this.get('meeting-status').textContent=this.analysisMessage(data.analysis);
        const errorBox=this.get('analysis-error-details');
        errorBox.hidden=!data.analysis?.error;
        this.get('analysis-error-text').textContent=data.analysis?.error||'';
        this.sourceRegions=data.source_regions||[];
        this.report=data.report;
        this.reportDirty=false;
        this.get('meeting-cancel').disabled=!['queued','running'].includes(data.analysis?.status);
        this.get('meeting-generate').disabled=!data.generation_available||data.report?.review_status==='reviewed'||['queued','running'].includes(data.analysis?.status);
        this.get('meeting-generate').title=data.model||'';
        this.get('meeting-generate').textContent=data.generation_available?'تولید گزارش جلسه':'تولید گزارش غیرفعال است';
        if(!data.report && data.generation_available && (!data.analysis?.status||data.analysis.status==='idle'))this.get('meeting-status').textContent='هنوز گزارشی برای این جلسه ثبت نشده است.';
        if(data.report)this.render(data.report,data.source_changed||["queued","running"].includes(data.analysis?.status),data.generation_synthesis_status);
        if(['queued','running'].includes(data.analysis?.status))this.poll(id);
      } catch(e) {if(epoch===this.epoch)this.get('meeting-status').textContent=e.message;}
    }
    async generate() {
      const id=this.id;
      if(this.reportDirty){this.get('meeting-status').textContent='پیش از تولید دوباره، ویرایش گزارش را ذخیره کنید.';return;}
      if(this.report && !globalThis.confirm('نسخهٔ تازه ساخته می‌شود؛ نسخه‌های قبلی و ویرایش‌های ذخیره‌شده حفظ می‌شوند. ادامه می‌دهید؟'))return;
      const epoch=this.epoch;
      this.get('meeting-generate').disabled=true;
      try {
        await this.api('/api/jobs/'+id+'/meeting-report',{method:'POST'});
        if(epoch!==this.epoch)return;
        this.get('meeting-content').querySelectorAll?.('textarea,button,input').forEach(e=>e.disabled=true);
        this.poll(id);
      }catch(e){if(epoch===this.epoch){await this.load(id,true);if(this.id===id)this.get('meeting-status').textContent=e.message;}}
    }
    async poll(id) {
      try {
        const data=await(await this.api('/api/jobs/'+id+'/meeting-analysis')).json();
        if(this.id!==id)return;
        this.get('meeting-cancel').disabled=!['queued','running'].includes(data.status);
        if(['queued','running'].includes(data.status)) {
          this.get('meeting-generate').disabled=true;
          this.get('meeting-cancel').disabled=false;
          this.get('meeting-status').textContent=this.analysisMessage(data);
          this.timers.set(id,setTimeout(()=>this.poll(id),1000));
        } else if(data.status==='completed')await this.load(id,true);
        else {await this.load(id,true);if(this.id===id&&['failed','cancelled'].includes(data.status))this.get('meeting-status').textContent=this.analysisMessage(data);}
      }catch(e){if(this.id===id)this.get('meeting-status').textContent=e.message;}
    }
    render(report, stale, generationStatus) {
      const root=this.get('meeting-content');
      const add=(tag,text,parent=root,cls='')=>{
        const el=document.createElement(tag);
        el.textContent=text; el.className=cls; parent.append(el); return el;
      };
      const details=(label,parent=root)=>{
        const d=add('details','',parent); add('summary',label,d); return d;
      };
      const origin=generationStatus||report.synthesis_status;
      const number=n=>n.toLocaleString('fa-IR');
      const sources=new Map(this.sourceRegions.map((r,i)=>[r.id,{region:r,index:i+1}]));
      const evidence=(refs,parent)=>{
        if(!refs?.length)return;
        const list=details('مشاهدهٔ شواهد ('+number(refs.length)+')',parent);
        for(const ref of refs){
          const item=sources.get(ref.region_id);
          const b=add('button',(item?'بخش '+number(item.index):'منبع')+' · '+ref.quote,list,'source-link');
          b.type='button'; b.disabled=stale;
          b.addEventListener('click',()=>this.evidence(ref.region_id,item?.region));
        }
      };
      const outcome=add('aside','',root,'report-outcome');
      for(const label of this.reportLabels(report,origin))add('p',label,outcome);
      if((report.warnings||[]).some(w=>/رم آزاد کمتر|حافظهٔ آزاد کمتر/.test(w)))
        add('p','حافظهٔ آزاد هنگام تحلیل از حد لازم کمتر بود. این اجرا معیار منابع را برآورده نکرد.',outcome,'warning');
      const notes=details('نتیجهٔ بررسی خودکار و مشخصات گزارش',outcome);
      for(const hint of this.diagnosticHints(report.warnings))add('p',hint,notes);
      const technical=details('جزئیات فنی',notes);
      add('p',[report.provider.provider,report.provider.model,report.provider.revision].join(' / '),technical).dir='auto';
      for(const w of [...report.warnings,...(report.limitations||[])])add('p',w,technical).dir='auto';

      const summary=add('section','',root,'report-lead');
      add('h4','خلاصهٔ مدیریتی',summary);
      add('p',report.executive_summary,summary,'summary-text');
      if(report.summary_evidence?.length){
        const cited=details('شواهد جمله‌های خلاصه',summary);
        for(const claim of report.summary_evidence){
          add('p',claim.text,cited); evidence(claim.evidence,cited);
        }
      }
      for(const [key,title,empty] of [
        ['decisions','تصمیم‌های جاری','تصمیم جاری با شواهد کافی استخراج نشد.'],
        ['action_items','کارهای پیگیری','کاری با شواهد کافی استخراج نشد.'],
        ['main_topics','موضوع‌های مطرح‌شده','موضوعی ثبت نشده است.'],
      ]){
        const section=details(title+' ('+number(report[key].length)+')');
        section.className='report-section';
        if(!report[key].length)add('p',empty,section,'muted');
        for(const claim of report[key]){
          const item=add('article','',section,'report-item');
          add('p',claim.text,item);
          if(key==='action_items')add('p','مسئول: '+(claim.responsible_person??'نامشخص')+' · موعد: '+(claim.due_date??'نامشخص'),item,'muted');
          if(claim.support==='unsupported')add('p','شاهد ثبت نشده است.',item,'warning');
          evidence(claim.evidence,item);
        }
      }
      const previous=(report.findings||[]).filter(f=>f.superseded_by?.length);
      if(previous.length){
        const history=details('تصمیم‌های جایگزین‌شده ('+number(previous.length)+')');
        for(const f of previous){add('p',f.text,history);evidence(f.evidence,history);}
      }
      if(report.findings?.length){
        const ledger=details('همهٔ یافته‌ها و گفته‌های منبع ('+number(report.findings.length)+')');
        const states={supported:'هم‌خوان با قواعد استخراج',contradicted:'دارای تعارض',insufficient_evidence:'شواهد ناکافی',requires_human_review:'نیازمند بازبینی'};
        const kinds={discussion:'گفت‌وگو',proposal:'پیشنهاد',tentative:'مشروط',decision:'تصمیم',task:'کار',completed:'انجام‌شده',uncertain:'نامطمئن',cancellation:'لغو',no_decision:'بدون تصمیم',revision:'بازنگری تصمیم'};
        for(const f of report.findings){
          const item=add('article','',ledger,'report-item');
          add('small',(kinds[f.kind]||'یافته')+' · '+(states[f.verification]||'نیازمند بازبینی')+(f.superseded_by?.length?' · جایگزین‌شده':''),item);
          add('p',f.text,item);evidence(f.evidence,item);
        }
      }

      const form=details('ویرایش و ثبت بازبینی');
      form.className='report-form';
      const body={};
      for(const key of ['revision','source_fingerprint','executive_summary','main_topics','decisions','action_items','warnings','review_status','findings','summary_evidence','synthesis_status'])body[key]=report[key];
      const label=add('label','متن خلاصهٔ مدیریتی',form);
      const editor=add('textarea','',label);
      editor.setAttribute('aria-label','ویرایش خلاصهٔ مدیریتی');editor.value=report.executive_summary;editor.dir='rtl';editor.disabled=stale;editor.maxLength=50000;
      const cacheKey='persianasr:report-edit:'+this.id;
      const markDirty=()=>{
        this.reportDirty=true;
        discard.hidden=false;
        try{
          sessionStorage.setItem(cacheKey,JSON.stringify({
            id:report.report_id,revision:report.revision,source:report.source_fingerprint,
            text:editor.value,sections:structured.value
          }));
          feedback.textContent='ویرایش در این زبانه نگه‌داری می‌شود. برای ثبت در بایگانی، نسخه را ذخیره کنید.';
        }catch{feedback.textContent='ویرایش هنوز در بایگانی ثبت نشده است؛ پیش از خروج ذخیره کنید.';}
      };
      editor.addEventListener('input',markDirty);
      const fields=['main_topics','decisions','action_items'];
      const fieldNames={main_topics:'موضوع',decisions:'تصمیم',action_items:'کار'};
      const claimEditors=details('ویرایش موضوع‌ها، تصمیم‌ها و کارها',form);
      const rows=add('div','',claimEditors);
      const advanced=details('دادهٔ ساختاریافته و ارجاع‌ها',form);
      add('p','برای تغییر موضوع‌ها، تصمیم‌ها و کارها، دادهٔ ساختاریافته را ویرایش کنید. شناسهٔ شاهد باید به نقل‌قول همان بخش اشاره کند.',advanced);
      const structured=add('textarea','',advanced);
      structured.setAttribute('aria-label','موضوع‌ها، تصمیم‌ها و کارها در قالب JSON');structured.dir='ltr';structured.disabled=stale;
      structured.value=JSON.stringify(Object.fromEntries(fields.map(key=>[key,report[key]])),null,2);
      const readSections=()=>{
        const value=JSON.parse(structured.value);
        if(!value||Object.keys(value).length!==fields.length||fields.some(key=>
          !Array.isArray(value[key])||value[key].some(c=>!c||typeof c.text!=='string')
        ))throw new Error();
        return value;
      };
      const drawFields=()=>{
        rows.replaceChildren();
        let sections;
        try{sections=readSections();}catch{add('p','ابتدا دادهٔ ساختاریافته را اصلاح کنید.',rows);return;}
        if(fields.every(key=>sections[key].length===0))add('p','موردی برای ویرایش ثبت نشده است.',rows);
        for(const key of fields)sections[key].forEach((item,i)=>{
          const group=details(fieldNames[key]+' '+number(i+1),rows);
          for(const [field,name] of [['text','متن'],...(key==='action_items'?[['responsible_person','مسئول'],['due_date','موعد']]:[])]){
            const fieldLabel=add('label',name,group);
            const input=add(field==='text'?'textarea':'input','',fieldLabel);
            input.setAttribute('aria-label',name+' '+fieldNames[key]+' '+number(i+1));
            input.value=item[field]??'';input.disabled=stale;
            if(field!=='text')input.placeholder='نامشخص';
            input.addEventListener('input',()=>{
              item[field]=field==='text'?input.value:input.value.trim()||null;
              structured.value=JSON.stringify(sections,null,2);markDirty();
            });
          }
        });
      };
      drawFields();
      structured.addEventListener('input',()=>{markDirty();drawFields();});
      const checkLabel=add('label','متن و شواهد این نسخه را شخصاً بازبینی کرده‌ام.',form,'check');
      const check=add('input','',checkLabel);check.type='checkbox';check.disabled=stale;
      check.addEventListener('change',markDirty);
      const feedback=add('p','',form,'form-feedback');feedback.setAttribute('role','status');
      const discard=add('button','کنار گذاشتن ویرایش ذخیره‌نشده',form,'secondary');
      discard.hidden=true;discard.disabled=stale;
      discard.addEventListener('click',()=>{
        if(!globalThis.confirm('ویرایش ذخیره‌نشده کنار گذاشته شود و نسخهٔ بایگانی باز شود؟'))return;
        try{sessionStorage.removeItem(cacheKey);}catch{/* Optional cache. */}
        this.load(this.id,true);
      });
      try{
        const local=JSON.parse(sessionStorage.getItem(cacheKey));
        if(local && typeof local.text==='string' && typeof local.sections==='string'){
          if(!stale && local.id===report.report_id && local.revision===report.revision && local.source===report.source_fingerprint){
            editor.value=local.text; structured.value=local.sections;drawFields();
            this.reportDirty=true;form.open=true;discard.hidden=false;
            feedback.textContent='ویرایش ذخیره‌نشدهٔ همین زبانه بازیابی شد. برای ثبت در بایگانی، نسخه را ذخیره کنید.';
          }else{
            const recovery=details('رونوشت ویرایش ذخیره‌نشدهٔ نسخهٔ پیشین',form);
            const copy=add('textarea','',recovery);
            copy.setAttribute('aria-label','رونوشت ویرایش پیشین');copy.readOnly=true;
            copy.value=local.text+'\n\n'+local.sections;
          }
        }
      }catch{/* Browser storage may be unavailable. Explicit server saves still work. */}
      const save=add('button','ذخیرهٔ نسخه',form);save.disabled=stale;
      const id=this.id,epoch=this.epoch;
      save.addEventListener('click',async()=>{
        if(save.disabled)return;
        if(!editor.value.trim()){feedback.textContent='متن خلاصه را وارد کنید.';editor.focus();return;}
        let sections;
        try{sections=readSections();}
        catch{feedback.textContent='ساختار بخش‌های گزارش معتبر نیست. تغییرها حفظ شده‌اند.';advanced.open=true;structured.focus();return;}
        if(check.checked&&!globalThis.confirm('وضعیت این نسخه به «بازبینی‌شده توسط کاربر» تغییر کند؟'))return;
        const value={...body,...sections,executive_summary:editor.value,review_status:check.checked?'reviewed':'edited'};
        const controls=form.querySelectorAll?.('button,textarea,input')||[save,editor,structured,check];
        for(const field of controls)field.disabled=true;
        feedback.textContent='در حال ذخیره…';
        try{
          await this.api('/api/jobs/'+id+'/meeting-report',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(value)});
          try{sessionStorage.removeItem(cacheKey);}catch{/* Browser storage is optional. */}
          if(epoch===this.epoch){await this.load(id,true);if(this.id===id&&this.report?.revision>report.revision)this.get('meeting-status').textContent='نسخهٔ '+number(this.report.revision)+' ذخیره شد.';}
        }catch(e){if(epoch===this.epoch){feedback.textContent=e.message;for(const field of controls)field.disabled=false;}}
      });
    }
  }
  globalThis.StudioMeetingSummary=MeetingSummary;
  if(typeof module!=='undefined')module.exports={MeetingSummary};
})();
