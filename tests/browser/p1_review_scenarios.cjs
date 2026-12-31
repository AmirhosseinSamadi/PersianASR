const assert = require('node:assert/strict');

module.exports = async function run({
  mode,base,open,click,has,byText,remote,evaluate,size,shot,until,
}) {
  const reportRoute=base+'/meeting-intelligence';
  const dialog='dialog.w2-dialog[open]';
  const value=async (selector,text,property='value',event='input')=>evaluate(`(()=>{
    const field=document.querySelector(${JSON.stringify(selector)});
    field[${JSON.stringify(property)}]=${JSON.stringify(text)};
    field.dispatchEvent(new Event(${JSON.stringify(event)},{bubbles:true}));
  })()`);
  const read=async()=> {
    const response=await remote(reportRoute);
    assert.equal(response.status,200);
    return response.json;
  };
  const saved=async rev=>until(async()=> {
    const data=await read();
    return data.report.revision===rev&&await evaluate('!document.querySelector("dialog.w2-dialog[open]") && !document.querySelector("#intelligence button:disabled[data-review-action]")')&&data;
  },'persisted revision '+rev);
  const row=(id,command)=>'[data-fact="'+id+'"] [data-review-action="'+command+'"]';
  const formInput=(type,number)=>dialog+' form '+type+':nth-of-type('+number+')';
  const setLabel=async (label,text)=>evaluate(`(()=>{
    const field=[...document.querySelectorAll(${JSON.stringify(dialog+' label')})]
      .find(node=>node.querySelector('span')?.textContent===${JSON.stringify(label)});
    if(!field)throw new Error('Missing field '+${JSON.stringify(label)});
    const control=field.querySelector('input,textarea');
    control.value=${JSON.stringify(text)};
    control.dispatchEvent(new Event('input',{bubbles:true}));
  })()`);
  const add=async(kind,text,region,extras={})=>{
    await click('[data-add-finding="'+kind+'"]');
    await has(dialog,'شواهد از متن جلسه');
    await setLabel('متن گزاره',text);
    for (const [label,content] of Object.entries(extras)) await setLabel(label,content);
    await value(dialog+' fieldset select',String(region),'value','change');
    await byText('پیوست متن انتخاب‌شده یا تمام بخش',dialog);
    await has(dialog+' .w11-evidence-list','پشتیبان');
  };
  const selected=async()=> {
    assert(await evaluate('document.querySelector("#intelligence").closest("[dir]")?.dir==="rtl" || document.documentElement.dir==="rtl"'));
  };
  const find=(report,text)=>report.facts.find(f=>f.text===text);
  const affirm=async fact=>click(row(fact.id,'accept'));
  const question='آیا پیمانکار می‌تواند نسخهٔ قدیمی را بخواند؟';
  await size(1440,900);
  if(mode==='p1-native' || mode==='p1-native-restart'){
    await open('تمرین توسعه | تعاونی و توافق در دو ناحیه');
    let data=await read();
    assert.equal(data.report.generation.provider.simulated,false);
    if(mode==='p1-native-restart'){
      assert.equal(data.report.revision,6);
      assert.equal(data.report.quality.review.status,'reviewed');
      await has('.w2-context','گزارش نهایی');
      console.log('PASS eligible archived native-origin review reopened in a fresh Studio');
      return;
    }
    const original=data.report;
    await click(row('f-3-1','replace'));
    await setLabel('متن گزاره','جعبه‌های سبک در قفسهٔ کنار در بمانند.');
    await value(dialog+' fieldset select','1','value','change');
    await byText('پیوست متن انتخاب‌شده یا تمام بخش',dialog);
    await byText('ذخیرهٔ اصلاح',dialog);
    data=await saved(2);
    const corrected=find(data.report,'جعبه‌های سبک در قفسهٔ کنار در بمانند.');
    assert.equal(corrected.evidence.length,2);
    assert.equal(data.finding_review[corrected.id].original_fact_id,'f-3-1');
    await affirm(corrected);
    data=await saved(3);
    await click(row('f-4-1','accept'));
    data=await saved(4);
    await click(row('f-5-1','accept'));
    data=await saved(5);
    await byText('نهایی‌کردن گزارش');
    await click(dialog+' input[type=checkbox]');
    await byText('تأیید نهایی این نسخه',dialog);
    data=await saved(6);
    assert.equal(data.report.quality.review.status,'reviewed');
    assert.deepEqual(data.report.generation,original.generation);
    assert.equal(data.finding_review[corrected.id].authorship,'human');
    assert.equal(data.finding_review['f-4-1'].authorship,'machine');
    assert.equal(data.finding_review['f-4-1'].disposition,'accepted');
    assert.deepEqual((await remote(reportRoute+'?revision=1')).json.report,original);
    await shot('p1-native-origin-final-1440x900');
    await byText('منشأ و سابقه','[data-fact="f-4-1"]');
    await has(dialog,'Qwen/Qwen3-4B');
    await has(dialog,'نسخهٔ ثبت اولیه');
    await shot('p1-native-origin-provenance-1440x900');
    await byText('بستن',dialog);
    await size(390,844,true);
    await shot('p1-native-origin-final-mobile-390x844');
    console.log('PASS copied native-origin synthetic W3.8 report corrected, explicitly accepted and finalized');
    return;
  }
  if(mode==='p1-review'){
    await open('جلسهٔ بدون عنوان');
    await selected();
    await has('[data-fact="ai-condition"]','پیشنهاد هوش مصنوعی');
    await shot('p1-ai-draft-1440x900');
    const original=await read();
    await click(row('ai-condition','accept'));
    let data=await saved(2);
    assert.deepEqual(data.views.decisions.conditional,['ai-condition']);
    assert.equal(data.finding_review['ai-condition'].disposition,'accepted');
    await has('[data-fact="ai-condition"]','تأیید انسانی');
    await click(row('ai-wrong','reject'));
    await setLabel('دلیل رد (اختیاری)','پیشنهاد در متن رد شده است.');
    await byText('ثبت رد گزاره',dialog);
    data=await saved(3);
    assert.equal(data.finding_review['ai-wrong'].disposition,'rejected');
    assert(!data.report.facts.some(f=>f.id==='ai-wrong'));

    await add('confirmed_decision','ثبت برخط جایگزین دفتر کاغذی شد.',3);
    await byText('ثبت گزاره',dialog);
    data=await saved(4);
    const decision=find(data.report,'ثبت برخط جایگزین دفتر کاغذی شد.');
    assert(decision.evidence[0].quote.includes('ثبت برخط را تصویب کردند'));
    assert.equal(data.finding_review[decision.id].authorship,'human');

    await size(390,844,true);
    await add('action_commitment','پیمانه فهرست را آماده می‌کند.',4,{
      'عبارت دقیق مسئول (اختیاری)':'پیمانه','عبارت دقیق موعد (اختیاری)':'تا شنبه',
    });
    await shot('p1-mobile-authoring-390x844');
    await byText('ثبت گزاره',dialog);
    data=await saved(5);
    const commitment=find(data.report,'پیمانه فهرست را آماده می‌کند.');
    assert.equal(commitment.owner.text,'پیمانه');
    assert.equal(commitment.deadline.text,'تا شنبه');
    await click('[data-fact="'+commitment.id+'"] .w2-citation');
    await has('.w2-drawer blockquote','پیمانه آشکارا پذیرفت');
    await shot('p1-mobile-evidence-390x844');
    await byText('بستن','.w2-drawer');

    await size(1440,900);
    await click(row('ai-action','replace'));
    await setLabel('متن گزاره','مهسا رسید را می‌فرستد.');
    await setLabel('عبارت دقیق مسئول (اختیاری)','مسئول بی‌شاهد');
    await byText('ذخیرهٔ اصلاح',dialog);
    await has(dialog+' [role="status"]','باید در شاهد');
    await setLabel('عبارت دقیق مسئول (اختیاری)','مهسا');
    await setLabel('عبارت دقیق موعد (اختیاری)','تا چهارشنبه');
    await byText('ذخیرهٔ اصلاح',dialog);
    data=await saved(6);
    const corrected=find(data.report,'مهسا رسید را می‌فرستد.');
    assert.equal(data.finding_review[corrected.id].original_fact_id,'ai-action');
    assert.equal(data.finding_review[corrected.id].authorship,'human');
    assert.equal(corrected.deadline.text,'تا چهارشنبه');
    await add('open_question',question,5);
    await byText('ثبت گزاره',dialog);
    data=await saved(7);
    assert.equal(find(data.report,question).state,'open');

    const source={expected_revision:7,expected_source_fingerprint:data.report.source.fingerprint};
    const invalid=structuredClone(commitment);
    delete invalid.id;
    invalid.evidence[0].quote='شاهد جعلی خارج از منبع';
    const tampered=await remote(reportRoute+'-finding-review',{
      ...source,operations:[{op:'add',fact:invalid}],
    });
    assert.equal(tampered.status,400);
    const stale=await remote(reportRoute+'-finding-review',{
      ...source,expected_revision:6,operations:[{op:'accept',target_fact_id:corrected.id}],
    });
    assert.equal(stale.status,409);
    assert.equal((await read()).report.revision,7);
    await shot('p1-corrected-ledger-1440x900');
    await byText('ردها و اصلاح‌ها');
    await has(dialog,'پیشنهاد در متن رد شده است.');
    await shot('p1-rejected-history-1440x900');
    await evaluate(`[...document.querySelectorAll(${JSON.stringify(dialog+' li')})]
      .find(x=>x.textContent.includes("ارسال بیرونی تصویب شد.")).querySelector("button").click()`);
    await has('.w2-main','ارسال بیرونی تصویب شد.');
    await click('[data-fact="ai-wrong"] .w2-citation');
    await has('.w2-inspector blockquote','پیشنهاد ارسال پرونده به محیط بیرونی رد شد.');
    const historic=await remote(reportRoute+'?revision=1');
    assert.deepEqual(historic.json.report,original.report);
    console.log('PASS AI draft, conditional acceptance, rejection, human authoring, exact evidence, safe correction, unsupported evidence, stale write, historic inspection');
    return;
  }
  await open('آزمون نهایی انسانی');
  if(mode==='p1-restart'){
    const restored=await read();
    assert.equal(restored.report.revision,6);
    assert.equal(restored.report.quality.review.status,'reviewed');
    assert.equal(restored.report.facts.length,2);
    assert(Object.values(restored.finding_review).every(item=>item.disposition==='accepted'));
    await has('.w2-context','بازبینی‌شده');
    await has('.w2-main',question);
    await shot('p1-reopened-final-1440x900');
    console.log('PASS reviewed W1.1 reopened across a fresh Studio process and browser profile');
    return;
  }
  const legacy=await read();
  assert.equal(legacy.report.revision,2);
  assert.equal(legacy.report.quality.review.status,'reviewed');
  await add('open_question',question,5);
  await evaluate(`document.querySelector(${JSON.stringify(formInput('input[type=checkbox]',1))})?.click()`);
  if(!await evaluate(`document.querySelector(${JSON.stringify(dialog+' input[type=checkbox]')}).checked`)){
    await click(dialog+' input[type=checkbox]');
  }
  await byText('ثبت گزاره',dialog);
  let data=await saved(3);
  assert.equal(data.report.quality.review.status,'needs_review');
  assert(Object.values(data.finding_review).every(item=>item.disposition==='pending'));
  await affirm(data.report.facts[0]);
  data=await saved(4);
  await affirm(data.report.facts[1]);
  data=await saved(5);
  await byText('نهایی‌کردن گزارش');
  await click(dialog+' input[type=checkbox]');
  await byText('تأیید نهایی این نسخه',dialog);
  data=await saved(6);
  await has('.w2-context','بازبینی‌شده');
  assert.equal(data.report.quality.review.status,'reviewed');
  assert.deepEqual(data.report.finding_changes,[]);
  assert.deepEqual((await remote(reportRoute+'?revision=2')).json.report,legacy.report);
  await shot('p1-final-1440x900');
  await size(390,844,true);
  await shot('p1-final-mobile-390x844');
  console.log('PASS W1 opened, explicit new revision from an approved report, individual acceptance, explicit finalization, old approval intact');
};
