'use strict';
let assistantView=null,assistantLoad=false,assistantPending=false,assistantTimer,assistantDraft='',assistantError='';
let assistantFollow=null,assistantQuestion='',assistantMedia='',assistantClip=null,assistantScroll=0;
const assistantEndpoint=()=>'/api/jobs/'+activeJob.id+'/meeting-assistant';
const assistantBusy=task=>['queued','running','cancelling'].includes(task?.status);
const assistantActive=()=>panelOpen&&!reading&&panelMode==='assistant'&&screenName==='document';
const assistantSpeaker={
  unknown:'گوینده نامشخص',ambiguous:'انتساب نامطمئن',overlap:'هم‌پوشانی گویندگان'
};

function resetAssistant(){
  clearTimeout(assistantTimer);
  assistantClip?.abort();assistantClip=null;
  if(assistantMedia)URL.revokeObjectURL(assistantMedia);
  assistantMedia='';assistantView=null;assistantLoad=false;assistantPending=false;
  assistantDraft='';assistantError='';assistantFollow=null;assistantQuestion='';assistantScroll=0;
}

function openAssistant(){
  if(popup.open)popup.close();
  assistantView=null;assistantError='';
  toolbar();drawPanel();refreshAssistant();
  $('#assistant-question')?.focus({preventScroll:true});
}

function refreshAssistantSources(){
  const binding=assistantView?.binding;
  if(!assistantActive()||!binding)return;
  const reportChanged=!report.historical && report.data &&
    ((report.report?.revision??null)!==binding.report_revision ||
     (report.report?.report_id??null)!==binding.report_id);
  const speakersChanged=speakerView?.latest_revision &&
    speakerView.latest_revision!==binding.speaker_revision;
  if(reportChanged||speakersChanged){
    assistantView={...assistantView,binding:null,turns:assistantView.turns.map(turn=>({...turn,historical:true}))};
    updateAssistant();
    refreshAssistant();
  }
}

async function refreshAssistant({bottom=false}={}){
  if(assistantLoad||!activeJob?.id)return;
  const generation=epoch;
  assistantLoad=true;clearTimeout(assistantTimer);
  try{
    const view=await json(assistantEndpoint());
    if(generation!==epoch||view.job_id!==activeJob?.id)return;
    const end=assistantBusy(assistantView?.task)&&!assistantBusy(view.task);
    assistantView=view;assistantError='';
    if(end||!assistantBusy(view.task)&&view.task.status!=='idle')assistantQuestion='';
    if(assistantBusy(view.task))assistantTimer=setTimeout(()=>refreshAssistant(),650);
    if(assistantActive())updateAssistant(bottom||end);
  }catch(error){
    if(generation===epoch){
      assistantError=error.message;
      if(assistantActive())updateAssistant();
    }
  }finally{if(generation===epoch)assistantLoad=false;}
}

function citationLocator(turn,group,index){return turn.id+':'+group+':'+index;}

function citationMarkup(turn,citation,group,index){
  const locator=citationLocator(turn,group,index);
  const labels=citation.speakers.map(s=>s.label||'گویندهٔ '+digits(s.ordinal));
  const attribution=citation.speaker_state==='single'?labels.join('، '):
    [assistantSpeaker[citation.speaker_state],...labels].filter(Boolean).join(' · ');
  const sourceTag=citation.report_revision?'گزارش نسخهٔ '+digits(citation.report_revision):'رونوشت';
  return '<figure class="assistant-cite"><figcaption>'+mixedText(attribution||'گوینده نامشخص')+'<span>'+
    mixedText(Number.isFinite(citation.start)?stamp(citation.start):'بدون زمان')+'</span></figcaption>'+
    '<blockquote>'+mixedText(citation.quote)+'</blockquote><footer><small>'+esc(sourceTag)+'</small>'+
    (!turn.historical?'<span>'+ib('assistant-context','دیدن پیرامون شاهد','doc',locator)+
      (Number.isFinite(citation.start)?ib('assistant-audio','پخش شاهد','play',locator):'')+'</span>':'')+
    '</footer></figure>';
}

function assistantTurn(turn){
  const {answer:reply}=turn;
  const provenance=turn.historical?'پاسخ مربوط به نسخهٔ پیشین':({
    reviewed:'یافتهٔ بازبینی‌شده',finding_history:'سوابق یافته‌ها',transcript:'گزیدهٔ جلسه',
    insufficient:'شاهد کافی پیدا نشد',clarify:'نیاز به توضیح بیشتر'
  }[reply.kind]||'پاسخ');
  return '<article class="assistant-turn" data-turn="'+esc(turn.id)+'"><p class="assistant-user">'+
    mixedText(turn.question)+'</p><div class="assistant-answer">'+
    '<div class="assistant-status">'+ico('assistant')+'<strong>'+esc(provenance)+'</strong></div>'+
    '<p class="assistant-note">'+mixedText(reply.note)+'</p>'+
    reply.groups.map((group,i)=>'<section class="assistant-group">'+
      (group.text?'<small>'+esc(group.label)+'</small><p>'+mixedText(group.text)+'</p>':'')+
      (group.fields.length?'<dl>'+group.fields.map(([label,value])=>'<div><dt>'+esc(label)+'</dt><dd>'+mixedText(value)+'</dd></div>').join('')+'</dl>':'')+
      group.citations.map((citation,index)=>citationMarkup(turn,citation,i,index)).join('')+'</section>').join('')+
    '<div class="assistant-answer-actions">'+ib('assistant-copy','رونوشت پاسخ با شواهد','doc',turn.id)+
    (turn.historical?btn('assistant-regen','پرسیدن از نسخهٔ جاری','history',turn.id):
      reply.anchors.length?btn('assistant-follow','پرسش پیگیری','back',turn.id):'')+
    '</div></div></article>';
}

function drawAssistant(container){
  container.innerHTML='<section class="assistant-ui"><header><p>از منابع جاری این جلسه بپرسید و پاسخ را کنار شاهدش بخوانید.</p>'+
    '<div id="assistant-history-control"></div></header><div id="assistant-log" role="log" aria-label="گفت‌وگو با دستیار"></div>'+
    '<div id="assistant-task" role="status" aria-live="polite"></div><form id="assistant-form">'+
    '<div id="assistant-follow"></div><label class="sr-only" for="assistant-question">پرسش دربارهٔ جلسه</label>'+
    '<textarea id="assistant-question" rows="2" maxlength="400" placeholder="مثلاً دربارهٔ یکی از تصمیم‌ها بپرسید…" required></textarea>'+
    '<button class="primary" type="submit">پرسیدن '+ico('back')+'</button></form></section>';
  $('#assistant-question').value=assistantDraft;
  updateAssistant();
  const log=$('#assistant-log');
  log.scrollTop=assistantScroll;
  log.addEventListener('scroll',()=>{assistantScroll=log.scrollTop;},{passive:true});
  if(!assistantView&&!assistantError)refreshAssistant();
}

function updateAssistant(bottom=false){
  const log=$('#assistant-log'), form=$('#assistant-form');
  if(!log||!form)return;
  const view=assistantView, busy=assistantPending||assistantBusy(view?.task);
  const previous=log.scrollTop;
  const content=view?.turns.length?view.turns.map(assistantTurn).join(''):
    view?.suggestions.length?'<div class="assistant-starters"><strong>از کجا شروع کنیم؟</strong>'+
    view.suggestions.map((q,i)=>btn('assistant-suggest',q,'back',i)).join('')+'</div>':'';
  const pending=assistantQuestion&&busy?'<p class="assistant-user">'+mixedText(assistantQuestion)+'</p>':'';
  const sequence=JSON.stringify([view?.turns.map(turn=>[turn.id,turn.historical]),view?.suggestions,pending]);
  if(log.dataset.sequence!==sequence){log.innerHTML=content+pending;log.dataset.sequence=sequence;}
  $('#assistant-history-control').innerHTML=view?.turns.length?ib('assistant-clear','پاک کردن گفت‌وگو','trash'):'';
  const task=view?.task;
  const state=assistantError||(!view?'در حال باز کردن گفت‌وگو…':
    task?.status==='cancelling'?'در حال توقف پاسخ…':busy?'در حال بررسی شواهد همین جلسه…':
    task?.status==='cancelled'?'پاسخ لغو شد.':task?.status==='failed'?'پاسخ ذخیره نشد. منبع را دوباره بررسی کنید.':
    task?.notice==='native_fallback'?'گزیده‌های مرتبط آماده‌اند. مرور تکمیلی محلی در دسترس نبود.':'');
  $('#assistant-task').innerHTML=(state?'<p>'+esc(state)+'</p>':'')+
    (assistantBusy(task)&&task.status!=='cancelling'?btn('assistant-cancel','لغو پاسخ','close'):'');
  $('#assistant-follow').innerHTML=assistantFollow?'<small>پرسش پیگیری '+ib('assistant-unfollow','حذف اشارهٔ پیگیری','close')+'</small>':'';
  form.querySelector('button[type=submit]').disabled=busy||!view?.binding;
  if(bottom)log.lastElementChild?.scrollIntoView({block:'start'});
  else log.scrollTop=previous;
}

async function askAssistant(question,previous=null){
  if(assistantPending||assistantBusy(assistantView?.task)||!question.trim())return;
  const generation=epoch;
  assistantPending=true;assistantError='';assistantQuestion=question;
  updateAssistant(true);
  try{
    const result=await json(assistantEndpoint(),{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question,previous})});
    if(generation!==epoch)return;
    assistantView.task=result;assistantPending=false;assistantFollow=null;assistantDraft='';
    if($('#assistant-question'))$('#assistant-question').value='';
    if(!assistantBusy(result))assistantQuestion='';
    await refreshAssistant({bottom:true});
  }catch(error){
    if(generation===epoch){assistantError=error.message;assistantQuestion='';}
  }finally{
    if(generation===epoch){assistantPending=false;updateAssistant();}
  }
}

async function openAssistantCitation(locator,play){
  const [id,group,index]=locator.split(':');
  const turn=assistantView?.turns.find(row=>row.id===id);
  if(!turn||turn.historical)return;
  const cited=turn.answer.groups[group].citations[index];
  const generation=epoch;
  const path=assistantEndpoint()+'-citation?turn='+id+'&group='+group+'&citation='+index;
  const verified=await json(path);
  if(generation!==epoch)return;
  const region=source?.regions.find(r=>r.id===verified.region.id&&r.text===verified.region.text);
  if(!region||region.id!==cited.region_id||!region.text.includes(cited.quote)||
     source.revision!==verified.source.draft_revision||activeJob.transcript?.result_id!==verified.source.transcript_id)
    return notice('منبع تغییر کرده است. آخرین نسخه را باز کنید.');
  if(play){
    const bytes=await (await api(path+'&audio=1')).blob();
    if(generation!==epoch)return;
    if(assistantMedia)URL.revokeObjectURL(assistantMedia);
    assistantMedia=URL.createObjectURL(bytes);
  }
  showReader(region.id);
  if(play&&reading){
    audio.src=assistantMedia;attachAudio();await ensureMetadata();
    if(generation!==epoch||!reading||region.end>audio.duration+.001)return;
    assistantClip?.abort();
    assistantClip=new AbortController();
    const signal=assistantClip.signal;
    audio.currentTime=region.start;await audio.play();
    const stop=()=>{if(audio.currentTime>=region.end)audio.pause();};
    audio.addEventListener('timeupdate',stop,{signal});
    audio.addEventListener('pause',()=>assistantClip.abort(),{signal,once:true});
  }
}

function assistantCopy(turn){
  const lines=[turn.question,turn.historical?'پاسخ مربوط به نسخهٔ پیشین':'پاسخ',turn.answer.note];
  for(const group of turn.answer.groups){
    if(group.text)lines.push(group.label,group.text);
    for(const [label,value] of group.fields)lines.push(label+' — '+value);
    for(const citation of group.citations){
      lines.push('«'+citation.quote+'» ['+citation.region_id+(Number.isFinite(citation.start)?' · '+stamp(citation.start):'')+
        (citation.report_revision?' · گزارش '+digits(citation.report_revision):' · رونوشت')+']');
    }
  }
  const binding=turn.binding;
  lines.push('نسخهٔ رونوشت '+digits(binding.source.draft_revision)+' · نشانی منبع '+binding.source.fingerprint);
  if(binding.speaker_revision)lines.push('نسخهٔ انتساب گویندگان '+digits(binding.speaker_revision));
  return navigator.clipboard.writeText(lines.join('\n')).then(()=>notice('پاسخ و شواهد کپی شد.'));
}

document.addEventListener('input',event=>{if(event.target.id==='assistant-question')assistantDraft=event.target.value;});
document.addEventListener('submit',event=>{
  if(event.target.id!=='assistant-form')return;
  event.preventDefault();
  const prior=assistantFollow||[...assistantView?.turns||[]].reverse().find(turn=>!turn.historical)?.id||null;
  askAssistant($('#assistant-question').value,prior);
});
document.addEventListener('click',async event=>{
  const b=event.target.closest('button[data-act^=assistant-]');
  if(!b)return;
  const id=b.dataset.val,turn=assistantView?.turns.find(row=>row.id===id);
  const generation=epoch;
  try{
    switch(b.dataset.act){
      case 'assistant-suggest':return askAssistant(assistantView.suggestions[Number(id)]);
      case 'assistant-regen':if(turn)return askAssistant(turn.question);
        break;
      case 'assistant-follow':assistantFollow=id;updateAssistant();$('#assistant-question').focus();break;
      case 'assistant-unfollow':assistantFollow=null;updateAssistant();break;
      case 'assistant-copy':if(turn)await assistantCopy(turn);break;
      case 'assistant-context':case 'assistant-audio':return await openAssistantCitation(id,b.dataset.act==='assistant-audio');
      case 'assistant-cancel':
        await json(assistantEndpoint()+'-cancel',{method:'POST'});
        if(generation===epoch)return refreshAssistant();
        break;
      case 'assistant-clear':menu('پاک کردن گفت‌وگو','<p class="panel-note">فقط پرسش‌ها و پاسخ‌های این جلسه پاک می‌شوند.</p>'+
        btn('assistant-confirm-clear','پاک کردن گفت‌وگو','close','','primary'));break;
      case 'assistant-confirm-clear':
        await json(assistantEndpoint(),{method:'DELETE'});
        if(generation===epoch){assistantFollow=null;popup.close();return refreshAssistant();}
        break;
    }
  }catch(error){if(generation===epoch)notice(error.message);}
});
window.addEventListener('focus',()=>{if(assistantActive())refreshAssistant();});
