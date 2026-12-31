/* PersianASR Studio workspace for persisted meeting intelligence. */
(() => {
  'use strict';
  const schema = 'persianasr-meeting-intelligence-1.0';
  const findingSchema = 'persianasr-meeting-intelligence-1.1';
  const missing = 'نامشخص';
  const kinds = {
    discussion:'گفت‌وگو', proposal:'پیشنهاد', agreement:'توافق', confirmed_decision:'تصمیم',
    conditional_decision:'تصمیم مشروط', revised_decision:'تصمیم اصلاح‌شده',
    cancelled_decision:'لغو تصمیم', disputed_decision:'تصمیم حل‌نشده',
    action_commitment:'اقدام', suggested_action:'اقدام پیشنهادی', open_question:'پرسش',
    risk:'ریسک', blocker:'مانع',
  };
  const states = {
    active:'جاری', pending_condition:'در انتظار شرط', superseded:'جایگزین‌شده',
    cancelled:'لغوشده', disputed:'حل‌نشده', committed:'متعهدشده',
    conditional:'مشروط', withdrawn:'پس‌گرفته‌شده', open:'باز', resolved:'پاسخ‌داده‌شده',
  };
  const reviews = {unreviewed:'بازبینی‌نشده', needs_review:'نیازمند بازبینی', reviewed:'بازبینی‌شده'};
  const coverage = {complete:'کامل', partial:'ناقص', unknown:missing};
  const modes = {manual:'ثبت دستی', evidence_composed:'ترکیب شواهد', free_prose:'نثر تولیدشده'};
  const roles = {support:'پشتیبان', qualifies:'قید و شرط', contradicts:'مخالف', history:'پیشینه', answer:'پاسخ', context:'گزیدهٔ متن'};
  const summarySections = {
    executive:'خلاصهٔ مدیریتی',details:'گزارش تفصیلی جلسه',topics:'یادداشت‌های موضوعی',
    decisions:'مرور تصمیم‌ها',actions:'مرور اقدام‌ها',questions:'پرسش‌های باز',
  };
  const authorship = {machine:'پیشنهاد هوش مصنوعی', human:'ثبت انسانی', legacy_unknown:'منشأ نامشخص'};
  const disposition = {pending:'در انتظار بررسی', accepted:'تأیید انسانی', rejected:'ردشده', replaced:'اصلاح‌شده'};
  const relationLabels = {supersedes:'جایگزین', cancels:'لغو', conflicts_with:'ناسازگار با', answers:'پاسخ به'};
  const abstentionLabels = {
    insufficient_evidence:'شاهد ناکافی', ambiguous_reference:'ارجاع مبهم',
    conflicting_source:'شواهد ناسازگار', unreadable_source:'منبع ناخوانا',
    incomplete_coverage:'پوشش ناقص',
  };
  const fa = new Intl.NumberFormat('fa-IR', {useGrouping:false});
  const num = n => fa.format(n);
  const digest = v => typeof v === 'string' && /^[a-f\d]{64}$/.test(v);
  const regionId = v => typeof v === 'string' && /^r-[a-f\d]{32}$/.test(v);
  const revision = v => Number.isSafeInteger(v) && v > 0;
  const object = v => v !== null && typeof v === 'object' && !Array.isArray(v);
  const str = v => typeof v === 'string';
  const optional = (v, check) => v === null || check(v);
  const valueIn = (v, choices) => str(v) && Object.hasOwn(choices,v);
  const finite = v => typeof v === 'number' && Number.isFinite(v);
  const sameSource = (a, b) => object(a) && a.job_id===b.job_id && a.transcript_id===b.transcript_id &&
    a.draft_revision===b.draft_revision && a.fingerprint===b.fingerprint;
  const interval = ({start,end}) => finite(start) && finite(end) && start >= 0 && end > start;
  const indexKey = ({region_id,quote}) => JSON.stringify([region_id,quote]);
  function sourceSlice(text,start,end) {
    if (start===end) return text;
    let position=0, rendered=0, first=0;
    while (rendered<end && position<text.length) {
      if (rendered===start) first=position;
      if (text[position]==='\r' && text[position+1]==='\n') position++;
      position++;
      rendered++;
    }
    return text.slice(first,position);
  }
  const clock = seconds => {
    const whole = Math.floor(seconds);
    const parts = [Math.floor(whole/60)%60, whole%60];
    if (whole >= 3600) parts.unshift(Math.floor(whole/3600));
    return parts.map(n=>String(n).padStart(2,'0').replace(/\d/g,d=>num(Number(d)))).join(':');
  };
  const calendar = v => object(v) && ['persian','gregorian'].includes(v.calendar) &&
    str(v.date) && /^\d{4}-\d\d-\d\d$/.test(v.date);
  function dateLabel(value) {
    if (!value) return missing;
    const [year,month,day] = value.date.split('-').map(Number);
    const months = ['فروردین','اردیبهشت','خرداد','تیر','مرداد','شهریور','مهر','آبان','آذر','دی','بهمن','اسفند'];
    return value.calendar === 'persian'
      ? [num(day), months[month-1], num(year)].join(' ')
      : value.date.replace(/\d/g,d=>num(Number(d)))+' میلادی';
  }
  function requireResponse(condition) {
    if (!condition) throw new Error('پاسخ گزارش ناقص یا ناسازگار است.');
  }
  function validReport(report, job) {
    const source = report?.source;
    const q = report?.quality;
    const o = report?.overview;
    const p = report?.presentation;
    requireResponse([schema,findingSchema].includes(report?.schema_version) && revision(report.revision) && str(report.report_id) &&
      source?.job_id===job && str(source.transcript_id) && digest(source.fingerprint) &&
      Number.isSafeInteger(source.draft_revision) && source.draft_revision>=0 &&
      valueIn(q?.review?.status,reviews) && valueIn(q.source_coverage,coverage) &&
      Array.isArray(q.abstentions) && q.abstentions.every(a=>valueIn(a?.code,abstentionLabels)) &&
      valueIn(report.generation?.mode,modes) && object(o) && optional(o.title,str) &&
      optional(o.meeting_date,calendar) && optional(o.duration_seconds,v=>finite(v)&&v>0) &&
      Array.isArray(report.facts) && p?.template_id==='fa-professional' && p.template_version===1 &&
      Array.isArray(p.quick_recap) && Array.isArray(p.topics));
    const facts = new Map();
    const ref = e => regionId(e?.region_id) && str(e.quote) && e.quote.trim() &&
      e.role!=='context' && valueIn(e.role,roles);
    const qualifier = f => object(f) && str(f.text) && Array.isArray(f.evidence) && f.evidence.every(ref);
    for (const fact of report.facts) {
      requireResponse(str(fact?.id) && !facts.has(fact.id) && valueIn(fact.kind,kinds) &&
        optional(fact.state,v=>valueIn(v,states)) && str(fact.text) &&
        Array.isArray(fact.evidence) && fact.evidence.length && fact.evidence.every(ref) &&
        optional(fact.condition,qualifier) && optional(fact.owner,qualifier) &&
        optional(fact.deadline,v=>qualifier(v)&&optional(v.normalized,calendar)) &&
        Array.isArray(fact.relations) && fact.relations.every(r=>valueIn(r?.type,relationLabels)&&str(r.target_id)));
      facts.set(fact.id,fact);
    }
    const refs = list => Array.isArray(list) && list.every(id=>facts.has(id));
    requireResponse(refs(o.context_fact_ids) && p.quick_recap.every(item=>str(item?.text)&&refs(item.fact_ids)) &&
      p.topics.every(topic=>str(topic?.id)&&str(topic.title)&&refs(topic.fact_ids)) &&
      report.facts.every(f=>f.relations.every(r=>facts.has(r.target_id))));
    return {facts,refs};
  }
  function validateRead(value, job, selected) {
    requireResponse(object(value) && optional(value.current_source_fingerprint,digest) &&
      Array.isArray(value.evidence_index));
    if (value.report===null) {
      requireResponse(!selected && value.source_state===null && value.views===null && !value.evidence_index.length);
      return value;
    }
    const {facts,refs} = validReport(value.report,job);
    if (value.finding_review!==undefined || value.report.schema_version===findingSchema) {
      requireResponse(object(value.finding_review) && Object.entries(value.finding_review).every(([id,item])=>
        valueIn(item?.authorship,authorship) && valueIn(item?.disposition,disposition) &&
        str(item.text) && revision(item.last_active_revision) && item.last_active_revision<=value.report.revision &&
        revision(item.last_change_revision) && item.last_change_revision<=value.report.revision &&
        facts.has(id)===['pending','accepted'].includes(item.disposition)) &&
        [...facts.keys()].every(id=>Object.hasOwn(value.finding_review,id)));
    }
    const d = value.views?.decisions;
    const a = value.views?.actions;
    requireResponse((!selected || value.report.revision===selected) &&
      ['current','stale','unavailable'].includes(value.source_state) &&
      (value.source_state!=='current' || value.current_source_fingerprint===value.report.source.fingerprint) &&
      ['current','conditional','unresolved','history'].every(key=>refs(d?.[key])) &&
      ['current','conditional'].every(key=>refs(a?.[key])) && refs(value.views?.open_questions));
    const missingCitations = new Set([...facts.values()].flatMap(f=>f.evidence.map(indexKey)));
    value.evidence_index.forEach((e,i)=>{
      requireResponse(e?.number===i+1 && regionId(e.region_id) && str(e.quote) && e.quote.trim() &&
        ((e.start===null && e.end===null) || interval(e)) && missingCitations.delete(indexKey(e)));
    });
    requireResponse(!missingCitations.size);
    return value;
  }
  function validateRegion(value, report, reference) {
    requireResponse(value?.revision===report.revision && sameSource(value.source,report.source) &&
      value.region?.id===reference.region_id && str(value.region.text) &&
      value.region.text.includes(reference.quote));
    return value.region;
  }
  function writePayload(report, fingerprint, changes, idFactory, assessed) {
    const original = report?.overview || {title:null, meeting_date:null, context_fact_ids:[]};
    const facts = report?.facts || [];
    const presentation = report?.presentation || {quick_recap:[],topics:[]};
    const ids = new Map(facts.map(f=>[f.id, changes.facts?.[f.id]!==undefined && changes.facts[f.id]!==f.text
      ? idFactory() : f.id]));
    const remap = values => values.map(id=>ids.get(id));
    const before = new Map([...ids].map(([oldId,newId])=>[newId,oldId]));
    const rank = changes.factRank || {};
    const order = (a,b) => (rank[before.get(a)]??0)-(rank[before.get(b)]??0) || (a<b?-1:a>b?1:0);
    return {
      expected_revision:report?.revision??0,
      expected_source_fingerprint:report?.source.fingerprint??fingerprint,
      overview:{
        title:changes.title?.trim() || null,
        meeting_date:changes.date ? {calendar:changes.calendar,date:changes.date} : null,
        context_fact_ids:remap(original.context_fact_ids),
      },
      facts:facts.map(f=>({...f, id:ids.get(f.id),text:changes.facts?.[f.id]??f.text,
        relations:f.relations.map(r=>({...r,target_id:ids.get(r.target_id)}))}))
        .sort((a,b)=>order(a.id,b.id)),
      presentation:{
        quick_recap:presentation.quick_recap.map((line,i)=>({
          text:changes.recap?.[i]??line.text,fact_ids:remap(line.fact_ids),
        })),
        topics:presentation.topics.map((topic,i)=>({
          id:topic.id,title:changes.topics?.[i]??topic.title,
          fact_ids:remap(topic.fact_ids).sort(order),
        })),
      },
      abstentions:report?.quality.abstentions??[],
      assessed_region_ids:assessed,
    };
  }
  function el(tag, cls='', text) {
    const node = document.createElement(tag);
    if (cls) node.className=cls;
    if (text!==undefined) node.textContent=text;
    return node;
  }
  function copy(text,tag='p',cls='w2-copy') {
    const node=el(tag,cls,text);
    node.dir='auto';
    return node;
  }
  function button(label, action, cls='w2-button') {
    const node=el('button',cls,label);
    node.type='button';
    node.addEventListener('click',action);
    return node;
  }
  function bdi(text) {
    const node=el('bdi','w2-time',text);
    node.dir='ltr';
    return node;
  }
  function box(title,content,cls='w2-box') {
    const section=el('section',cls);
    section.append(el('h4','',title),content);
    return section;
  }
  function field(label, control) {
    const wrap=el('label','w2-field');
    wrap.append(el('span','',label),control);
    return wrap;
  }
  function editable(tag,value,max) {
    const input=el(tag);
    input.value=value;
    input.dir='auto';
    input.maxLength=max;
    return input;
  }

  class StudioIntelligence {
    constructor(root, {api, audio, session, jump, download}) {
      Object.assign(this,{root,api,audio,session,jump,download});
      this.drafts=new Map();
      this.selection=null;
      this.view='ledger';
      this.serial=0;
      this.evidenceSerial=0;
      this.media=matchMedia('(max-width: 1050px)');
      this.media.addEventListener('change',()=>{
        if (this.selection && this.root.offsetParent) this.refreshInspector();
      });
      for (const type of ['timeupdate','loadedmetadata','emptied','error','play','pause']) {
        audio.addEventListener(type,()=>this.syncMedia());
      }
    }
    json(resource, value) {
      const options = value===undefined ? {headers:{'X-PersianASR-Finding-Review':'1'}} : {
        method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(value),
      };
      return this.api('/api/jobs/'+this.job+'/meeting-intelligence'+resource,options).then(r=>r.json());
    }
    get dirty() {return [...this.drafts.values()].some(d=>d.dirty);}
    get report() {return this.data?.report;}
    get draft() {return this.drafts.get(this.job);}
    get historical() {return this.requested!==null;}
    get current() {return this.data?.source_state==='current';}
    get working() {return Boolean(this.pendingJob);}
    get findingReview() {return this.data?.finding_review??{};}
    get findingVersion() {return this.report?.schema_version===findingSchema;}
    get pendingFindings() {
      return (this.report?.facts??[]).filter(f=>this.findingReview[f.id]?.disposition==='pending').length;
    }
    canWrite() {
      const source = this.session();
      if (this.historical || !source.ready || source.dirty || source.job!==this.job) return false;
      return this.report ? this.current && source.revision===this.report.source.draft_revision
        : Boolean(this.data?.current_source_fingerprint);
    }
    async open(job, requested=null) {
      if (this.pendingJob) return;
      const changed = this.job!==job;
      if (changed) this.view='ledger';
      const serial=++this.serial;
      this.job=job;
      this.requested=requested;
      this.summaryRequested=null;
      this.data=null;
      this.closeInspector(false);
      this.root.replaceChildren(copy('در حال دریافت گزارش جلسه…','p','w2-status'));
      try {
        const data=await this.json(requested?'?revision='+requested:'');
        if (serial!==this.serial) return;
        this.data=validateRead(data,job,requested);
        this.citations=new Map(data.evidence_index.map(ref=>[indexKey(ref),ref]));
        this.citationFacts=new Map();
        for (const fact of this.report?.facts??[]) for (const ref of fact.evidence) {
          const key=indexKey(ref);
          if (!this.citationFacts.has(key)) this.citationFacts.set(key,{fact,ref});
        }
        this.render();
      } catch (error) {
        if (serial===this.serial) this.renderError(error);
      }
    }
    renderError(error) {
      this.root.replaceChildren(
        el('h3','w2-title','مرور جلسه'),
        copy('خواندن گزارش ممکن نشد. '+error.message,'p','w2-status w2-warning'),
        button('تلاش دوباره',()=>this.open(this.job,this.requested)),
        button('نسخهٔ جاری',()=>this.open(this.job))
      );
      if (this.draft?.dirty) {
        this.root.append(copy('ویرایش محلی هنوز در این صفحه در دسترس است.','p','w2-status'),
          button('دریافت پیش‌نویس JSON',()=>this.downloadDraft(this.draft)));
      }
    }
    notify(message,error=false) {
      if (!this.notice) return;
      this.notice.textContent=message;
      this.notice.classList.toggle('w2-warning',error);
    }
    render(focus) {
      this.root.replaceChildren();
      const report=this.report;
      const context=el('header','w2-context');
      context.append(el('p','w2-eyebrow','مرور جلسه'),copy(report?.overview.title || (report?'جلسهٔ بدون عنوان':this.session().title||'گزارش جلسه'),'h3','w2-title'));
      const meta=el('div','w2-meta');
      if (report) {
        meta.append(el('span','', 'تاریخ جلسه: '+dateLabel(report.overview.meeting_date)));
        if (report.overview.duration_seconds!==null) {
          const length=el('span','','مدت صوت: ');
          length.append(bdi(clock(report.overview.duration_seconds)));
          meta.append(length);
        }
        const reportStatus=this.findingVersion&&report.quality.review.status==='reviewed'?
          'گزارش نهایی · بازبینی‌شده':reviews[report.quality.review.status];
        meta.append(el('span','w2-badge',reportStatus),el('span','',modes[report.generation.mode]));
        const lead=report.presentation.quick_recap[0];
        if (lead) context.append(copy(lead.text,'p','w2-brief'));
      }
      if (this.session().simulated) meta.append(el('span','w2-badge','دادهٔ نمایشی'));
      context.append(meta);
      this.notice=el('p','w2-status');
      this.notice.setAttribute('role','status');
      this.root.append(context);
      if (!report) {
        this.root.append(this.notice,box('هنوز گزارشی ثبت نشده است',copy(this.data.current_source_fingerprint
          ?'برای این جلسه می‌توانید یک گزارش دستی با اطلاعات جلسه ثبت کنید.'
          :'متن بخش‌بندی‌شدهٔ ذخیره‌شده برای ثبت گزارش در دسترس نیست.')));
        const actions=el('div','w2-actions');
        actions.append(button('تازه‌سازی',()=>this.open(this.job)));
        if (this.canWrite()) {
          actions.append(button('ثبت گزارش دستی',()=>this.edit(),'w2-button w2-primary'));
          this.findingButtons(actions);
        }
        this.root.append(actions);
        if (this.draft) this.renderEditor(this.draft);
        return;
      }
      const toolbar=el('div','w2-toolbar');
      const tabs=el('div','w2-tabs');
      for (const [key,label] of [['ledger','دفتر تصمیم‌ها'],['recap','خلاصهٔ سریع'],['report','متن گزارش'],
        ['summary','گزارش ترکیبی']]) {
        const tab=button(label,()=>{
          this.closeInspector(false);
          this.view=key;
          this.render(key);
        },'w2-tab');
        tab.id='w2-tab-'+key;
        tab.setAttribute('aria-pressed',String(this.view===key));
        tabs.append(tab);
      }
      const actions=el('div','w2-actions');
      const history=button('نسخهٔ '+num(report.revision)+' · تاریخچه',e=>this.openHistory(e.currentTarget));
      history.id='w2-history';
      actions.append(history);
      if (this.historical) actions.append(button('نسخهٔ جاری',()=>this.open(this.job)));
      if (this.canWrite()) {
        if (!this.findingVersion || report.quality.review.status!=='reviewed') {
          actions.append(button('ویرایش گزارش',()=>this.edit()));
        }
        if (report.quality.review.status!=='reviewed') {
          const review=button(this.findingVersion?'نهایی‌کردن گزارش':'بازبینی گزارش',
            e=>this.openReview(e.currentTarget),'w2-button w2-primary');
          review.disabled=report.quality.source_coverage!=='complete'||
            Boolean(report.generation.provider?.simulated)||!!this.draft||
            (this.findingVersion?this.pendingFindings>0:Boolean(report.generation.provider));
          actions.append(review);
        }
      }
      toolbar.append(tabs,actions);
      this.root.append(toolbar,this.notice);
      if (this.canWrite() && !this.draft) {
        const tools=el('div','w2-actions w11-toolbar');
        this.findingButtons(tools);
        if (this.findingVersion || report.generation.provider) {
          if (this.pendingFindings) tools.append(button(num(this.pendingFindings)+' گزاره در انتظار بررسی',()=>{
            this.view='report';
            this.render('report');
          }));
          if (report.quality.source_coverage!=='complete') tools.append(copy('برای نهایی‌کردن، پوشش متن را در ویرایش گزارش ثبت کنید.','span','w2-meta'));
        }
        this.root.append(tools);
      }
      if (Object.values(this.findingReview).some(s=>['rejected','replaced'].includes(s.disposition))) {
        this.root.append(button('ردها و اصلاح‌ها',e=>this.openFindingHistory(e.currentTarget)));
      }
      if (this.historical || !this.current) {
        this.notify(this.historical?'نسخهٔ تاریخی · فقط خواندنی'+(this.current?'':' · متن مبنا با متن جاری یکسان نیست.'):
          this.data.source_state==='stale'?'متن جلسه تغییر کرده است. این گزارش با شواهد نسخهٔ قبلی فقط خواندنی است.':
            'متن جاری در دسترس نیست. گزارش و شواهد ذخیره‌شده فقط خواندنی‌اند.',true);
      } else if (this.session().dirty) {
        this.notify('پیش‌نویس متن هنوز ذخیره نشده است. مرور را پس از ذخیرهٔ متن تازه کنید.',true);
      }
      if (this.draft && !this.historical) this.renderEditor(this.draft);
      this.root.append(this.timeline());
      this.grid=el('div','w2-grid');
      this.main=el('div','w2-main');
      this.aside=el('aside','w2-inspector');
      this.aside.setAttribute('aria-label','بازرس شواهد');
      this.grid.append(this.main,this.aside);
      this.root.append(this.grid);
      if (this.view==='ledger') this.renderLedger(this.main);
      if (this.view==='recap') this.renderRecap(this.main);
      if (this.view==='report') this.renderReport(this.main);
      if (this.view==='summary') this.loadSummary(this.main);
      this.refreshInspector(false);
      this.syncMedia();
      if (focus) document.getElementById('w2-tab-'+focus)?.focus();
    }
    renderLedger(target) {
      const head=el('header','w2-section-head');
      head.append(el('h4','','دفتر تصمیم‌ها و پیگیری‌ها'),el('span','w2-meta','پوشش متن: '+coverage[this.report.quality.source_coverage]));
      target.append(head);
      const {decisions,actions,open_questions:questions}=this.data.views;
      const groups=[
        ['تصمیم‌های جاری',decisions.current],['تصمیم‌های مشروط',decisions.conditional],
        ['تصمیم‌های حل‌نشده',decisions.unresolved],['پیشینهٔ تصمیم‌ها',decisions.history],
        ['اقدام‌ها',actions.current],['اقدام‌های مشروط',actions.conditional],['پرسش‌های باز',questions],
      ];
      if (!groups.some(([,ids])=>ids.length)) target.append(copy('تصمیم، اقدام یا پرسش باز در این نسخه ثبت نشده است.','p','w2-empty'));
      for (const [label,ids] of groups) if (ids.length) {
        const group=el('section','w2-group');
        group.append(el('h5','',label));
        for (const id of ids) group.append(this.factRow(this.factById(id)));
        target.append(group);
      }
    }
    factById(id) {return this.facts.get(id);}
    get facts() {
      if (this.report!==this.factsReport) {
        this.factsReport=this.report;
        this.factMap=new Map((this.report?.facts??[]).map(f=>[f.id,f]));
      }
      return this.factMap;
    }
    factRow(fact) {
      const row=el('article','w2-row');
      row.dataset.fact=fact.id;
      const glyph=el('span','w2-glyph',fact.kind==='open_question'?'؟':fact.kind==='action_commitment'?'✓':'◇');
      glyph.setAttribute('aria-hidden','true');
      const content=el('div','w2-row-body');
      content.append(el('div','w2-kind',[kinds[fact.kind],states[fact.state]].filter(Boolean).join(' · ')),
        copy(fact.text,'p','w2-fact-title'));
      if (fact.condition) content.append(copy('شرط: '+fact.condition.text));
      if (fact.kind==='action_commitment') {
        const meta=el('div','w2-fact-meta');
        meta.append(copy('مسئول: '+(fact.owner?.text??missing),'span'),
          copy('موعد: '+(fact.deadline?.text??missing),'span'));
        content.append(meta);
      }
      for (const relation of fact.relations) {
        content.append(copy(relationLabels[relation.type]+': '+this.factById(relation.target_id).text,'p','w2-meta'));
      }
      const status=this.findingReview[fact.id];
      if (status) {
        const controls=el('div','w2-actions w11-finding-controls');
        const badge=el('span','w2-badge',this.findingLabel(status));
        badge.dataset.disposition=status.disposition;
        controls.append(badge);
        if (this.findingVersion || this.report.generation.provider) {
          controls.append(button('منشأ و سابقه',e=>this.openFindingHistory(e.currentTarget,fact.id)));
        }
        if (this.canWrite() && !this.draft) {
          if (status.disposition==='pending') {
            const accept=button('تأیید گزاره',e=>this.acceptFinding(fact,e.currentTarget));
            accept.dataset.reviewAction='accept';
            controls.append(accept);
          }
          const edit=button('اصلاح گزاره',e=>this.openFindingEditor(e.currentTarget,fact));
          edit.dataset.reviewAction='replace';
          const reject=button('رد گزاره',e=>this.rejectFinding(fact,e.currentTarget));
          reject.dataset.reviewAction='reject';
          controls.append(edit,reject);
        }
        content.append(controls);
      }
      row.append(glyph,content,this.references(fact));
      return row;
    }
    findingLabel(item) {
      const origin=item.original_fact_id?'اصلاح انسانی':authorship[item.authorship];
      return origin+' · '+disposition[item.disposition];
    }
    findingButtons(target) {
      if (!this.session().regions?.length) return;
      for (const [kind,label] of [['confirmed_decision','افزودن تصمیم'],['action_commitment','افزودن اقدام'],
        ['open_question','افزودن پرسش باز']]) {
        const control=button(label,e=>this.openFindingEditor(e.currentTarget,null,kind));
        control.dataset.addFinding=kind;
        target.append(control);
      }
    }
    openFindingHistory(opener, id=null) {
      const dialog=this.dialog(id?'منشأ و سابقهٔ گزاره':'ردها و اصلاح‌ها',opener);
      const list=el('ol','w2-versions');
      const entries=id?[[id,this.findingReview[id]]]:Object.entries(this.findingReview)
        .filter(([,item])=>['rejected','replaced'].includes(item.disposition))
        .sort((a,b)=>b[1].last_change_revision-a[1].last_change_revision);
      for (const [key,item] of entries) {
        const row=el('li');
        row.append(copy(item.text),copy(this.findingLabel(item),'p','w2-meta'));
        const provider=this.report.generation.provider;
        if (item.authorship==='machine' && provider?.model) {
          row.append(copy(provider.model,'p','w2-meta w11-origin-model'));
        }
        const event=item.last_event;
        if (event) row.append(copy('نسخهٔ '+num(item.last_change_revision)+' · '+new Date(event.at).toLocaleString('fa-IR')+
          (event.reviewer_label?' · '+event.reviewer_label:'')+(event.reason?' · '+event.reason:''),'p','w2-meta'));
        const origin=item.original_fact_id && this.findingReview[item.original_fact_id];
        const link=(label,version,factId)=>button(label,async()=>{
          const job=this.job;
          dialog.close();
          this.view='report';
          await this.open(job,version);
          const occurrence=[...this.root.querySelectorAll('[data-fact]')].find(x=>x.dataset.fact===factId);
          occurrence?.scrollIntoView({block:'center'});
          occurrence?.querySelector('button')?.focus();
        });
        row.append(link('نسخهٔ شواهد',item.last_active_revision,key));
        if (item.first_revision!==item.last_active_revision) {
          row.append(link('نسخهٔ ثبت اولیه',item.first_revision,key));
        }
        if (origin) row.append(link('گزارهٔ پیش از اصلاح',origin.last_active_revision,item.original_fact_id));
        list.append(row);
      }
      dialog.append(list);
    }
    findingBase() {
      return {job:this.job, revision:this.report?.revision??0,
        fingerprint:this.report?.source.fingerprint??this.data.current_source_fingerprint,
        reviewed:this.report?.quality.review.status==='reviewed'};
    }
    async submitFinding(base, operation, feedback, submit, dialog=null) {
      if (this.working || !this.canWrite() || this.job!==base.job || this.draft) return;
      const saved=await this.mutate('-finding-review',{
        expected_revision:base.revision, expected_source_fingerprint:base.fingerprint,
        operations:[operation], create_revision_from_reviewed:base.reviewed,
      },feedback,submit);
      if (!saved) return;
      if (dialog) dialog.close();
      await this.open(base.job);
      this.notify('تغییر گزاره در نسخهٔ '+num(saved.revision)+' ثبت شد.');
      const id=saved.finding_changes[0]?.fact_id??operation.target_fact_id;
      const row=[...this.root.querySelectorAll('[data-fact]')].find(x=>x.dataset.fact===id);
      (row?.querySelector('[data-review-action]')??document.getElementById('w2-tab-'+this.view))?.focus();
    }
    acceptFinding(fact, opener) {
      return this.submitFinding(this.findingBase(),{op:'accept',target_fact_id:fact.id},
        this.notice,opener);
    }
    newDraftConsent(form, base) {
      if (!base.reviewed) return;
      const confirm=el('input');
      confirm.type='checkbox';
      confirm.required=true;
      form.append(field('از گزارش نهایی یک نسخهٔ پیش‌نویس تازه بساز.',confirm));
    }
    rejectFinding(fact, opener) {
      const base=this.findingBase();
      const dialog=this.dialog('رد گزاره',opener);
      const form=el('form','w2-form');
      const reason=editable('textarea','',20000);
      form.append(copy(fact.text),copy('این گزاره از فهرست فعال کنار می‌رود و در تاریخچه می‌ماند.'),
        field('دلیل رد (اختیاری)',reason));
      this.newDraftConsent(form,base);
      const submit=el('button','w2-button w2-primary','ثبت رد گزاره');
      submit.type='submit';
      const feedback=el('p','w2-status');
      feedback.setAttribute('role','status');
      form.append(submit,feedback);
      form.addEventListener('submit',event=>{
        event.preventDefault();
        this.submitFinding(base,{op:'reject',target_fact_id:fact.id,reason:reason.value.trim()||null},
          feedback,submit,dialog);
      });
      dialog.append(form);
    }
    evidenceEditor(evidence, feedback) {
      const section=el('fieldset','w11-evidence-editor');
      section.append(el('legend','','شواهد از متن جلسه'));
      const regions=this.session().regions??[];
      const picker=el('select');
      for (const [index,region] of regions.entries()) {
        const option=el('option','',num(index+1)+' · '+region.text.trim().slice(0,75));
        option.value=String(index);
        picker.append(option);
      }
      const source=editable('textarea',regions[0]?.text??'',20000);
      source.readOnly=true;
      source.rows=3;
      picker.addEventListener('change',()=>{source.value=regions[Number(picker.value)].text;});
      const role=el('select');
      for (const kind of ['support','qualifies']) {
        const option=el('option','',roles[kind]);
        option.value=kind;
        role.append(option);
      }
      const list=el('ul','w11-evidence-list');
      const refresh=()=>{
        list.replaceChildren();
        evidence.forEach((ref,i)=>{
          const item=el('li');
          const remove=button('برداشتن شاهد '+num(i+1),()=>{
            evidence.splice(i,1);
            refresh();
          });
          item.append(copy(roles[ref.role]+' · '+ref.quote,'span'),remove);
          list.append(item);
        });
      };
      section.append(field('بخش منبع',picker),field('متن دقیق بخش',source),field('نقش شاهد',role),
        button('پیوست متن انتخاب‌شده یا تمام بخش',()=>{
          const region=regions[Number(picker.value)];
          if (!region) return;
          const quote=sourceSlice(region.text,source.selectionStart,source.selectionEnd);
          if (!quote.trim() || quote.length>20000 || evidence.length>=128) {
            feedback.textContent='بخشی کوتاه و غیرخالی را برای شاهد انتخاب کنید.';
            return;
          }
          const ref={region_id:region.id,quote,role:role.value};
          if (!evidence.some(e=>indexKey(e)===indexKey(ref)&&e.role===ref.role)) evidence.push(ref);
          feedback.textContent='';
          refresh();
        }),list);
      refresh();
      return section;
    }
    openFindingEditor(opener, fact, kind=fact?.kind) {
      const base=this.findingBase();
      const dialog=this.dialog(fact?'اصلاح گزاره':kinds[kind]+' تازه',opener);
      const form=el('form','w2-form');
      const feedback=el('p','w2-status');
      feedback.setAttribute('role','status');
      const text=editable('textarea',fact?.text??'',20000);
      text.required=true;
      form.append(field('متن گزاره',text));
      const conditional=el('input');
      conditional.type='checkbox';
      conditional.checked=Boolean(fact?.condition);
      if (!fact && kind!=='open_question') form.append(field('اجرای گزاره مشروط است.',conditional));
      const condition=editable('input',fact?.condition?.text??'',20000);
      const conditionField=field('عبارت دقیق شرط',condition);
      conditionField.hidden=!conditional.checked;
      conditional.addEventListener('change',()=>{conditionField.hidden=!conditional.checked;});
      if (fact?.condition || (!fact && kind!=='open_question')) form.append(conditionField);
      const owner=editable('input',fact?.owner?.text??'',20000);
      const deadline=editable('input',fact?.deadline?.text??'',20000);
      if (kind==='action_commitment') form.append(field('عبارت دقیق مسئول (اختیاری)',owner),
        field('عبارت دقیق موعد (اختیاری)',deadline));
      const evidence=[...(fact?.evidence??[])];
      form.append(this.evidenceEditor(evidence,feedback));
      this.newDraftConsent(form,base);
      const submit=el('button','w2-button w2-primary',fact?'ذخیرهٔ اصلاح':'ثبت گزاره');
      submit.type='submit';
      form.append(submit,feedback);
      const qualifier=(input,old)=>{
        const value=input.value.trim();
        if (!value) return null;
        if (value===old?.text && old.evidence.every(ref=>evidence.some(
          item=>indexKey(item)===indexKey(ref)&&item.role===ref.role))) return old;
        const ref=evidence.find(q=>['support','qualifies'].includes(q.role)&&q.quote.includes(value));
        if (!ref) throw new Error('عبارت مسئول، موعد یا شرط باید در شاهد پیوست‌شده وجود داشته باشد.');
        return {text:value,evidence:[ref]};
      };
      form.addEventListener('submit',event=>{
        event.preventDefault();
        try {
          if (!text.value.trim() || !evidence.some(ref=>ref.role==='support')) {
            throw new Error('برای ثبت گزاره، متن و دست‌کم یک شاهد پشتیبان لازم است.');
          }
          const selectedKind=!fact&&kind==='confirmed_decision'&&conditional.checked?'conditional_decision':kind;
          const state=fact?fact.state:selectedKind==='open_question'?'open':
            selectedKind==='conditional_decision'?'pending_condition':
            selectedKind==='action_commitment'?(conditional.checked?'conditional':'committed'):'active';
          const restriction=conditional.checked?qualifier(condition,fact?.condition):null;
          if (conditional.checked && !restriction) throw new Error('عبارت شرط را همراه با شاهد ثبت کنید.');
          const due=qualifier(deadline,fact?.deadline);
          const value={kind:selectedKind,state,text:text.value.trim(),evidence,
            condition:restriction, owner:qualifier(owner,fact?.owner),
            deadline:due?{...due,normalized:due.normalized??null}:null, relations:fact?.relations??[]};
          const operation=fact?{op:'replace',target_fact_id:fact.id,fact:value}:{op:'add',fact:value};
          this.submitFinding(base,operation,feedback,submit,dialog);
        } catch (error) {
          feedback.textContent=error.message;
        }
      });
      dialog.append(form);
    }
    references(...facts) {
      const area=el('div','w2-citations'), seen=new Set();
      for (const fact of facts) for (const ref of fact.evidence) {
        const key=indexKey(ref);
        if (seen.has(key)) continue;
        seen.add(key);
        const entry=this.citations.get(key);
        const label=entry?'شاهد '+num(entry.number):'شاهد';
        const timed=entry && interval(entry);
        const control=button(timed?'':label,e=>this.selectEvidence(fact,ref,e.currentTarget),'w2-button w2-citation');
        if (timed) {
          const time=clock(entry.start);
          control.setAttribute('aria-label',label+' · '+time);
          control.append(el('span','w2-cite-mark','↗'),bdi(time));
        }
        area.append(control);
      }
      return area;
    }
    renderRecap(target, heading='خلاصهٔ سریع جلسه') {
      const report=this.report;
      target.append(el('h4','w2-section-head',heading));
      if (!report.presentation.quick_recap.length) {
        target.append(copy('خلاصهٔ سریع برای این نسخه ثبت نشده است.','p','w2-empty'));
      }
      const list=el('ol','w2-recap');
      for (const item of report.presentation.quick_recap) {
        const li=el('li');
        li.append(copy(item.text));
        li.append(this.references(...item.fact_ids.map(id=>this.factById(id))));
        list.append(li);
      }
      target.append(list);
    }
    renderReport(target) {
      target.classList.add('w2-document');
      const overview=el('div','w2-document-section');
      overview.append(el('h4','','نمای کلی جلسه'));
      for (const id of this.report.overview.context_fact_ids) overview.append(this.factRow(this.factById(id)));
      target.append(overview);
      this.renderRecap(target);
      const notes=el('div','w2-document-section');
      notes.append(el('h4','','یادداشت‌های موضوعی'));
      const included=new Set();
      for (const topic of this.report.presentation.topics) {
        const section=el('section','w2-group');
        section.append(copy(topic.title,'h5'));
        for (const id of topic.fact_ids) {
          included.add(id);
          section.append(this.factRow(this.factById(id)));
        }
        notes.append(section);
      }
      const uncategorized=this.report.facts.filter(f=>!included.has(f.id));
      if (uncategorized.length) {
        notes.append(el('h5','','گزاره‌های بدون موضوع'));
        for (const fact of uncategorized) notes.append(this.factRow(fact));
      }
      target.append(notes);
      this.renderLedger(target);
      const citations=el('div','w2-document-section');
      citations.append(el('h4','','نمایهٔ شواهد'));
      for (const entry of this.data.evidence_index) {
        const link=this.citationFacts.get(indexKey(entry));
        if (!link) continue;
        citations.append(button('شاهد '+num(entry.number),e=>this.selectEvidence(link.fact,
          link.ref,e.currentTarget)),
          copy(entry.quote,'blockquote'));
      }
      target.append(citations);
      const quality=el('div','w2-document-section');
      const review=this.report.quality.review;
      quality.append(el('h4','','کیفیت و بازبینی'),copy(reviews[review.status]+' · پوشش متن: '+coverage[this.report.quality.source_coverage]));
      if (review.reviewed_at) quality.append(copy('زمان بازبینی: '+new Date(review.reviewed_at).toLocaleString('fa-IR')));
      if (review.reviewer_label) quality.append(copy('برچسب بازبین: '+review.reviewer_label));
      if (review.note) quality.append(copy(review.note));
      for (const item of this.report.quality.abstentions) quality.append(copy(abstentionLabels[item.code]));
      target.append(quality);
    }
    summaryAPI(resource='',value) {
      const options=value===undefined?undefined:{
        method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(value),
      };
      return this.api('/api/jobs/'+this.job+'/meeting-reviewed-summary'+resource,options).then(r=>r.json());
    }
    validateSummary(data,report) {
      requireResponse(data?.report_revision===report.revision && sameSource(data.source,report.source) &&
        Number.isSafeInteger(data.latest_summary_revision) && data.latest_summary_revision>=0 &&
        ['current','stale','unavailable'].includes(data.source_state) && Array.isArray(data.versions) &&
        data.versions.every(version=>revision(version.revision) && typeof version.reviewed==='boolean'));
      const doc=data.document;
      if (!data.version) {
        requireResponse(doc===null);
        return data;
      }
      const version=data.version;
      const findings=doc?.findings;
      requireResponse(revision(version.revision) && version.report_revision===report.revision &&
        version.report_id===report.report_id && sameSource(version.source,report.source) &&
        digest(version.document_fingerprint) &&
        optional(version.review_of,revision) && object(findings) &&
        Object.keys(findings).length===report.facts.length);
      for (const fact of report.facts) {
        const row=findings[fact.id];
        requireResponse(row?.kind===fact.kind && row.state===fact.state &&
          str(row.text) && str(row.provenance) && Array.isArray(row.evidence) && row.evidence.length>0 &&
          row.evidence.every(ref=>this.citations.has(indexKey(ref)) && ref.role!=='context'));
      }
      const ids=list=>Array.isArray(list) && list.every(id=>Object.hasOwn(findings,id));
      requireResponse(Object.keys(summarySections).filter(key=>key!=='topics').every(key=>ids(doc[key])) &&
        Array.isArray(doc.topics) && doc.topics.every(topic=>str(topic.title) && ids(topic.fact_ids) &&
          Array.isArray(topic.context) && topic.context.every(ref=>regionId(ref.region_id) &&
            str(ref.quote) && ref.quote.trim() && ref.role==='context')) &&
        Array.isArray(doc.limitations) && doc.limitations.every(item=>str(item.label) && Array.isArray(item.region_ids)));
      return data;
    }
    async loadSummary(target) {
      const report=this.report;
      const selected=this.summaryRequested;
      target.replaceChildren(copy('در حال خواندن گزارش ترکیبی…','p','w2-status'));
      try {
        const query=selected?'?summary='+selected:'?revision='+report.revision;
        const data=this.validateSummary(await this.summaryAPI(query),report);
        if (target!==this.main || this.view!=='summary' || selected!==this.summaryRequested) return;
        this.renderSummary(target,data);
      } catch (error) {
        if (target===this.main && this.view==='summary' && selected===this.summaryRequested) {
          target.replaceChildren(copy('خواندن گزارش ترکیبی ممکن نشد. '+error.message,'p','w2-status w2-warning'),
            button('تلاش دوباره',()=>this.loadSummary(target)));
        }
      }
    }
    renderSummary(target,data) {
      const report=this.report;
      const current=data.version;
      const container=el('section','w2-document w36-summary');
      const head=el('div','w2-document-section');
      const feedback=el('p','w2-status');
      feedback.setAttribute('role','status');
      const actions=el('div','w2-actions');
      head.append(el('h4','','گزارش ترکیبی جلسه'));
      if (current) {
        const label=(current.review_of?'ترکیب بازبینی‌شده':'پیش‌نویس ترکیبی · نیازمند بازبینی')+
          ' · نسخهٔ ترکیب '+num(current.revision)+' · گزارش '+num(report.revision)+' · متن '+num(report.source.draft_revision);
        head.append(copy(label,'p','w2-badge'));
        if (data.historical || this.historical || data.source_state!=='current') {
          head.append(copy('نسخهٔ تاریخی · شواهد از متن ذخیره‌شدهٔ همین گزارش','p','w2-meta'));
        }
      } else {
        if (data.invalidated) head.append(copy(
          'گزارش مبنا تغییر کرده است. ترکیب قبلی در تاریخچهٔ گزارش قابل مشاهده است.',
          'p','w2-status w2-warning'));
        head.append(copy(data.can_generate?'برای این نسخه هنوز گزارشی ترکیب نشده است.':
          'برای ترکیب، نسخهٔ جاری گزارش و گزاره‌های آن را نهایی کنید.'));
      }
      if (data.can_generate && this.canWrite() && !this.draft) {
        actions.append(button(current?'ایجاد ترکیب تازه':'ترکیب گزارش',
          e=>this.saveSummary(data,'generate',feedback,e.currentTarget),'w2-button w2-primary'));
      }
      if (data.can_review && this.canWrite() && !this.draft) {
        actions.append(button('بازبینی ترکیب',e=>this.confirmSummary(data,e.currentTarget)));
      }
      if (current?.review_of) {
        actions.append(button('دریافت گزارش فارسی',async()=>{
          try {
            const file=await this.summaryAPI('-export?summary='+current.revision);
            requireResponse(file.filename===this.job+'-reviewed-summary-'+current.revision+'.md' && str(file.text));
            this.download(file.text,file.filename,'text/markdown;charset=utf-8');
          } catch (error) {feedback.textContent=error.message;}
        }));
      }
      if (data.versions.length>1) {
        const versions=el('select');
        for (const item of data.versions) {
          const option=el('option','',num(item.revision)+(item.reviewed?' · بازبینی‌شده':' · پیش‌نویس'));
          option.value=String(item.revision);
          versions.append(option);
        }
        versions.value=String(current.revision);
        versions.addEventListener('change',()=>{
          this.summaryRequested=Number(versions.value);
          this.closeInspector(false);
          this.loadSummary(target);
        });
        actions.append(field('نسخهٔ ترکیب',versions));
      }
      head.append(actions,feedback);
      container.append(head);
      if (data.document) this.summaryDocument(container,data.document);
      target.replaceChildren(container);
    }
    summaryDocument(target,doc) {
      const renderFacts=(container,ids)=>{
        if (!ids.length) container.append(copy('مورد تأییدشده‌ای در این بخش ثبت نشده است.','p','w2-empty'));
        for (const id of ids) {
          const item=doc.findings[id];
          const row=el('article','w36-line');
          row.dataset.fact=id;
          row.append(copy(item.text),copy(item.provenance,'span','w2-meta'),
            this.references({id,text:item.text,evidence:item.evidence}));
          container.append(row);
        }
      };
      for (const [key,label] of Object.entries(summarySections)) {
        const section=el('section','w2-document-section');
        section.dataset.summarySection=key;
        section.append(el('h4','',label));
        if (key!=='topics') renderFacts(section,doc[key]);
        else {
          if (!doc.topics.length) renderFacts(section,[]);
          for (const topic of doc.topics) {
            const group=el('section','w2-group');
            group.append(copy(topic.title,'h5'));
            renderFacts(group,topic.fact_ids);
            for (const ref of topic.context) {
              const context=el('div','w36-context');
              context.append(copy('گزیدهٔ متن جلسه','span','w2-meta'),copy(ref.quote,'blockquote'),
                button('دیدن شاهد متن',e=>this.selectEvidence({text:'گزیدهٔ متن جلسه',evidence:[ref]},
                  ref,e.currentTarget,true),'w2-button w2-citation'));
              group.append(context);
            }
            section.append(group);
          }
        }
        target.append(section);
      }
      if (doc.limitations.length) {
        const section=el('section','w2-document-section');
        section.append(el('h4','','محدودیت‌های باقی‌مانده'));
        for (const item of doc.limitations) section.append(copy(item.label+' · '+num(item.region_ids.length)+' بخش'));
        target.append(section);
      }
    }
    confirmSummary(data,opener) {
      const dialog=this.dialog('تأیید ترکیب گزارش',opener);
      const form=el('form','w2-form');
      const check=el('input');
      check.type='checkbox';
      check.required=true;
      const submit=el('button','w2-button w2-primary','تأیید و آماده‌کردن دریافت');
      submit.type='submit';
      const feedback=el('p','w2-status');
      feedback.setAttribute('role','status');
      form.append(field('جمله‌های ترکیب و شواهد آن‌ها را در همین نسخه بررسی کردم.',check),submit,feedback);
      form.addEventListener('submit',event=>{
        event.preventDefault();
        if (check.checked) this.saveSummary(data,'review',feedback,submit,dialog);
      });
      dialog.append(form);
    }
    async saveSummary(data,operation,feedback,submit,dialog=null) {
      if (this.working || !this.canWrite() || this.report.revision!==data.report_revision || this.draft) return;
      this.pendingJob=this.job;
      submit.disabled=true;
      feedback.textContent='در حال ثبت…';
      try {
        const result=await this.summaryAPI('',{
          operation, expected_report_revision:data.report_revision,
          expected_source_fingerprint:data.source.fingerprint,
          expected_summary_revision:data.latest_summary_revision,acknowledge_review:operation==='review',
        });
        requireResponse(result?.revision===data.latest_summary_revision+1 &&
          result.report_revision===data.report_revision && sameSource(result.source,data.source) &&
          Boolean(result.review_of)===(operation==='review'));
        if (dialog) dialog.close();
        this.summaryRequested=null;
        await this.loadSummary(this.main);
        document.getElementById('w2-tab-summary')?.focus();
      } catch (error) {
        feedback.textContent=error.status===409?
          'گزارش، متن یا ترکیب تغییر کرده است. گزارش جاری را دوباره باز کنید.':error.message;
      } finally {
        this.pendingJob=null;
        submit.disabled=false;
      }
    }
    timeline() {
      const deck=el('details','w2-timeline');
      const title=el('summary','','خط زمانی جلسه');
      const count=el('span','w2-timeline-meta',num(this.data.evidence_index.length)+' شاهد');
      const duration=this.report.overview.duration_seconds;
      title.append(count);
      if (duration) {
        const timed=this.data.evidence_index.filter(e=>interval(e)&&e.end<=duration);
        if (timed.length) {
          const scale=el('span','w2-timeline-preview');
          scale.setAttribute('aria-hidden','true');
          const rail=el('span','w2-timeline-rail');
          for (const start of new Set(timed.map(e=>e.start))) {
            const dot=el('i');
            dot.style.setProperty('--at',(100*start/duration)+'%');
            rail.append(dot);
          }
          scale.append(bdi(clock(0)),rail,bdi(clock(duration)));
          title.append(scale);
        }
      }
      const toggle=el('span','w2-timeline-toggle');
      toggle.setAttribute('aria-hidden','true');
      title.append(toggle);
      const body=el('div','w2-timeline-body');
      const controls=el('div','w2-actions');
      this.mediaButton=button('پخش صدا',async()=>{
        if (!this.canSeek()) return;
        try {if (this.audio.paused) await this.audio.play(); else this.audio.pause();}
        catch {this.notify('پخش صدا ممکن نشد.',true);}
      });
      this.position=bdi('—');
      this.progress=el('progress','w2-progress');
      this.progress.setAttribute('aria-label','موقعیت واقعی پخش');
      this.mediaStatus=el('span','w2-timeline-meta');
      controls.append(this.mediaButton,this.position,this.mediaStatus);
      const list=el('ol','w2-timeline-list');
      const entries=[...this.data.evidence_index].sort((a,b)=>(a.start??Infinity)-(b.start??Infinity));
      for (const entry of entries) {
        const link=this.citationFacts.get(indexKey(entry));
        if (!link) continue;
        const li=el('li');
        const control=button('شاهد '+num(entry.number),e=>this.selectEvidence(link.fact,
          link.ref,e.currentTarget));
        li.append(interval(entry)?bdi(clock(entry.start)):el('span','','بدون زمان'),control,copy(entry.quote,'span'));
        list.append(li);
      }
      body.append(controls,this.progress,list);
      deck.append(title,body);
      return deck;
    }
    canSeek(entry) {
      const session=this.session();
      return session.job===this.job && session.audio && finite(this.audio.duration) && this.audio.duration>0 &&
        finite(this.report?.overview.duration_seconds) &&
        Math.abs(this.audio.duration-this.report.overview.duration_seconds)<0.05 &&
        this.data?.evidence_index.some(interval) && (!entry || (interval(entry)&&entry.end<=this.audio.duration+0.001));
    }
    syncMedia() {
      if (!this.mediaButton?.isConnected) return;
      const available=!!this.canSeek();
      this.mediaButton.disabled=!available;
      this.mediaButton.textContent=this.audio.paused?'پخش صدا':'توقف صدا';
      this.position.textContent=available?clock(this.audio.currentTime)+' / '+clock(this.audio.duration):'—';
      this.mediaStatus.textContent=available?'':'زمان قابل پخش برای این گزارش در دسترس نیست.';
      this.progress.hidden=!available;
      if (available) {
        this.progress.max=this.audio.duration;
        this.progress.value=this.audio.currentTime;
      }
      if (this.seekButton?.isConnected) this.seekButton.disabled=!this.canSeek(this.selection?.entry);
    }
    async selectEvidence(fact,ref,opener,textOnly=false) {
      const fromInspector=opener?.closest('.w2-inspector, .w2-drawer');
      const origin=fromInspector?this.selection?.opener:opener;
      const serial=++this.evidenceSerial;
      const report=this.report;
      const entry=this.citations.get(indexKey(ref)) ?? (textOnly?{...ref,start:null,end:null}:null);
      this.selection={fact,ref,entry,opener:origin,region:null,error:entry?null:'استناد در نمایهٔ این نسخه پیدا نشد.'};
      this.refreshInspector();
      if (!entry) return;
      try {
        const value=await this.json('-region?revision='+report.revision+'&region='+ref.region_id);
        if (serial!==this.evidenceSerial) return;
        this.selection.region=validateRegion(value,report,ref);
      } catch (error) {
        if (serial!==this.evidenceSerial) return;
        this.selection.error='شاهد در متن مبنا باز نشد. '+error.message;
      }
      this.refreshInspector(false);
    }
    refreshInspector(focus=true) {
      if (!this.aside?.isConnected) return;
      for (const row of this.root.querySelectorAll('[data-fact]')) row.classList.toggle('selected',row.dataset.fact===this.selection?.fact.id);
      this.aside.replaceChildren();
      if (!this.selection) {
        this.aside.append(el('h4','w2-section-head','بازرس شواهد'),copy('برای دیدن متن مبنا، یکی از شاهدها را باز کنید.','p','w2-empty'));
        return;
      }
      if (this.media.matches) {
        if (!this.drawer?.isConnected) {
          this.drawer=el('dialog','w2-drawer');
          this.drawer.setAttribute('aria-labelledby','w2-evidence-heading');
          this.drawer.addEventListener('cancel',event=>{event.preventDefault();this.closeInspector();});
          this.drawer.addEventListener('click',event=>{if (event.target===this.drawer) this.closeInspector();});
          this.root.append(this.drawer);
          this.drawer.showModal();
        }
        this.inspectorContent(this.drawer,focus);
      } else {
        if (this.drawer?.open) {
          this.drawer.close();
          this.drawer.remove();
        }
        this.inspectorContent(this.aside,focus);
      }
    }
    inspectorContent(target,focus) {
      const {fact,ref,entry,region,error}=this.selection;
      const focused=target.contains(document.activeElement);
      const previouslyFocused=focused?document.activeElement.dataset.evidenceControl:null;
      const body=el('div','w2-evidence-body');
      const header=el('header','w2-inspector-head');
      const heading=el('h4','','بازرس شواهد');
      heading.id='w2-evidence-heading';
      const close=button('بستن',()=>this.closeInspector());
      close.dataset.evidenceControl='close';
      header.append(heading,close);
      body.append(header,copy(fact.text,'p','w2-evidence-fact'));
      if (fact.evidence.length>1) {
        const refs=el('div','w2-source-options');
        for (const [i,next] of fact.evidence.entries()) {
          const cite=this.citations.get(indexKey(next));
          const control=button('شاهد '+num(cite?.number??i+1)+' · '+roles[next.role],e=>this.selectEvidence(fact,next,e.currentTarget));
          control.setAttribute('aria-pressed',String(next===ref));
          control.dataset.evidenceControl='ref-'+i;
          refs.append(control);
        }
        body.append(refs);
      }
      const provenance=copy('گزارش نسخهٔ '+num(this.report.revision)+' · متن نسخهٔ '+num(this.report.source.draft_revision),'p','w2-meta');
      if (error) body.append(copy(error,'p','w2-status w2-warning'));
      else if (!region) body.append(copy('در حال دریافت بخش متن مبنا…','p','w2-status'));
      if (region) {
        const excerpt=el('div','w2-excerpt');
        const meta=el('div','w2-fact-meta');
        meta.append(el('span','',roles[ref.role]),interval(entry??{})?bdi(clock(entry.start)+' – '+clock(entry.end)):el('span','','بدون زمان'));
        excerpt.append(meta,copy(ref.quote,'blockquote'));
        body.append(excerpt);
      }
      body.append(provenance);
      if (region) {
        const source=el('details','w2-region');
        source.append(el('summary','','بخش کامل از متن همین نسخه'),copy(region.text,'p'));
        body.append(source);
        const actions=el('div','w2-actions');
        const message=el('p','w2-status');
        message.setAttribute('role','status');
        const session=this.session();
        if (!this.historical && this.current && session.ready && !session.dirty && session.revision===this.report.source.draft_revision) {
          actions.append(button('رفتن به بخش در متن جلسه',async ()=>{
            const selection=this.selection, job=this.job, report=this.report;
            try {
              const fresh=validateRead(await this.json('?revision='+report.revision),job,report.revision);
              if (selection!==this.selection || this.job!==job) return;
              if (fresh.source_state!=='current' || !sameSource(fresh.report.source,report.source)) {
                message.textContent='متن جاری تغییر کرده است. از بخش کامل متن همین نسخه استفاده کنید.';
                return;
              }
              if (!this.jump(region,report.source)) message.textContent='بخش هم‌خوان در متن جاری پیدا نشد.';
              else this.closeInspector(false);
            } catch {message.textContent='ارتباط بخش با متن جاری تأیید نشد.';}
          }));
        }
        this.seekButton=button('رفتن به زمان شاهد',async()=>{
          if (!this.canSeek(entry)) return;
          const selection=this.selection, job=this.job, report=this.report;
          try {
            const fresh=validateRead(await this.json('?revision='+report.revision),job,report.revision);
            if (selection!==this.selection || this.job!==job) return;
            const verified=fresh.evidence_index.find(x=>indexKey(x)===indexKey(entry));
            if (sameSource(fresh.report.source,report.source) && verified && this.canSeek(verified)) {
              this.audio.currentTime=verified.start;
            }
            else message.textContent='زمان شاهد برای صدای موجود تأیید نشد.';
          } catch {message.textContent='ارتباط زمان شاهد با صدا تأیید نشد.';}
        });
        this.seekButton.disabled=!this.canSeek(entry);
        actions.append(this.seekButton);
        body.append(actions,message);
      }
      const wasExpanded=target.querySelector('.w2-region')?.open;
      target.replaceChildren(body);
      if (wasExpanded && region && !focus) target.querySelector('.w2-region').open=true;
      if (focus) close.focus();
      else if (focused) (target.querySelector('[data-evidence-control="'+previouslyFocused+'"]')??close).focus();
    }
    closeInspector(restore=true) {
      ++this.evidenceSerial;
      const opener=this.selection?.opener;
      this.selection=null;
      if (this.drawer?.open) this.drawer.close();
      this.drawer?.remove();
      this.drawer=null;
      this.refreshInspector(false);
      if (restore) (opener?.isConnected?opener:document.getElementById('w2-tab-'+this.view))?.focus();
    }
    dialog(title, opener) {
      const node=el('dialog','w2-dialog');
      const heading=el('h4','',title);
      heading.id='w2-dialog-heading';
      node.setAttribute('aria-labelledby',heading.id);
      const close=button('بستن',()=>{if (!this.working) node.close();});
      node.addEventListener('cancel',event=>{if (this.working) event.preventDefault();});
      const header=el('header','w2-inspector-head');
      header.append(heading,close);
      node.append(header);
      node.addEventListener('close',()=>{
        node.remove();
        if (opener?.isConnected) opener.focus();
      });
      this.root.append(node);
      node.showModal();
      close.focus();
      return node;
    }
    async openHistory(opener) {
      const dialog=this.dialog('تاریخچهٔ گزارش',opener);
      const message=el('p','w2-status','در حال دریافت نسخه‌ها…');
      dialog.append(message);
      try {
        const data=await this.json('-history');
        if (!dialog.open) return;
        requireResponse(Array.isArray(data?.revisions) && data.revisions.length>0 &&
          data.revisions.every((r,i)=>revision(r?.revision) &&
          (!i || data.revisions[i-1].revision===r.revision+1) &&
          Number.isSafeInteger(r.source_draft_revision) && r.source_draft_revision>=0 &&
          str(r.updated_at) && valueIn(r.review_status,reviews)));
        message.remove();
        const list=el('ol','w2-versions');
        data.revisions.forEach((item,i)=>{
          const li=el('li');
          const control=button('نسخهٔ '+num(item.revision)+(i===0?' · جاری':''),async()=>{
            const job=this.job;
            dialog.close();
            await this.open(job,i===0?null:item.revision);
            document.getElementById('w2-history')?.focus();
          });
          li.append(control,copy(reviews[item.review_status]+' · متن نسخهٔ '+num(item.source_draft_revision)+' · '+new Date(item.updated_at).toLocaleString('fa-IR')));
          list.append(li);
        });
        dialog.append(list);
      } catch (error) {
        if (dialog.open) message.textContent='خواندن تاریخچه ممکن نشد. '+error.message;
      }
    }
    openReview(opener) {
      if (!this.canWrite() || this.draft || this.working) return;
      const dialog=this.dialog('ثبت بازبینی گزارش',opener);
      const form=el('form','w2-form');
      const check=el('input');
      check.type='checkbox';
      check.required=true;
      const label=editable('input','',20000);
      const note=editable('textarea','',20000);
      const submit=el('button','w2-button w2-primary',this.findingVersion?'تأیید نهایی این نسخه':'ثبت بازبینی این نسخه');
      submit.type='submit';
      const feedback=el('p','w2-status');
      feedback.setAttribute('role','status');
      form.append(copy('گزارش نسخهٔ '+num(this.report.revision)+' و شواهد آن را بررسی کنید. ثبت بازبینی یک نسخهٔ تازه در تاریخچه ایجاد می‌کند.'),
        field('برچسب بازبین (اختیاری)',label),field('یادداشت بازبینی (اختیاری)',note),
        field('گزارش و شواهد این نسخه را بررسی کردم و از محدودیت‌های باقی‌مانده آگاهم.',check),
        submit,feedback);
      form.addEventListener('submit',async event=>{
        event.preventDefault();
        if (!check.checked || !this.canWrite() || this.working) return;
        const result=await this.mutate('-review',{
          expected_revision:this.report.revision,
          expected_source_fingerprint:this.report.source.fingerprint,
          acknowledge_uncertainty:true,reviewer_label:label.value.trim()||null,note:note.value.trim()||null,
        },feedback,submit);
        if (!result) return;
        dialog.close();
        await this.open(this.job);
        this.notify('بازبینی نسخهٔ '+num(result.revision)+' ذخیره شد.');
        document.getElementById('w2-tab-'+this.view)?.focus();
      });
      dialog.append(form);
    }
    edit() {
      if (!this.canWrite() || this.working) return;
      if (!this.draft) {
        const report=this.report;
        const evidenceOrder=new Map(this.session().regionIds.map((id,i)=>[id,i]));
        const factRank=Object.fromEntries((report?.facts??[]).map(f=>[f.id,
          Math.min(...f.evidence.filter(ref=>ref.role==='support').map(ref=>evidenceOrder.get(ref.region_id)??Infinity))]));
        this.drafts.set(this.job,{
          report,fingerprint:this.data.current_source_fingerprint,dirty:false,
          regionIds:this.session().regionIds,
          changes:{title:(report ? report.overview.title ||
            (this.current&&!this.historical&&report.quality.review.status!=='reviewed'
              ? this.session().libraryName : '') : this.session().title)??'',date:report?.overview.meeting_date?.date??'',
            calendar:report?.overview.meeting_date?.calendar??'persian',facts:Object.create(null),recap:[],topics:[],factRank},
          assessed:report?.quality.source_coverage==='complete',
        });
      }
      this.render();
      this.editor?.querySelector('input')?.focus();
    }
    reportMatches(draft) {
      return (draft.report?.revision??0)===(this.report?.revision??0) &&
        draft.fingerprint===this.data.current_source_fingerprint;
    }
    downloadDraft(draft) {
      const body=writePayload(draft.report,draft.fingerprint,draft.changes,()=>crypto.randomUUID(),
        draft.assessed?draft.regionIds:null);
      this.download(JSON.stringify(body,null,2),this.job+'-report-draft.json','application/json;charset=utf-8');
    }
    renderEditor(draft) {
      const form=el('form','w2-form w2-box');
      this.editor=form;
      const report=draft.report;
      const changes=draft.changes;
      form.append(el('h4','','ویرایش ساختاریافته'),copy(this.findingVersion||report?.generation.provider?
        'عنوان، تاریخ و پوشش متن این نسخه قابل ویرایش است. برای تغییر گزاره، از اصلاح گزاره استفاده کنید.':
        'عنوان، تاریخ، خلاصه، عنوان موضوع‌ها و متن گزاره‌های موجود قابل ویرایش‌اند. پس از اصلاح گزاره، خلاصه و شواهد مربوط را بررسی کنید.'));
      const changed=()=>{draft.dirty=true;};
      const bind=(label,value,set,tag='input',limit=20000)=>{
        const input=editable(tag,value,limit);
        input.addEventListener('input',()=>{set(input.value);changed();});
        return field(label,input);
      };
      form.append(bind('عنوان جلسه',changes.title,v=>changes.title=v));
      const date=bind('تاریخ جلسه (YYYY-MM-DD)',changes.date,v=>changes.date=v,'input',10);
      date.querySelector('input').dir='ltr';
      date.querySelector('input').pattern='[0-9]{4}-[0-9]{2}-[0-9]{2}';
      const calendarSelect=el('select');
      for (const [key,text] of [['persian','هجری شمسی'],['gregorian','میلادی']]) {
        const option=el('option','',text);
        option.value=key;
        calendarSelect.append(option);
      }
      calendarSelect.value=changes.calendar;
      calendarSelect.addEventListener('change',()=>{changes.calendar=calendarSelect.value;changed();});
      const dates=el('div','w2-field-row');
      dates.append(date,field('گاه‌شمار تاریخ جلسه',calendarSelect));
      form.append(dates);
      const editGroup=(heading,inputs)=>{
        if (!inputs.length) return;
        const group=el('details','w2-edit-group');
        group.append(el('summary','',heading),...inputs);
        form.append(group);
      };
      const presentation=report?.presentation;
      if (!this.findingVersion && !report?.generation.provider) {
        editGroup('خلاصهٔ سریع',(presentation?.quick_recap??[]).map((line,i)=>
          bind('بند '+num(i+1),changes.recap[i]??line.text,v=>changes.recap[i]=v,'textarea')));
        editGroup('عنوان یادداشت‌های موضوعی',(presentation?.topics??[]).map((topic,i)=>
          bind('موضوع '+num(i+1),changes.topics[i]??topic.title,v=>changes.topics[i]=v)));
        editGroup('متن گزاره‌ها',(report?.facts??[]).map((fact,i)=>
          bind(kinds[fact.kind]+' '+num(i+1),changes.facts[fact.id]??fact.text,v=>changes.facts[fact.id]=v,'textarea')));
      }
      const assessment=el('input');
      assessment.type='checkbox';
      assessment.checked=draft.assessed;
      assessment.addEventListener('change',()=>{draft.assessed=assessment.checked;changed();});
      form.append(field('همهٔ بخش‌های متن همین نسخه را بررسی کرده‌ام.',assessment));
      const actions=el('div','w2-actions');
      const submit=el('button','w2-button w2-primary','ذخیرهٔ گزارش');
      submit.type='submit';
      submit.disabled=!this.canWrite() || !this.reportMatches(draft) || this.working;
      const feedback=el('p','w2-status');
      feedback.setAttribute('role','status');
      if (submit.disabled) feedback.textContent='ذخیره روی این نسخه ممکن نیست. پیش‌نویس محلی را دریافت کنید و نسخهٔ جاری را بررسی کنید.';
      actions.append(submit,button('دریافت پیش‌نویس JSON',()=>this.downloadDraft(draft)),
        button('بررسی نسخهٔ جاری',()=>this.open(this.job)),button('بستن ویرایش',()=>{
        if (this.working || (draft.dirty&&!window.confirm('ویرایش ذخیره‌نشده کنار گذاشته شود؟'))) return;
        this.drafts.delete(this.job);
        this.render();
      }));
      form.append(actions,feedback);
      form.addEventListener('submit',async event=>{
        event.preventDefault();
        if (this.working || !this.canWrite() || !this.reportMatches(draft)) return;
        const body=writePayload(report,draft.fingerprint,changes,()=>crypto.randomUUID(),
          draft.assessed?draft.regionIds:null);
        const job=this.job;
        const result=await this.mutate('',body,feedback,submit);
        if (!result) return;
        this.drafts.delete(job);
        if (this.job!==job) return;
        await this.open(job);
        this.notify('نسخهٔ '+num(result.revision)+' گزارش در استودیو ذخیره شد.');
        document.getElementById('w2-tab-'+this.view)?.focus();
      });
      this.root.append(form);
    }
    async mutate(resource,payload,feedback,submit) {
      const job=this.job;
      this.pendingJob=job;
      const form=submit.form;
      const controls=form?[...form.elements]:[submit];
      const initiallyDisabled=controls.map(control=>control.disabled);
      controls.forEach(control=>control.disabled=true);
      feedback.textContent='در حال ثبت درخواست…';
      try {
        const report=await this.json(resource,payload);
        validReport(report,job);
        const next=payload.expected_revision+1;
        requireResponse(report.source.fingerprint===payload.expected_source_fingerprint &&
          (resource==='-finding-review'
            ? report.schema_version===findingSchema && report.revision===next && Array.isArray(report.finding_changes)
            : resource==='-review'
            ? report.revision===next && report.quality.review.status==='reviewed'
            : report.revision===next || report.revision===payload.expected_revision));
        return report;
      } catch (error) {
        feedback.textContent=error.status===409
          ?'نسخه یا منبع تغییر کرده، یا عملیات برای این گزارش مجاز نیست. نسخهٔ جاری را بررسی کنید؛ ویرایش شما حفظ شده است.'
          :'ثبت تأیید نشد. '+error.message;
        feedback.classList.add('w2-warning');
        return null;
      } finally {
        this.pendingJob=null;
        controls.forEach((control,i)=>control.disabled=initiallyDisabled[i]);
      }
    }
  }
  globalThis.StudioIntelligence=StudioIntelligence;
  if (typeof module!=='undefined') module.exports={validateRead,validateRegion,writePayload,interval,clock,sourceSlice};
})();
