const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const source=fs.readFileSync(require('node:path').join(__dirname,'../src/persianasr/meeting.js'),'utf8');
function element(tag='div') {
  return {tag,children:[],events:{},value:'',disabled:false,textContent:'',
    append(x){this.children.push(x);},replaceChildren(){this.children=[];},
    setAttribute(){},addEventListener(k,f){this.events[k]=f;}};
}
function harness(api) {
  const nodes=new Map(),get=id=>{if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);};
  const context={document:{createElement:element},setTimeout:()=>1,confirm:()=>true};vm.createContext(context);vm.runInContext(source,context);
  const evidence=[];const ui=new context.StudioMeetingSummary(get,api,id=>evidence.push(id));
  return {ui,get,evidence};
}
function report() {
  return {provider:{provider:'test',model:'mock',revision:'1',simulated:true},review_status:'unreviewed',revision:1,source_fingerprint:'abc',executive_summary:'<img src=x onerror=alert(1)>',main_topics:[{text:'موضوع',support:'unsupported',evidence:[]}],decisions:[{text:'تصمیم',support:'referenced',evidence:[{region_id:'r1',quote:'نقل‌قول'}]}],action_items:[{text:'کار',support:'unsupported',evidence:[],responsible_person:null,due_date:null}],warnings:['warning']};
}
test('renders safe text, mock identity, nullable fields and evidence navigation',async()=>{
  const b=harness(async()=>({json:async()=>({report:report(),blocker:'No provider',source_changed:false})}));
  await b.ui.load('job');const children=b.get('meeting-content').children;
  assert(children.some(x=>x.textContent.includes('SIMULATED TEST')));
  assert(children.some(x=>x.textContent.includes('<img')));
  assert(children.some(x=>x.textContent.includes('نامشخص')));
  children.find(x=>x.textContent.startsWith('r1')).events.click();assert.deepEqual(b.evidence,['r1']);
});
test('manual review sends exact revision and stale source disables edits and evidence',async()=>{
  const calls=[];let stale=false;
  const b=harness(async(path,options)=>{calls.push({path,options});return {json:async()=>({report:report(),source_changed:stale})};});
  await b.ui.load('job');let children=b.get('meeting-content').children;
  const editor=children.find(x=>x.tag==='textarea');const data=JSON.parse(editor.value);data.review_status='reviewed';editor.value=JSON.stringify(data);
  await children.at(-1).events.click();assert.equal(JSON.parse(calls[1].options.body).revision,1);assert.equal(JSON.parse(calls[1].options.body).review_status,'reviewed');
  stale=true;await b.ui.load('job',true);children=b.get('meeting-content').children;
  assert(children.at(-1).disabled);assert(children.find(x=>x.tag==='textarea').disabled);
  assert(children.find(x=>x.textContent.startsWith('r1')).disabled);
});
test('late response never overwrites a different selected job',async()=>{
  let resolve;const b=harness(path=>path.includes('/old/')?new Promise(r=>resolve=r):Promise.resolve({json:async()=>({report:null,blocker:'new'})}));
  const old=b.ui.load('old');await b.ui.load('new');resolve({json:async()=>({report:report()})});await old;
  assert.equal(b.get('meeting-content').children.length,0);assert.equal(b.get('meeting-status').textContent,'new');
});
test('save conflict retains locally edited report text',async()=>{
  const b=harness(async(path,options)=>{if(options)throw new Error('409 conflict');return {json:async()=>({report:report()})};});
  await b.ui.load('job');const children=b.get('meeting-content').children,editor=children.find(x=>x.tag==='textarea');
  const body=JSON.parse(editor.value);body.executive_summary='local edit';editor.value=JSON.stringify(body);
  await children.at(-1).events.click();assert.equal(JSON.parse(editor.value).executive_summary,'local edit');assert.equal(b.get('meeting-status').textContent,'409 conflict');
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
  assert(b.get('meeting-generate').textContent.includes('Qwen3-4B'));
  await b.ui.generate();await b.ui.poll('job');
  assert(b.get('meeting-status').textContent.includes('1/2'));
  assert.equal(b.get('meeting-cancel').disabled,false);
  await b.get('meeting-cancel').events.click();
  assert(calls.some(c=>c.path.endsWith('/meeting-report')&&c.options?.method==='POST'));
  assert(calls.some(c=>c.path.endsWith('/meeting-cancel')&&c.options?.method==='POST'));
});

test('unsaved report edits prevent regeneration from replacing local text',async()=>{
  const calls=[];const b=harness(async(path,options)=>{calls.push({path,options});return {json:async()=>({report:report(),generation_available:true,model:'Qwen'})};});
  await b.ui.load('job');const editor=b.get('meeting-content').children.find(x=>x.tag==='textarea');
  editor.value='local changed content';editor.events.input();await b.ui.generate();
  assert.equal(editor.value,'local changed content');assert(!calls.some(c=>c.options?.method==='POST'));
});

test('evidence-first findings survive editor saves and reviewed reports disable generation',async()=>{
  const value=report();value.review_status='reviewed';
  value.findings=[{finding_id:'f1',kind:'tentative',verification:'requires_human_review',text:'اگر آماده شد',reason:'conditional',evidence:[{region_id:'r1',quote:'اگر آماده شد'}],superseded_by:[]}];
  const calls=[];const b=harness(async(path,options)=>{calls.push({path,options});return {json:async()=>({report:value,generation_available:true,model:'Qwen'})};});
  await b.ui.load('job');assert.equal(b.get('meeting-generate').disabled,true);
  const children=b.get('meeting-content').children;
  assert(children.some(x=>x.tag==='details'));
  const editor=children.find(x=>x.tag==='textarea');assert.equal(JSON.parse(editor.value).findings[0].finding_id,'f1');
  await children.at(-1).events.click();const saved=calls.find(c=>c.options?.method==='PUT');
  assert.equal(JSON.parse(saved.options.body).findings[0].verification,'requires_human_review');
});

test('sentence evidence and untimed overflow stay navigable while diagnostics remain separate',async()=>{
  const value=report();value.synthesis_status='draft';
  const refs=Array.from({length:11},(_,i)=>({region_id:'u'+i,quote:'شاهد '+i}));
  value.summary_evidence=[{text:'جملهٔ خلاصه',support:'referenced',evidence:refs}];
  const b=harness(async()=>({json:async()=>({report:value,source_regions:refs.map(e=>({id:e.region_id,start:null,end:null,text:e.quote}))})}));
  await b.ui.load('job');const children=b.get('meeting-content').children;
  const sources=children.find(x=>x.tag==='details'&&x.children[0]?.textContent==='شواهد جمله‌های خلاصه');
  const overflow=sources.children.find(x=>x.tag==='details');
  assert.equal(overflow.children[0].textContent,'3 شاهد دیگر');
  overflow.children.at(-1).events.click();assert.deepEqual(b.evidence,['u10']);
  const notes=children.find(x=>x.tag==='details'&&x.children[0]?.textContent==='یادداشت‌ها و محدودیت‌های تحلیل');
  assert(notes.children.some(x=>x.textContent==='warning'));
  const editor=children.find(x=>x.tag==='textarea');
  assert.equal(JSON.parse(editor.value).summary_evidence.length,1);
  assert.equal(JSON.parse(editor.value).synthesis_status,'draft');
});
