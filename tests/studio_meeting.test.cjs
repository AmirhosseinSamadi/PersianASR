const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const source=fs.readFileSync(require('node:path').join(__dirname,'../src/persianasr/meeting.js'),'utf8');
function element(tag='div') {
  return {tag,children:[],events:{},value:'',disabled:false,textContent:'',
    append(x){this.children.push(x);},replaceChildren(){this.children=[];},
    focus(){this.focused=true;},setAttribute(k,v){this[k]=v;},addEventListener(k,f){this.events[k]=f;}};
}
function descendants(node) {
  return node.children.flatMap(child=>[child,...descendants(child)]);
}
function harness(api,sessionStorage) {
  const nodes=new Map(),get=id=>{if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);};
  const context={sessionStorage,document:{createElement:element},setTimeout:()=>1,confirm:()=>true};vm.createContext(context);vm.runInContext(source,context);
  const evidence=[];const ui=new context.StudioMeetingSummary(get,api,id=>evidence.push(id));
  return {ui,get,evidence,content:()=>descendants(get('meeting-content'))};
}
function report() {
  return {provider:{provider:'test',model:'mock',revision:'1',simulated:true},review_status:'unreviewed',revision:1,source_fingerprint:'abc',executive_summary:'<img src=x onerror=alert(1)>',main_topics:[{text:'موضوع',support:'unsupported',evidence:[]}],decisions:[{text:'تصمیم',support:'referenced',evidence:[{region_id:'r1',quote:'نقل‌قول'}]}],action_items:[{text:'کار',support:'unsupported',evidence:[],responsible_person:null,due_date:null}],warnings:['warning']};
}
test('renders safe text, mock identity, nullable fields and evidence navigation',async()=>{
  const b=harness(async()=>({json:async()=>({report:report(),blocker:'No provider',source_changed:false})}));
  await b.ui.load('job');const children=b.content();
  assert(children.some(x=>x.textContent.includes('SIMULATED TEST')));
  assert(children.some(x=>x.textContent.includes('<img')));
  assert(children.some(x=>x.textContent.includes('نامشخص')));
  children.find(x=>x.className==='source-link').events.click();assert.deepEqual(b.evidence,['r1']);
});
test('manual review sends exact revision and stale source disables edits and evidence',async()=>{
  const calls=[];let stale=false;
  const b=harness(async(path,options)=>{calls.push({path,options});return {json:async()=>({report:report(),source_changed:stale})};});
  await b.ui.load('job');let children=b.content();
  children.find(x=>x.type==='checkbox').checked=true;
  await children.at(-1).events.click();assert.equal(JSON.parse(calls[1].options.body).revision,1);assert.equal(JSON.parse(calls[1].options.body).review_status,'reviewed');
  stale=true;await b.ui.load('job',true);children=b.content();
  assert(children.at(-1).disabled);assert(children.find(x=>x.tag==='textarea').disabled);
  assert(children.find(x=>x.className==='source-link').disabled);
});
test('late response never overwrites a different selected job',async()=>{
  let resolve;const b=harness(path=>path.includes('/old/')?new Promise(r=>resolve=r):Promise.resolve({json:async()=>({report:null,blocker:'new'})}));
  const old=b.ui.load('old');await b.ui.load('new');resolve({json:async()=>({report:report()})});await old;
  assert.equal(b.content().length,0);assert.equal(b.get('meeting-status').textContent,'new');
});
test('save conflict retains locally edited report text',async()=>{
  const b=harness(async(path,options)=>{if(options)throw new Error('409 conflict');return {json:async()=>({report:report()})};});
  await b.ui.load('job');const children=b.content(),editor=children.find(x=>x.tag==='textarea');
  editor.value='local edit';editor.events.input();
  await children.at(-1).events.click();assert.equal(editor.value,'local edit');assert.equal(children.find(x=>x.className==='form-feedback').textContent,'409 conflict');
});
test('generation is explicitly disabled in Studio markup and mock cannot be selected',()=>{
  const html=fs.readFileSync(require('node:path').join(__dirname,'../src/persianasr/studio.html'),'utf8');
  assert.match(html,/id="meeting-generate"[^>]*disabled/);assert.match(html,/src="\/meeting.js"/);
  assert(!source.includes('provider=mock'));
});


test('opt-in generation shows real identity, progress and cancellation without mock transport',async()=>{
  const calls=[];const b=harness(async(path,options)=>{
    calls.push({path,options});
    return {json:async()=>path.endsWith('/meeting-analysis')?{status:'running',stage:'analyzing',batch:1,total_batches:2}:{report:null,generation_available:true,model:'Qwen3-4B'}};
  });
  await b.ui.load('job');assert.equal(b.get('meeting-generate').disabled,false);
  assert.equal(b.get('meeting-generate').title,'Qwen3-4B');
  await b.ui.generate();await b.ui.poll('job');
  assert(b.get('meeting-status').textContent.includes('1/2'));
  assert.equal(b.get('meeting-cancel').disabled,false);
  await b.get('meeting-cancel').events.click();
  assert(calls.some(c=>c.path.endsWith('/meeting-report')&&c.options?.method==='POST'));
  assert(calls.some(c=>c.path.endsWith('/meeting-cancel')&&c.options?.method==='POST'));
});

test('unsaved report edits prevent regeneration from replacing local text',async()=>{
  const calls=[];const b=harness(async(path,options)=>{calls.push({path,options});return {json:async()=>({report:report(),generation_available:true,model:'Qwen'})};});
  await b.ui.load('job');const editor=b.content().find(x=>x.tag==='textarea');
  editor.value='local changed content';editor.events.input();await b.ui.generate();
  assert.equal(editor.value,'local changed content');assert(!calls.some(c=>c.options?.method==='POST'));
});

test('evidence-first findings survive editor saves and reviewed reports disable generation',async()=>{
  const value=report();value.review_status='reviewed';
  value.findings=[{finding_id:'f1',kind:'tentative',verification:'requires_human_review',text:'اگر آماده شد',reason:'conditional',evidence:[{region_id:'r1',quote:'اگر آماده شد'}],superseded_by:[]}];
  const calls=[];const b=harness(async(path,options)=>{calls.push({path,options});return {json:async()=>({report:value,generation_available:true,model:'Qwen'})};});
  await b.ui.load('job');assert.equal(b.get('meeting-generate').disabled,true);
  const children=b.content();
  assert(children.some(x=>x.tag==='details'));
  assert(children.some(x=>x.textContent==='اگر آماده شد'));
  await children.at(-1).events.click();const saved=calls.find(c=>c.options?.method==='PUT');
  assert.equal(JSON.parse(saved.options.body).findings[0].verification,'requires_human_review');
});

test('sentence evidence and untimed overflow stay navigable while diagnostics remain separate',async()=>{
  const value=report();value.synthesis_status='draft';
  const refs=Array.from({length:11},(_,i)=>({region_id:'u'+i,quote:'شاهد '+i}));
  value.summary_evidence=[{text:'جملهٔ خلاصه',support:'referenced',evidence:refs}];
  const b=harness(async()=>({json:async()=>({report:value,source_regions:refs.map(e=>({id:e.region_id,start:null,end:null,text:e.quote}))})}));
  await b.ui.load('job');const children=b.content();
  const sources=children.find(x=>x.tag==='details'&&x.children[0]?.textContent==='شواهد جمله‌های خلاصه');
  const overflow=sources.children.find(x=>x.tag==='details');
  assert.equal(overflow.children[0].textContent,'مشاهدهٔ شواهد (۱۱)');
  overflow.children.at(-1).events.click();assert.deepEqual(b.evidence,['u10']);
  const notes=children.find(x=>x.tag==='details'&&x.children[0]?.textContent==='جزئیات فنی');
  assert(notes.children.some(x=>x.textContent==='warning'));
  assert.equal(overflow.children.filter(x=>x.tag==='button').length,11);
  assert.equal(children.find(x=>x.tag==='textarea').value,value.executive_summary);
});

test('reopening failed analysis retains error and the existing report with manual editing',async()=>{
  const b=harness(async()=>({json:async()=>({report:report(),generation_available:true,blocker:'generic notice',analysis:{status:'failed',error:'RAM headroom below 2 GiB'}})}));
  await b.ui.load('job');
  assert(b.get('analysis-error-text').textContent.includes('RAM headroom below 2 GiB'));
  assert(b.get('meeting-status').textContent.includes('حافظهٔ کافی'));
  assert(b.get('meeting-status').textContent.includes('حفظ'));
  assert.equal(b.get('meeting-cancel').disabled,true);
  assert.equal(b.content().find(x=>x.tag==='textarea').disabled,false);
});

test('analysis stages are readable Persian and stale-source warning remains authoritative',async()=>{
  const b=harness(async()=>({json:async()=>({report:report(),source_changed:true,analysis:{status:'failed',error:'old error'}})}));
  await b.ui.load('job');
  assert(b.get('meeting-status').textContent.includes('متن منبع تغییر'));
  assert(!b.get('meeting-status').textContent.includes('old error'));
  assert(b.ui.analysisMessage({status:'running',stage:'checking_synthesis'}).includes('اعتبارسنجی'));
  assert(b.ui.analysisMessage({status:'running',stage:'extracting_facts',batch:1,total_batches:2}).includes('1/2'));
});

test('generation outcome and user review are separate, including edited fallback origin',async()=>{
  const value=report();value.provider.simulated=false;value.synthesis_status='edited_needs_review';value.review_status='edited';
  const b=harness(async()=>({json:async()=>({report:value,generation_synthesis_status:'fallback_needs_review'})}));
  await b.ui.load('job');let text=b.content().map(x=>x.textContent).join('\n');
  assert.match(text,/منشأ گزارش: نسخهٔ محافظه‌کارانه/);assert.match(text,/نسخهٔ ویرایش‌شده/);assert.match(text,/نیازمند بازبینی انسانی/);
  const labels=b.ui.reportLabels({...value,synthesis_status:'draft',review_status:'needs_review'},'draft').join('\n');
  assert.match(labels,/پیش‌نویس پذیرفته‌شده در بررسی خودکار/);assert.match(labels,/تأیید انسانی نیست/);
  const reviewed=b.ui.reportLabels({...value,review_status:'reviewed'},'fallback_needs_review').join('\n');
  assert.match(reviewed,/بازبینی انسانی ثبت‌شده توسط کاربر/);assert.match(reviewed,/تأیید مستقل کیفیت فارسی نیست/);
  assert(!reviewed.includes('نیازمند بازبینی انسانی'));
  assert(b.ui.reportLabels(value,null).some(s=>s.includes('منشأ تولید در دسترس نیست')));
});

test('concise diagnostics precede summary, preserve raw warnings and never enter save payload',async()=>{
  const value=report();value.warnings=["topic coverage incomplete: g0; explicit uncertainty/condition lost; required source numbers/alternatives omitted: g9 values=6",'<script>bad</script>'];
  const calls=[];const b=harness(async(path,options)=>{calls.push({path,options});return {json:async()=>({report:value,generation_synthesis_status:'fallback_needs_review'})};});
  await b.ui.load('job');const c=b.content();
  assert(c.some(x=>x.textContent.includes('پوشش برخی موضوع')));assert(c.some(x=>x.textContent.includes('تردید، شرط')));assert(c.some(x=>x.textContent.includes('عددها یا احتمال')));
  const notes=c.find(x=>x.tag==='details'&&x.children[0]?.textContent==='جزئیات فنی');
  assert(c.indexOf(notes)<c.findIndex(x=>x.textContent==='خلاصهٔ مدیریتی'));
  assert(notes.children.some(x=>x.textContent==='<script>bad</script>'));
  await c.at(-1).events.click();const body=JSON.parse(calls.find(x=>x.options?.method==='PUT').options.body);
  assert(!('generation_synthesis_status' in body));assert.equal(body.warnings[1],'<script>bad</script>');
});

test('plain claim editing preserves references and keeps unknown owners unset', async()=>{
  const calls=[];
  const b=harness(async(path,options)=>{calls.push(options);return {json:async()=>({report:report()})};});
  await b.ui.load('job');
  const text=b.content().find(x=>x['aria-label']==='متن تصمیم ۱');
  text.value='ویرایش آزمایشی تصمیم';text.events.input();
  await b.content().at(-1).events.click();
  const saved=JSON.parse(calls.find(c=>c?.method==='PUT').body);
  assert.deepEqual(saved.decisions[0].evidence,report().decisions[0].evidence);
  assert.equal(saved.decisions[0].text,text.value);
  assert.equal(saved.review_status,'edited');
  assert.equal(saved.action_items[0].responsible_person,null);
});
test('empty summary or invalid structured edit never sends a revision',async()=>{
  const writes=[];
  const b=harness(async(path,options)=>{if(options)writes.push(options);return {json:async()=>({report:report()})};});
  await b.ui.load('job');const c=b.content();
  const editor=c.find(x=>x.tag==='textarea');editor.value='  ';
  await c.at(-1).events.click();assert(editor.focused);
  editor.value='متن';const advanced=c.find(x=>x.dir==='ltr'&&x.tag==='textarea');advanced.value='{';
  await c.at(-1).events.click();assert(advanced.focused);assert.equal(writes.length,0);
  assert(b.ui.reportLabels({...report(),provider:{simulated:false}},'evidence_composed').some(s=>s.includes('نثر پیشنهادی پذیرفته نشد')));
});
test('same-tab recovery binds local text to the report, source and revision',async()=>{
  const saved=new Map();
  const store={getItem:k=>saved.get(k)??null,setItem:(k,v)=>saved.set(k,v),removeItem:k=>saved.delete(k)};
  const value={...report(),report_id:'report-1'};
  const api=async()=>({json:async()=>({report:value})});
  const first=harness(api,store);await first.ui.load('job');
  const editor=first.content().find(x=>x['aria-label']==='ویرایش خلاصهٔ مدیریتی');
  editor.value='ویرایش محلی';editor.events.input();
  const reopened=harness(api,store);await reopened.ui.load('job');
  assert(reopened.ui.reportDirty);
  assert.equal(reopened.content().find(x=>x.tag==='textarea').value,'ویرایش محلی');
  assert(!reopened.content().find(x=>x.type==='checkbox').checked);
  value.revision+=1;
  const newer=harness(api,store);await newer.ui.load('job');
  assert.equal(newer.content().find(x=>x.tag==='textarea').value,value.executive_summary);
  assert(newer.content().find(x=>x.readOnly).value.includes('ویرایش محلی'));
});
