'use strict';

// StudioIntelligence owns validation, historical source lookup and revision-checked writes.
// This view provides the Canvas document and uses the same editors and review transactions.
class CanvasReport extends StudioIntelligence {
  render() {
    if (screenName!=='document'||activeJob?.id!==this.job) return;
    const r=this.report;
    const historical=this.historical||Boolean(r&&!this.current);
    const reviewed=r?.quality.review.status==='reviewed';
    const alias=!historical&&!reviewed?session().libraryName:null;
    const title=r?(r.overview.title||alias||'جلسهٔ بدون عنوان'):(session().title||meetingLabel(activeJob));
    document.title=title+' · PersianASR';
    const subtitle=this.historical?'نسخهٔ تاریخی':reviewed?'گزارش بازبینی‌شده':'پیش‌نویس بازبینی';
    const duration=r?r.overview.duration_seconds:activeJob.result?.audio.duration_seconds;
    const date=r?.overview.meeting_date;
    const note=historical?'این نسخه با متن مبنای خودش نمایش داده می‌شود.':'';
    this.root.innerHTML=coverFigure()+'<div class="paper-body"><div class="doc-kicker"><span class="kicker-mark"></span>صورت‌جلسه<span class="kicker-line"></span><span class="revision">'+subtitle+'</span></div>'+
      (prefs.title?'<h1>'+mixedText(title)+'</h1>':'')+(prefs.meta?'<div class="meta">'+
      (date?'<span>'+ico('calendar')+esc(date.date)+' · '+(date.calendar==='persian'?'شمسی':'میلادی')+'</span>':'')+
      (Number.isFinite(duration)?'<span>'+ico('clock')+time(duration)+'</span>':'')+btn('people','گویندگان','people')+'</div>':'')+
      (note?'<p class="history-note">'+note+' '+btn('latest','بازگشت به نسخهٔ جاری','history')+'</p>':'')+
      '<p id="feedback" role="status"></p><div id="report-editor"></div><div id="document-sections"></div><footer class="doc-foot" id="report-tools"></footer></div>';
    this.notice=$('#feedback');this.main=null;this.aside=null;
    const target=$('#document-sections');
    const actions=$('#report-tools');
    const section=(key,title,add)=>{
      const part=document.createElement('section');part.id='s-'+key;part.className='section';
      part.innerHTML='<header>'+btn('fold',title,'down',key,'section-title','aria-expanded="'+!folded.has(key)+'"')+
        (add&&this.canWrite()&&!this.draft?ib('add',title+' · افزودن','plus',add):'')+'</header><div class="section-content" '+(folded.has(key)?'hidden':'')+'></div>';
      target.append(part);return part.lastElementChild;
    };
    this.view='summary';
    const summary=section('summary','خلاصهٔ جلسه');
    if(r){
      this.main=summary;this.loadSummary(summary);
    }else{
      summary.innerHTML='<p class="subtle">پس از بررسی یافته‌ها، می‌توانید خلاصهٔ مستند این جلسه را تهیه کنید.</p>';
    }
    const parts=[
      ['topics','محورهای گفت‌وگو',null],
      ['decisions','تصمیم‌ها','confirmed_decision'],
      ['actions','اقدام‌ها','action_commitment'],
      ['questions','پرسش‌های باز','open_question']
    ];
    const group=f=>f.kind.includes('decision')?'decisions':f.kind==='action_commitment'?'actions':f.kind==='open_question'?'questions':'topics';
    for(const [key,label,add] of parts){
      const body=section(key,label,add);
      if(key==='topics')for(const topic of r?.presentation.topics??[]){
        const node=document.createElement('details');node.className='topic';
        node.innerHTML='<summary>'+mixedText(topic.title)+'</summary>';
        for(const id of topic.fact_ids){const fact=this.factById(id);if(fact)node.append(this.factRow(fact));}
        body.append(node);
      }
      for(const fact of r?.facts??[])if(group(fact)===key)body.append(this.factRow(fact));
      if(!body.childElementCount)body.innerHTML='<p class="subtle">موردی در این بخش ثبت نشده است.</p>';
    }
    actions.innerHTML=(r?btn('versions','نسخهٔ '+digits(r.revision)+' · تاریخچه','history'):'')+
      (this.canWrite()&&(!reviewed||!this.findingVersion)?btn('metadata',r?'عنوان و پوشش بازبینی':'ثبت اطلاعات گزارش','edit'):'')+
      (r?btn('changes','ردها و اصلاح‌ها','history'):'')+
      (r&&!reviewed&&this.canWrite()?btn('finalize','نهایی‌کردن گزارش','check','','primary',
        r.quality.source_coverage!=='complete'||this.pendingFindings||this.draft||r.generation.provider?.simulated||(!this.findingVersion&&r.generation.provider)?'disabled title="پوشش کامل منبع و بررسی همهٔ یافته‌ها لازم است"':''):'');
    if(this.draft){this.renderEditor(this.draft);if(this.editor)$('#report-editor').append(this.editor);}
    toolbar();drawPanel();refreshAssistantSources();
  }
  renderSummary(target,data){
    super.renderSummary(target,data);
    const heading=target.querySelector('.w2-document-section h4');
    if(heading)heading.remove();
    const executive=target.querySelector('[data-summary-section=executive]');
    if(executive){executive.querySelector('h4')?.remove();target.prepend(executive);}
    // Keep the full independently reviewed document accessible without duplicating six open sections.
    const extra=[...target.querySelectorAll('[data-summary-section]')].filter(s=>s!==executive);
    if(extra.length){
      const details=document.createElement('details');details.className='full-report';
      details.innerHTML='<summary>خواندن گزارش تفصیلی و یادداشت‌های موضوعی</summary>';
      details.append(...extra);target.append(details);
    }
    if(!data.document&&this.report?.presentation.quick_recap.length){
      const draft=document.createElement('details');draft.innerHTML='<summary>خلاصهٔ اولیهٔ این نسخه</summary>';
      this.renderRecap(draft);target.append(draft);
    }
  }
  refreshInspector(focus=true){
    if(screenName!=='document'||!this.selection)return;
    panelMode='evidence';panelOpen=true;
    if($('#panel-body .w2-evidence-body')&&!panel.hidden)this.renderEvidence($('#panel-body'),focus);
    else {drawPanel();if(focus)$('#panel-body [data-evidence-control=close]')?.focus();}
  }
  renderEvidence(body,focus){
    this.inspectorContent(body,focus);
    const selected=this.selection,entry=selected?.entry;
    if(selected?.region&&!this.historical&&liveSpeakers()&&
       this.report?.source.fingerprint===speakerView.revision.source.fingerprint){
      body.insertAdjacentHTML('beforeend',attributionMarkup(selected.region));
    }
    if(!selected?.region||!Number.isFinite(entry?.start)||!Number.isFinite(entry?.end))return;
    const listen=document.createElement('button');listen.type='button';listen.className='soft-button';
    listen.textContent='شنیدن شاهد از '+stamp(entry.start);
    listen.onclick=async()=>{
      const version=this.report;
      try{
        if(!await loadAudio())return;
        await ensureMetadata();
        const fresh=await this.json('?revision='+version.revision);
        const ref=fresh.evidence_index?.find(e=>e.region_id===entry.region_id&&e.quote===entry.quote);
        if(this.selection!==selected||this.report!==version||fresh.report?.source.fingerprint!==version.source.fingerprint||
          !this.canSeek(ref)||!ref||ref.start!==entry.start||ref.end!==entry.end)throw Error('زمان شاهد با فایل صوتی تطبیق ندارد.');
        audio.pause();audio.currentTime=ref.start;await audio.play();
        if(this.selection!==selected||this.report!==version){audio.pause();return;}
        this.clipController?.abort();
        this.clipController=new AbortController();
        const signal=this.clipController.signal;
        const end=()=>{if(audio.currentTime>=ref.end){audio.pause();}};
        audio.addEventListener('timeupdate',end,{signal});
        audio.addEventListener('pause',()=>this.clipController.abort(),{signal,once:true});
      }catch(e){notice(e.message);}
    };
    body.append(listen);
  }
  openFindingEditor(opener,fact,kind){
    if(this.working||!this.canWrite())return;
    const previous=this.root.querySelector('.inline-editor');
    if(previous&&!window.confirm('ویرایش باز کنار گذاشته شود؟'))return;
    this.inlineAnchor=opener.closest('[data-fact]')??opener.closest('.section')??this.root;
    try{super.openFindingEditor(opener,fact,kind);}finally{this.inlineAnchor=null;}
  }
  dialog(title,opener){
    if(!this.inlineAnchor)return super.dialog(title,opener);
    const form=document.createElement('section');form.className='inline-editor';
    form.setAttribute('aria-label',title);
    form.innerHTML='<header><strong>'+esc(title)+'</strong><button type="button" aria-label="بستن">'+ico('close')+'</button></header>';
    this.root.querySelector('.inline-editor')?.remove();
    this.inlineAnchor.after(form);
    form.close=()=>{form.remove();if(opener.isConnected)opener.focus();};
    form.querySelector('button').onclick=()=>{if(!this.working)form.close();};
    requestAnimationFrame(()=>{form.scrollIntoView({block:'center'});form.querySelector('textarea')?.focus({preventScroll:true});});
    return form;
  }
  closeInspector(restore=true){
    super.closeInspector(restore);
    if(panelMode==='evidence'&&screenName==='document'){panelMode='appearance';if(phone.matches)panelOpen=false;drawPanel();}
  }
}

