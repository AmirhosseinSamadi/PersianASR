const assert = require('node:assert/strict');
const {readFile} = require('node:fs/promises');
const {join} = require('node:path');

module.exports = async function run({
  mode,base,open,click,has,byText,remote,evaluate,size,shot,until,cdp,output,job,
}) {
  const route=base+'/meeting-reviewed-summary';
  const canonical=base+'/meeting-intelligence';
  const tab='#w2-tab-summary';
  const form='dialog.w2-dialog[open]';
  const rejected='گزارش خام در کانال عمومی منتشر می‌شود';
  const question='نسخهٔ نمونه در چه تاریخی بایگانی می‌شود؟';
  const read=async(routeName=route)=>{
    const response=await remote(routeName);
    assert.equal(response.status,200);
    return response.json;
  };
  const saved=async(routeName,revision)=>until(async()=>{
    const document=await read(routeName);
    return (document.report?.revision??document.version?.revision)===revision&&document;
  },'persisted revision '+revision);
  const approve=async()=>{
    await byText('بازبینی ترکیب');
    await click(form+' input[type=checkbox]');
    await byText('تأیید و آماده‌کردن دریافت',form);
    await has('.w36-summary','ترکیب بازبینی‌شده');
  };
  const download=async revision=>{
    await byText('دریافت گزارش فارسی');
    return until(async()=>{
      try {return await readFile(join(output,job+'-reviewed-summary-'+revision+'.md'),'utf8');}
      catch(error) {if(error.code!=='ENOENT') throw error;return false;}
    },'reviewed Markdown download');
  };
  await size(1440,900);
  await cdp('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:output});
  await open('نشست آزمون و آموزش و پشتیبانی');
  await click(tab);
  if(mode==='w36-restart'){
    await has('.w36-summary','ترکیب بازبینی‌شده');
    await has('[data-summary-section=questions]',question);
    assert.equal((await read()).version.revision,4);
    const original=await read(route+'?summary=2');
    assert(original.historical && original.version.review_of===1);
    await shot('w36-restarted-1440x900');
    console.log('PASS current and historical reviewed summaries reopened in a fresh Studio');
    return;
  }
  await has('.w36-summary','پیش‌نویس ترکیبی');
  assert.equal((await read()).version.method,'native_context_selection');
  assert.equal((await remote(route+'-export?summary=1')).status,409);
  await has('[data-summary-section=executive]','تأیید کتبی واحد ایمنی');
  await has('[data-summary-section=actions]','موعد: نامشخص');
  await has('[data-summary-section=topics]','حریم داده و آزمون');
  await has('[data-summary-section=topics]','آموزش و راهنما');
  await has('[data-summary-section=topics]','پشتیبانی و زمان‌بندی');
  assert(!await evaluate("document.querySelector('.w36-summary').textContent.includes("+JSON.stringify(rejected)+")"));
  await click('[data-summary-section=executive] .w2-citation');
  await has('.w2-inspector blockquote','تصویب کردند');
  await shot('w36-executive-evidence-1440x900');
  await byText('بستن','.w2-inspector');
  await size(390,844,true);
  await click('[data-summary-section=topics] .w36-context button');
  await has('.w2-drawer','گزیدهٔ متن');
  await until(()=>evaluate('Boolean(document.querySelector(".w2-drawer blockquote"))'),'literal source drawer');
  await shot('w36-mobile-context-390x844');
  await byText('بستن','.w2-drawer');
  await size(1440,900);
  await approve();
  const reviewed=await saved(route,2);
  assert.equal(reviewed.version.review_of,1);
  const nativeText=await download(2);
  assert(nativeText.includes('## خلاصهٔ مدیریتی') && nativeText.includes('## نمایهٔ شواهد'));
  assert(!nativeText.includes(rejected));
  await shot('w36-reviewed-1440x900');

  // Change the underlying approved report through the ordinary P1 controls, then regenerate.
  await click('[data-add-finding="open_question"]');
  await evaluate(`(()=>{
    const form=document.querySelector(${JSON.stringify(form)}).querySelector('form');
    form.querySelector('textarea').value=${JSON.stringify(question)};
    const select=form.querySelector('fieldset select');
    select.value="34";
    select.dispatchEvent(new Event('change'));
    form.querySelector('input[type=checkbox]').click();
  })()`);
  await byText('پیوست متن انتخاب‌شده یا تمام بخش',form);
  await byText('ثبت گزاره',form);
  const pending=await saved(canonical,4);
  await has('.w36-summary','گزارش مبنا تغییر کرده است.');
  assert(!(await read()).can_generate);
  const newId=pending.report.finding_changes[0].fact_id;
  await click('#w2-tab-ledger');
  await click('[data-fact="'+newId+'"] [data-review-action=accept]');
  await saved(canonical,5);
  await byText('نهایی‌کردن گزارش');
  await click(form+' input[type=checkbox]');
  await byText('تأیید نهایی این نسخه',form);
  await saved(canonical,6);
  await click(tab);
  await byText('ترکیب گزارش');
  await has('[data-summary-section=questions]',question);
  assert.equal((await read()).version.method,'evidence_composed');
  await approve();
  await saved(route,4);
  const updated=await download(4);
  assert(updated.includes(question) && !updated.includes(rejected));
  await shot('w36-regenerated-1440x900');

  await click('#w2-history');
  await byText('نسخهٔ ۳',form);
  await has('.w36-summary','نسخهٔ تاریخی');
  assert.equal((await read(route+'?revision=3')).version.revision,2);
  assert(!(await read(route+'?revision=3')).can_generate);
  await shot('w36-history-1440x900');
  console.log('PASS six sections, exact mobile/desktop citations, review and export, invalidation, regeneration and historical navigation');
};
