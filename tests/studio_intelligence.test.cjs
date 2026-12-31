const assert=require('node:assert/strict');
const {test}=require('node:test');
const {validateRead,validateRegion,writePayload,interval,clock,sourceSlice}=require('../src/persianasr/intelligence.js');
const input=require('./fixtures/meeting-intelligence-v1.fa.json')[0];
const result=structuredClone(input.report);
const {job_id:job}=result.source;
test('selected evidence retains original line breaks and exact Persian text',()=>{
  assert.equal(sourceSlice('الف\r\nبخش دوم',4,8),'بخش ');
  assert.equal(sourceSlice('الف\r\nبخش دوم',3,6),'\r\nبخ');
  assert.equal(sourceSlice('الف\r\nبخش دوم',0,0),'الف\r\nبخش دوم');
});
const entries=new Map();
const syntheticIds=Object.fromEntries(input.source_snapshot.regions.map((r,i)=>[r.id,'r-'+String(i).padStart(32,'0')]));
for (const fact of result.facts) {
  for (const item of [fact,fact.condition,fact.owner,fact.deadline]) if(item) {
    for (const ref of item.evidence) ref.region_id=syntheticIds[ref.region_id];
  }
  for (const ref of fact.evidence) {
    const key=JSON.stringify([ref.region_id,ref.quote]);
    if(!entries.has(key)) entries.set(key,{number:entries.size+1,...ref,start:null,end:null});
  }
}
const envelope={
  report:result,source_state:'current',current_source_fingerprint:result.source.fingerprint,
  views:{decisions:{current:['a-f5'],conditional:[],unresolved:[],history:['a-f4']},
    actions:{current:['a-f6','a-f7'],conditional:[]},open_questions:['a-f8']},
  evidence_index:[...entries.values()],
};
test('Studio intelligence reads the current and exact historical revision',()=>{
  assert.equal(validateRead(envelope,job,null),envelope);
  assert.equal(validateRead(envelope,job,1),envelope);
  assert.throws(()=>validateRead(envelope,job,2));
  assert.throws(()=>validateRead(envelope,'wrong-job',1));
  assert.throws(()=>validateRead({...envelope,report:{...result,schema_version:'future'}},job));
  assert.throws(()=>validateRead({...envelope,views:{...envelope.views,open_questions:['missing']}},job));
});
test('missing evidence times are text only and partial intervals are rejected',()=>{
  const entry=envelope.evidence_index[0];
  assert.equal(interval(entry),false);
  assert.equal(interval({...entry,start:0,end:1}),true);
  assert.equal(clock(3601),'۰۱:۰۰:۰۱');
  assert.throws(()=>validateRead({...envelope,evidence_index:[{...entry,start:0}]},job));
});
test('snapshot evidence requires the original revision, fingerprint, id and literal text',()=>{
  const reference=envelope.evidence_index[0];
  const response={revision:1,source:result.source,region:{id:reference.region_id,text:reference.quote+'  متن'}};
  assert.equal(validateRegion(response,result,reference).text,response.region.text);
  assert.throws(()=>validateRegion({...response,revision:2},result,reference));
  assert.throws(()=>validateRegion({...response,source:{...response.source,fingerprint:'9'.repeat(64)}},result,reference));
  assert.throws(()=>validateRegion({...response,region:{...response.region,text:'دیگر'}},result,reference));
});
test('structured edits preserve snapshots and remap all linked fact identifiers',()=>{
  const altered=writePayload(result,'not-the-report-source',{
    title:' عنوان ',calendar:'persian',date:'1406-02-14',facts:{'a-f4':'اصلاح', 'a-f8':'پرسش اصلاح‌شده'},
    factRank:Object.fromEntries(result.facts.map((f,i)=>[f.id,i])),
  },(()=>{let i=0;return ()=>String(++i)})(),['r-00000000000000000000000000000000']);
  assert.equal(altered.expected_source_fingerprint,result.source.fingerprint);
  assert.equal(altered.expected_revision,1);
  assert.equal(altered.overview.title,'عنوان');
  assert.equal(altered.facts[4].relations[0].target_id,'1');
  assert.deepEqual(altered.presentation.quick_recap[0].fact_ids,['1','a-f5']);
  assert.deepEqual(altered.presentation.topics[1].fact_ids,['1','a-f5','2']);
  assert.deepEqual(altered.facts[3].evidence,result.facts[3].evidence);
  assert.equal(altered.facts[6].owner,null);
  assert.equal(altered.facts[6].deadline,null);
  assert.equal(result.facts[3].id,'a-f4');
});
