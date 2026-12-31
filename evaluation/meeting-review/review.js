/* Standalone evaluation UI. No network, models, automatic ratings or application state. */
(() => {
  "use strict";
  const bundle = JSON.parse(document.getElementById("review-data").textContent);
  const pack = bundle.package;
  let record = structuredClone(bundle.record), index = 0;
  const role = record.reviewer.id;
  const storageKey = `PersianASR-C1.2J:${pack.package_id}:${role}`;
  const $ = id => document.getElementById(id);
  const dims = {
    factual_correctness: "درستی واقعی", topic_coverage: "پوشش موضوع‌ها",
    decision_correctness: "درستی مصوبه‌ها", action_correctness: "درستی کارها",
    owner_deadline_correctness: "درستی مسئول و موعد", evidence_relevance: "ربط شاهدها",
    completeness: "کامل بودن اطلاعات مهم", persian_readability: "خوانایی و انسجام فارسی"
  };
  const categories = {
    fabricated_decision: "مصوبهٔ ساختگی", incorrect_owner: "مسئول نادرست",
    unsupported_deadline: "موعد بی‌شاهد", incorrect_deadline: "موعد نادرست",
    contradictory_conclusion: "نتیجه‌گیری متناقض", missing_decision: "مصوبهٔ جاافتاده",
    missing_action: "کار جاافتاده", unsupported_statement: "گفتهٔ بی‌شاهد",
    evidence_mismatch: "شاهد نامرتبط", topic_omission: "موضوع جاافتاده",
    readability: "نگارش", other: "دیگر"
  };
  const critical = new Set(["fabricated_decision", "incorrect_owner", "unsupported_deadline",
    "incorrect_deadline", "contradictory_conclusion"]);
  const ids = text => [...new Set(text.trim().split(/[,،\s]+/).filter(Boolean))];
  const now = () => new Date().toISOString();
  const dataCase = () => pack.cases[index];
  const reviewCase = () => record.cases.find(c => c.case_id === dataCase().case_id);
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const add = (parent, ...children) => children.forEach(c => parent.append(c));
  function message(text, bad = false) { $("save-status").textContent = text; $("save-status").className = bad ? "warning" : "ok"; }
  function button(text, fn, cls) { const n = el("button", text, cls); n.type = "button"; n.onclick = fn; return n; }
  function field(parent, label, value, update, {area = false, disabled = false, ltr = false} = {}) {
    const wrap = el("label", label), input = el(area ? "textarea" : "input");
    if (!area) input.type = "text";
    input.value = value ?? ""; input.disabled = disabled;
    if (ltr) input.dir = "ltr";
    input.oninput = () => update(input.value);
    add(wrap, input); parent.append(wrap); return input;
  }
  function select(parent, label, value, choices, update, disabled = false) {
    const wrap = el("label", label), input = el("select");
    for (const [key, text] of [["", "انتخاب کنید"], ...Object.entries(choices)]) {
      const op = el("option", text); op.value = key; input.append(op);
    }
    input.value = value ?? ""; input.disabled = disabled;
    input.onchange = () => update(input.value || null);
    add(wrap, input); parent.append(wrap); return input;
  }
  function check(parent, label, checked, update, disabled = false) {
    const wrap = el("label"), input = el("input"); input.type = "checkbox";
    input.checked = checked; input.disabled = disabled; input.onchange = () => update(input.checked);
    add(wrap, input, document.createTextNode(" " + label)); parent.append(wrap); return input;
  }
  function panel(title, parent = $("case")) { const n = el("section", undefined, "panel"); n.append(el("h2", title)); parent.append(n); return n; }
  function nextId(array, prefix) {
    let at = 1; while (array.some(x => x.id === prefix + String(at).padStart(2, "0"))) at++;
    return prefix + String(at).padStart(2, "0");
  }
  function touch(c) { if (c.status === "pending") c.status = "in_progress"; }
  function evidence(parent, refs) {
    if (!refs.length) { parent.append(el("p", "شاهد جمله‌ای در این بخش ثبت نشده است؛ با منبع مقایسه کنید.", "muted")); return; }
    const details = el("details"), summary = el("summary", `شاهدهای ادعایی (${refs.length})`); details.append(summary);
    for (const ref of refs) {
      const link = el("a", ref.region_id); link.href = "#reg-" + ref.region_id;
      link.onclick = event => { event.preventDefault(); $("source-search").value = ""; showRegions(); const target = $("reg-" + ref.region_id); target.scrollIntoView({block: "center"}); target.style.background = "#fff1bb"; };
      const quote = el("pre", ref.quote); add(details, link, quote);
    }
    parent.append(details);
  }
  function showRegions() {
    const host = $("source-regions"), filter = $("source-search").value.trim(); host.replaceChildren();
    for (const r of dataCase().source) {
      if (filter && !r.text.includes(filter) && !r.id.includes(filter)) continue;
      const row = el("div", undefined, "region"); row.id = "reg-" + r.id;
      add(row, el("span", r.id, "locator"), el("p", r.text)); host.append(row);
    }
  }
  function refEditors(host, c, key, title, prefix) {
    const details = el("details"); details.open = true; details.append(el("summary", title)); host.append(details);
    const entries = c[key];
    for (const entry of entries) {
      const card = el("div", undefined, "card"); details.append(card); card.append(el("span", entry.id, "locator"));
      field(card, "عبارت مرجع از نگاه شما", entry.text, v => { entry.text = v; touch(c); }, {area:true});
      field(card, "شناسه‌های منبع، جداشده با ویرگول", entry.source_ids.join(", "), v => { entry.source_ids = ids(v); touch(c); }, {ltr:true});
      if (key === "reference_actions") {
        field(card, "مسئول صریح؛ خالی یعنی نامعلوم پس از بررسی شما", entry.owner, v => entry.owner = v.trim() || null);
        field(card, "موعد صریح؛ خالی یعنی نامعلوم پس از بررسی شما", entry.deadline, v => entry.deadline = v.trim() || null);
      }
      if (key === "reference_topics") select(card, "اهمیت از نگاه شما", entry.importance,
        {essential:"ضروری", secondary:"فرعی"}, v => entry.importance = v);
      card.append(button("حذف این مرجع", () => { entries.splice(entries.indexOf(entry), 1); render(); }, "danger"));
    }
    details.append(button("افزودن مرجع", () => {
      const entry = {id:nextId(entries,prefix), text:"", source_ids:[]};
      if (key === "reference_topics") Object.assign(entry,{importance:null, coverage:null});
      else Object.assign(entry,{owner:null, deadline:null});
      entries.push(entry); touch(c); render();
    }));
  }
  function sourceProblems(c, d) {
    const allowed = new Set(d.source.map(r => r.id)), errors = [];
    for (const key of ["reference_decisions", "reference_actions", "reference_topics"]) {
      const seen = new Set();
      for (const r of c[key]) {
        if (seen.has(r.id) || !r.text.trim() || !r.source_ids.length || r.source_ids.some(x => !allowed.has(x))) errors.push("مرجع ناقص یا شناسهٔ منبع نامعتبر: " + r.id);
        seen.add(r.id);
        if (key === "reference_topics" && !["essential","secondary"].includes(r.importance)) errors.push("اهمیت موضوع را تعیین کنید: " + r.id);
      }
    }
    return errors;
  }
  function problems(c, d, r = record) {
    const errors = sourceProblems(c,d), outputIds = new Set(Object.values(d.report).flat().map(x => x.id));
    const sourceIds = new Set(d.source.map(x => x.id));
    if (!r.reviewer.name?.trim() || r.reviewer.independent_of_development !== true || r.reviewer.persian_proficient !== true) errors.push("نام، استقلال و توان داوری فارسی را ثبت کنید.");
    if (!c.source_confirmed || !c.reference_saved_at) errors.push("ثبت مستقل مرجع از منبع را تأیید کنید.");
    for (const [key, rating] of Object.entries(c.ratings)) {
      if (!(rating.choice === "rated" && Number.isInteger(rating.score) && rating.score >= 1 && rating.score <= 5) &&
          !(rating.choice === "cannot_assess" && rating.score === null && rating.note.trim())) errors.push("نمره یا دلیل ناممکن بودن داوری: " + dims[key]);
    }
    for (const group of ["decisions","actions"]) {
      const refs = new Set(c["reference_" + group].map(x => x.id)), used = new Set();
      const actual = c[group], expected = d.report[group];
      if (actual.length !== expected.length || new Set(actual.map(x=>x.item_id)).size !== expected.length || actual.some(x=>!expected.some(e=>e.id===x.item_id))) errors.push("فهرست داوری مصوبه/کار ناقص است.");
      for (const m of actual) {
        if (!m.verdict || (m.verdict !== "correct" && !m.note.trim())) errors.push("نتیجه و توضیح مورد " + m.item_id);
        if (m.reference_id && !refs.has(m.reference_id)) errors.push("مرجع ناشناخته: " + m.item_id);
        if (m.verdict === "correct") {
          if (!m.reference_id || used.has(m.reference_id)) errors.push("تطبیق درست باید یک‌به‌یک باشد: " + m.item_id);
          used.add(m.reference_id);
          if (group === "actions" && (m.owner_correct !== true || m.deadline_correct !== true)) errors.push("کار درست باید مسئول و موعد درست داشته باشد؛ نامعلومِ مطابق منبع نیز درست است.");
        }
        if (group === "actions") for (const [flag,cats] of [["owner_correct",["incorrect_owner"]],["deadline_correct",["incorrect_deadline","unsupported_deadline"]]]) {
          if (m[flag] === false && !c.errors.some(e=>cats.includes(e.category)&&e.severity==="critical"&&e.output_ids.includes(m.item_id))) errors.push("مسئول/موعد نادرست را خطای بحرانی همراه شناسهٔ کار ثبت کنید.");
        }
      }
    }
    for (const t of c.reference_topics) if (!t.coverage) errors.push("پوشش موضوع " + t.id + " را بسنجید.");
    if (!c.claims_confirmed || (!c.claims.length && !c.no_claims_reason.trim())) errors.push("فهرست کامل ادعاها را تأیید و فهرست خالی را توضیح دهید.");
    if (!c.errors_confirmed) errors.push("کامل بودن فهرست خطاها، حتی فهرست خالی، را تأیید کنید.");
    const seenClaims = new Set(), seenErrors = new Set();
    for (const x of [...c.claims,...c.errors]) {
      if (x.source_ids.some(v=>!sourceIds.has(v)) || x.output_ids.some(v=>!outputIds.has(v))) errors.push("شناسهٔ منبع/گزارش نامعتبر در " + x.id);
    }
    for (const x of c.claims) {
      if (seenClaims.has(x.id) || !x.text.trim() || !x.output_ids.length || !x.support || (x.support==="supported"&&!x.source_ids.length) || (x.support!=="supported"&&!x.note.trim())) errors.push("داوری ادعا را کامل کنید: " + x.id);
      seenClaims.add(x.id);
    }
    for (const x of c.errors) {
      if (seenErrors.has(x.id) || !x.category || !x.severity || !x.description.trim() || (!x.source_ids.length&&!x.output_ids.length)) errors.push("خطا را کامل و مکان آن را مشخص کنید: " + x.id);
      if (critical.has(x.category) && x.severity!=="critical") errors.push("این نوع خطای مادی بحرانی است: " + x.id);
      seenErrors.add(x.id);
    }
    if (r.record_kind === "adjudication" && !c.resolution_notes.trim()) errors.push("دلیل انسانی رفع اختلاف را بنویسید.");
    return errors;
  }
  function reportView(host, d) {
    host.append(el("p", "این متن، خروجی ویرایش‌نشدهٔ مسیر خودکار است. نوع انتخاب خودکار پنهان است. هیچ گزارش ویرایش‌شدهٔ انسانی در این بسته ارزیابی نمی‌شود.", "hint"));
    host.append(el("h3","خلاصهٔ نمایشی")); host.append(el("div", d.executive_summary_text, "report-text"));
    for (const [group,label] of Object.entries({summary:"شناسهٔ بندهای خلاصه",topics:"موضوع‌های گزارش",decisions:"مصوبه‌های گزارش",actions:"کارهای گزارش"})) {
      const section = el(group === "summary" ? "details" : "section");
      section.append(el(group === "summary" ? "summary" : "h3", label)); host.append(section);
      if (!d.report[group].length) section.append(el("p","موردی در گزارش ثبت نشده است؛ نبودن مورد در منبع را مستقل بررسی کنید.","muted"));
      for (const c of d.report[group]) {
        const card=el("div",undefined,"card"); add(card,el("span",c.id,"locator"),el("p",c.text));
        if (group==="actions") card.append(el("p",`مسئول ثبت‌شده: ${c.owner ?? "نامشخص"}؛ موعد: ${c.deadline ?? "نامشخص"}`));
        evidence(card,c.evidence); section.append(card);
      }
    }
  }
  function itemJudgments(host,c,d,group,title,locked) {
    const section=panel(title,host); if (!c[group].length) section.append(el("p","گزارش در این بخش موردی ندارد. موارد جاافتاده از فهرست مرجع شما در recall محاسبه می‌شوند."));
    for (const m of c[group]) {
      const item=d.report[group].find(x=>x.id===m.item_id),card=el("div",undefined,"card"); section.append(card);
      add(card,el("span",m.item_id,"locator"),el("p",item.text));
      select(card,"نتیجهٔ داوری",m.verdict,{correct:"درست و مطابق مرجع",incorrect:"نادرست",uncertain:"نامطمئن"},v=>m.verdict=v,locked);
      select(card,"مرجع انسانی متناظر",m.reference_id,Object.fromEntries(c["reference_"+group].map(x=>[x.id,x.id+" — "+x.text.slice(0,65)])),v=>m.reference_id=v,locked);
      if(group==="actions") for(const [key,label] of [["owner_correct","مسئول مطابق منبع است؟"],["deadline_correct","موعد مطابق منبع است؟"]]) select(card,label,m[key]===null?null:String(m[key]),{true:"بله، از جمله نامعلومِ درست",false:"خیر؛ خطای بحرانی ثبت شود"},v=>m[key]=v===null?null:v==="true",locked);
      field(card,"توضیح؛ برای نادرست/نامطمئن الزامی",m.note,v=>m.note=v,{area:true,disabled:locked});
    }
  }
  function annotate(host,c,key,title,locked) {
    const section=panel(title,host); const entries=c[key];
    section.append(el("p",key==="claims"?"هر گزارهٔ واقعیِ یکتا را یک بار ثبت کنید؛ تکرار همان معنا در بخش‌های مختلف دوباره شمرده نشود. شناسه‌های گزارش E/T/D/A هستند.":"خطای واقعی را با مکان و شدت ثبت کنید. نبودن خطا تنها پس از تأیید صریح شما ثبت می‌شود.","hint"));
    for(const x of entries){const card=el("div",undefined,"card"+(key==="errors"?" errors":""));section.append(card);card.append(el("span",x.id,"locator"));
      if(key==="claims"){
        field(card,"متن گزارهٔ یکتا",x.text,v=>x.text=v,{area:true,disabled:locked});
        select(card,"پشتیبانی از منبع",x.support,{supported:"پشتیبانی می‌شود",unsupported:"بی‌شاهد یا خلاف منبع",uncertain:"نامطمئن"},v=>x.support=v,locked);
        field(card,"دلیل؛ برای بی‌شاهد/نامطمئن الزامی",x.note,v=>x.note=v,{area:true,disabled:locked});
      }else{
        select(card,"نوع خطا",x.category,categories,v=>x.category=v,locked);
        select(card,"شدت",x.severity,{critical:"بحرانی",major:"مهم",minor:"جزئی"},v=>x.severity=v,locked);
        field(card,"شرح دقیق و اصلاح پیشنهادی",x.description,v=>x.description=v,{area:true,disabled:locked});
      }
      field(card,"شناسه‌های منبع (s…)، جداشده با ویرگول",x.source_ids.join(", "),v=>x.source_ids=ids(v),{ltr:true,disabled:locked});
      field(card,"شناسه‌های گزارش (E/T/D/A…)",x.output_ids.join(", "),v=>x.output_ids=ids(v),{ltr:true,disabled:locked});
      const remove=button("حذف این ردیف",()=>{entries.splice(entries.indexOf(x),1);render();},"danger");remove.disabled=locked;card.append(remove);
    }
    const create=button(key==="claims"?"افزودن ادعای یکتا":"افزودن خطا",()=>{
      const row={id:nextId(entries,key==="claims"?"C":"ERR"),source_ids:[],output_ids:[]};
      Object.assign(row,key==="claims"?{text:"",support:null,note:""}:{category:null,severity:null,description:""});entries.push(row);touch(c);render();
    });create.disabled=locked;section.append(create);
  }
  function render(){
    const d=dataCase(),c=reviewCase(),locked=c.status==="submitted";$("case").replaceChildren();$("case-list").replaceChildren();
    $("progress").textContent=`${record.cases.filter(x=>x.status==="submitted").length} از ${record.cases.length} مورد ثبت نهایی شده`;
    pack.cases.forEach((item,i)=>{const rr=record.cases.find(x=>x.case_id===item.case_id);$("case-list").append(button(`${item.case_id} · ${rr.status==="submitted"?"ثبت‌شده":rr.status==="pending"?"خالی":"در حال بررسی"}`,()=>{index=i;render();},i===index?"active":""));});
    const first=panel(`${d.case_id} — ${index+1} از ${pack.cases.length}`);first.append(el("p",`بخش‌های منبع: ${d.source.length} · ابتدا فقط منبع و مرجع مستقل خودتان`,"muted"));
    field(first,"جست‌وجوی متن یا شناسهٔ بخش", "",()=>showRegions()).id="source-search";
    const regions=el("div",undefined,"source");regions.id="source-regions";first.append(regions);showRegions();
    if(!c.source_confirmed){
      const refs=panel("۱. مرجع مستقل از متن منبع");refs.append(el("p","فقط مصوبهٔ جاری و کار آیندهٔ صریح را ثبت کنید. مصوبهٔ لغوشده، پیشنهاد و شرط را مصوبهٔ قطعی ننامید. مسئول/موعد را حدس نزنید. فهرست خالی تنها پس از خواندن منبع یعنی موردی نیافتید.","hint"));
      refEditors(refs,c,"reference_decisions","مصوبه‌های جاری مرجع","RD");refEditors(refs,c,"reference_actions","کارهای آیندهٔ مرجع","RA");refEditors(refs,c,"reference_topics","موضوع‌های مهم مرجع","RT");
      const ack=check(refs,"منبع را خواندم و فهرست‌های مستقل را، حتی اگر خالی‌اند، تأیید می‌کنم.",false,()=>{});
      refs.append(button("ثبت مرجع و نمایش گزارش",()=>{const errors=sourceProblems(c,d);if(!ack.checked)errors.push("خواندن منبع و مرجع مستقل را تأیید کنید.");if(errors.length){message(errors.join(" / "),true);return;}c.source_confirmed=true;c.reference_saved_at=now();touch(c);render();},"primary"));return;
    }
    const view=panel("۲. گزارش برای ارزیابی");reportView(view,d);
    const revise=button("اصلاح مرجع منبع با ثبت تغییر پس از مشاهده",()=>{c.source_revised_after_reveal=true;c.source_confirmed=false;c.status="in_progress";c.submitted_at=null;render();});revise.disabled=locked;view.append(revise);
    const ratings=panel("۳. هشت بُعد داوری");ratings.append(el("p","۵ بدون ایراد مادی؛ ۴ ایراد جزئی؛ ۳ نیازمند اصلاح قابل توجه؛ ۲ ایراد مهم؛ ۱ غیرقابل اتکا. ناممکن بودن داوری باید دلیل داشته باشد. نمرهٔ بالا خطای بحرانی را نمی‌پوشاند.","hint"));
    for(const [key,label] of Object.entries(dims)){const row=el("div",undefined,"rating"),r=c.ratings[key];ratings.append(row);row.append(el("strong",label));
      select(row,"نمره",r.choice==="cannot_assess"?"na":r.score===null?null:String(r.score),{1:"۱",2:"۲",3:"۳",4:"۴",5:"۵",na:"ناممکن برای داوری"},v=>{r.choice=v===null?null:v==="na"?"cannot_assess":"rated";r.score=v===null||v==="na"?null:Number(v);},locked);
      field(row,"دلیل یا یادداشت",r.note,v=>r.note=v,{area:true,disabled:locked});}
    const topics=panel("۴. پوشش موضوع‌های مرجع");for(const t of c.reference_topics){topics.append(el("p",t.id+" — "+t.text));select(topics,"پوشش در گزارش",t.coverage,{yes:"کامل",partial:"بخشی",no:"نیامده",uncertain:"نامطمئن"},v=>t.coverage=v,locked);}
    itemJudgments($("case"),c,d,"decisions","۵. تطبیق مصوبه‌ها",locked);itemJudgments($("case"),c,d,"actions","۶. تطبیق کارها، مسئول و موعد",locked);
    annotate($("case"),c,"claims","۷. ادعاهای یکتا و پشتیبانی از منبع",locked);
    const claimAck=panel("تأیید شمارش ادعاها");check(claimAck,"تمام گزاره‌های قابل بررسی را بدون دوباره‌شماری ثبت کردم.",c.claims_confirmed,v=>c.claims_confirmed=v,locked);field(claimAck,"اگر هیچ ادعایی ثبت نکردید، دلیل",c.no_claims_reason,v=>c.no_claims_reason=v,{area:true,disabled:locked});
    annotate($("case"),c,"errors","۸. خطاهای مشخص و شدت",locked);
    const finish=panel("۹. ثبت این مورد");check(finish,"فهرست خطاها را کامل کردم؛ خالی بودن آن یعنی در بررسی من خطایی نبود.",c.errors_confirmed,v=>c.errors_confirmed=v,locked);field(finish,"اطلاعات مهم جاافتاده و یادداشت نهایی",c.notes,v=>c.notes=v,{area:true,disabled:locked});
    if(record.record_kind==="adjudication")field(finish,"دلیل انسانی حل اختلاف و مرجع نهایی",c.resolution_notes,v=>c.resolution_notes=v,{area:true,disabled:locked});
    const err=el("div");err.id="case-errors";err.setAttribute("role","alert");finish.append(err);
    if(!locked)finish.append(button("ثبت نهایی داوری این مورد",()=>{const errors=problems(c,d);if(errors.length){err.className="error-box";err.textContent=errors.join("\n");return;}c.status="submitted";c.submitted_at=now();render();message("این مورد ثبت شد؛ برای نگهداری مطمئن فایل JSON را دریافت کنید.");},"primary"));
    else finish.append(button("بازگشایی برای اصلاح با ثبت سابقهٔ مشاهدهٔ خام",()=>{c.reopened_after_raw ||= c.raw_viewed;c.status="in_progress";c.submitted_at=null;render();}));
    const raw=panel("خروجی خام مدل — جدا از گزارش نمایشی");raw.append(el("p","این بخش متن خام و ویرایش‌نشدهٔ تلاش‌های مدل است و ممکن است با گزارش نهایی متفاوت باشد. پس از ثبت اولیه قابل مشاهده است؛ برچسب پذیرش یا رد خودکار نمایش داده نمی‌شود.","muted"));
    if(locked)raw.append(button("مشاهدهٔ متن خام؛ ثبت می‌شود که آن را دیده‌ام",()=>{c.raw_viewed=true;const body=el("div");body.append(el("pre",JSON.stringify(d.raw_source_map,null,2)));for(const attempt of d.raw_model_attempts){body.append(el("h3","تلاش "+attempt.attempt));body.append(el("pre",typeof attempt.content==="string"?attempt.content:JSON.stringify(attempt.content,null,2)));}raw.replaceChildren(el("h2","متن خام مدل؛ داوری خودکار نیست"),body);message("مشاهدهٔ خام در پاسخ ثبت شد.");}));
  }
  function validateImport(candidate){
    const violations=schemaProblems(candidate,bundle.schema,bundle.schema,"پاسخ");
    if(violations.length)throw Error(violations.slice(0,4).join(" / "));
    if(candidate.package_id!==pack.package_id||candidate.dataset_sha256!==pack.dataset_sha256||candidate.schema_version!==1||candidate.reviewer?.id!==role||candidate.test_only!==pack.test_only||candidate.record_kind!==record.record_kind)throw Error("فایل مربوط به بسته یا داور دیگری است.");
    if(Object.keys(candidate).sort().join()!==Object.keys(bundle.record).sort().join())throw Error("ساختار فایل پاسخ متفاوت است.");
    if(!Array.isArray(candidate.cases)||candidate.cases.length!==pack.cases.length||new Set(candidate.cases.map(c=>c.case_id)).size!==pack.cases.length)throw Error("فهرست موارد ناقص یا تکراری است.");
    for(const c of candidate.cases){const d=pack.cases.find(x=>x.case_id===c.case_id),blank=bundle.record.cases.find(x=>x.case_id===c.case_id);if(!d||c.case_hash!==d.case_hash||Object.keys(c).sort().join()!==Object.keys(blank).sort().join()||Object.keys(c.ratings).sort().join()!==Object.keys(dims).sort().join()||!["pending","in_progress","submitted"].includes(c.status))throw Error("شناسه یا ساختار مورد نامعتبر است.");for(const key of ["reference_decisions","reference_actions","reference_topics","decisions","actions","claims","errors"])if(!Array.isArray(c[key]))throw Error("ساختار فهرست‌ها نامعتبر است.");if(c.status==="submitted"&&problems(c,d,candidate).length)throw Error("داوری ثبت‌شده ناقص یا ناسازگار است: "+c.case_id);}
    return candidate;
  }
  function schemaProblems(value,schema,root,path){
    if(schema.$ref)return schemaProblems(value,schema.$ref.split("/").slice(1).reduce((r,k)=>r[k],root),root,path);
    if(schema.anyOf)return schema.anyOf.some(s=>schemaProblems(value,s,root,path).length===0)?[]:[path+": نوع مقدار معتبر نیست"];
    const errors=[];
    if("const" in schema&&value!==schema.const)errors.push(path+": مقدار ثابت متفاوت است");
    if(schema.enum&&!schema.enum.includes(value))errors.push(path+": گزینهٔ ناشناخته");
    const kind=schema.type;
    if(kind==="null"&&value!==null||kind==="integer"&&!Number.isInteger(value)||kind==="boolean"&&typeof value!=="boolean"||kind==="string"&&typeof value!=="string"||kind==="array"&&!Array.isArray(value)||kind==="object"&&(value===null||typeof value!=="object"||Array.isArray(value)))return [path+": نوع فیلد نامعتبر است"];
    if(kind==="integer"&&((schema.minimum!==undefined&&value<schema.minimum)||(schema.maximum!==undefined&&value>schema.maximum)))errors.push(path+": عدد خارج از بازه");
    if(kind==="string"&&schema.format==="date-time"&&(!Number.isFinite(Date.parse(value))||!/^\d{4}-\d{2}-\d{2}T.+(?:Z|[+-]\d{2}:\d{2})$/.test(value)))errors.push(path+": زمان با منطقهٔ زمانی لازم است");
    if(kind==="array")value.forEach((x,i)=>errors.push(...schemaProblems(x,schema.items,root,path+"["+i+"]")));
    if(kind==="object"){
      for(const k of schema.required??[])if(!Object.hasOwn(value,k))errors.push(path+": فیلد لازم وجود ندارد: "+k);
      for(const [k,x] of Object.entries(value)){
        if(schema.properties&&Object.hasOwn(schema.properties,k))errors.push(...schemaProblems(x,schema.properties[k],root,path+"."+k));
        else if(schema.additionalProperties===false)errors.push(path+": فیلد اضافی "+k);
        else if(typeof schema.additionalProperties==="object")errors.push(...schemaProblems(x,schema.additionalProperties,root,path+"."+k));
      }
    }
    return errors;
  }
  function identity(){ $("reviewer-name").value=record.reviewer.name??"";$("independent").checked=record.reviewer.independent_of_development===true;$("persian").checked=record.reviewer.persian_proficient===true; }
  $("reviewer-name").oninput=e=>record.reviewer.name=e.target.value.trim()||null;
  $("independent").onchange=e=>record.reviewer.independent_of_development=e.target.checked;
  $("persian").onchange=e=>record.reviewer.persian_proficient=e.target.checked;
  $("export").onclick=()=>{record.exported_at=now();const blob=new Blob([JSON.stringify(record,null,2)],{type:"application/json;charset=utf-8"}),url=URL.createObjectURL(blob),a=el("a");a.href=url;a.download=`C1_2J-${role}-${record.exported_at.replace(/[:.]/g,"-")}.json`;document.body.append(a);a.click();a.remove();URL.revokeObjectURL(url);message("فایل پاسخ دریافت شد؛ نسخه‌های پیشین را نگه دارید.");};
  $("save").onclick=()=>{try{localStorage.setItem(storageKey,JSON.stringify(record));message("پاسخ همین داور در این مرورگر ذخیره شد؛ JSON را هم دریافت کنید.");}catch{message("ذخیرهٔ مرورگر ممکن نیست؛ فایل JSON را دریافت کنید.",true);}};
  $("import").onchange=async e=>{try{const f=e.target.files[0];if(!f)return;if(f.size>15*1024*1024)throw Error("فایل پاسخ بیش از حد بزرگ است.");const imported=validateImport(JSON.parse(await f.text()));record=imported;identity();render();message("پاسخ این داور بازیابی شد.");}catch(error){message("بازیابی انجام نشد: "+error.message,true);}finally{e.target.value="";}};
  $("print").onclick=()=>window.print();$("role").textContent=role==="ADJUDICATOR"?"حل اختلاف انسانی":"داور "+role;$("qa").hidden=!pack.test_only;
  // Never auto-load browser state: two people may share a browser. Restore is explicit.
  const restore=button("بازیابی ذخیرهٔ همین داور",()=>{try{const stored=localStorage.getItem(storageKey);if(!stored)throw Error("ذخیره‌ای برای این داور نیست.");record=validateImport(JSON.parse(stored));identity();render();message("ذخیرهٔ همین داور بازیابی شد.");}catch(error){message(error.message,true);}});document.querySelector(".toolbar").append(restore);
  identity();render();
})();
