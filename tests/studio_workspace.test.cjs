/* Deterministic saved-workspace UI/audio events; real browser evidence is separate. */
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../src/persianasr/workspace.js'),'utf8');
function element(tag='DIV'){
 const classes=new Set(),attrs={};
 return {tagName:tag.toUpperCase(),dataset:{},value:'',checked:true,hidden:false,children:[],events:{},paused:true,currentTime:0,duration:4,
  classList:{add:x=>classes.add(x),toggle:(x,on)=>on?classes.add(x):classes.delete(x),contains:x=>classes.has(x)},
  setAttribute:(k,v)=>attrs[k]=v,getAttribute:k=>attrs[k],removeAttribute:k=>delete attrs[k],
  append(...x){this.children.push(...x);},replaceChildren(){this.children=[];},addEventListener(k,fn){this.events[k]=fn;},
  focus(){this.focused=true;},scrollIntoView(){this.scrolled=true;},pause(){this.paused=true;},async play(){this.paused=false;},
 };
}
function harness(result){
 const nodes=new Map(),get=id=>{if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);},edits=[],notes=[];
 const sandbox={document:{createElement:element},matchMedia:()=>({matches:false})};vm.createContext(sandbox);vm.runInContext(source,sandbox);
 const ui=new sandbox.StudioWorkspace({get,edit:(text,segments)=>{edits.push({text,segments});return true;},notify:x=>notes.push(x)});
 const r=result||{display_text:'سلام دنیا',audio:{duration_seconds:4},warnings:[],capabilities:{segment_timestamps:true},segments:[{start:0,end:1,display_text:'سلام'},{start:2,end:4,display_text:'دنیا'}]};
 ui.load({id:'job',result:r});ui.apply({text:r.display_text,segment_texts:null});get('result-player').setAttribute('src','blob:original');
 return {ui,get,edits,notes,result:r,timing:sandbox.WorkspaceTiming,stamp:sandbox.WorkspaceTimestamp,sandbox};
}
test('click seeks and plays original audio; active highlighting stops in gaps/end',async()=>{
 const b=harness();b.ui.rows[1].seek.events.click();await Promise.resolve();
 assert.equal(b.get('result-player').currentTime,2);assert.equal(b.get('result-player').paused,false);
 assert.equal(b.ui.rows[1].row.classList.contains('playing'),true);
 b.get('result-player').pause();b.ui.update();assert.equal(b.ui.active,-1);
 await b.get('result-player').play();b.ui.update();assert.equal(b.ui.active,1);
 b.get('result-player').currentTime=1.5;b.ui.update();assert.equal(b.ui.active,-1);
 b.get('result-player').currentTime=4;b.ui.update();assert.equal(b.ui.active,-1);
});
test('edits keep timestamps/raw result intact and serialize every original index',()=>{
 const b=harness(),before=JSON.stringify(b.result);b.ui.rows[0].input.value='سلام ویرایش‌شده';b.ui.rows[0].input.events.input();
 assert.equal(b.edits[0].text,'سلام ویرایش‌شده دنیا');assert.deepEqual(JSON.parse(JSON.stringify(b.edits[0].segments)),{'0':'سلام ویرایش‌شده','1':'دنیا'});
 assert.equal(JSON.stringify(b.result),before);
});
test('saved segment drafts reopen without forcing whole-text realignment',()=>{
 const b=harness();b.ui.apply({text:'نسخه تازه',segment_texts:{'0':'نسخه','1':'تازه'}});
 assert.equal(b.ui.rows[1].input.value,'تازه');assert.equal(b.ui.rows[0].input.readOnly,false);assert.equal(b.get('edited-vtt').disabled,false);
});
test('legacy whole-text edit stays intact, disables aligned export and makes segments read-only',()=>{
 const b=harness();b.ui.apply({text:'متن یکپارچه متفاوت',segment_texts:null});
 assert.equal(b.ui.rows[0].input.readOnly,true);assert.equal(b.get('edited-srt').disabled,true);
 assert.equal(b.get('whole-text-editor').open,true);
 b.get('editor').value=b.result.display_text;b.ui.wholeText();assert.equal(b.ui.rows[0].input.readOnly,false);
});
test('scroll follow can be disabled and never moves while a segment is being edited',()=>{
 const b=harness();b.get('follow-playback').checked=false;b.ui.select(0,true);assert.equal(b.ui.rows[0].row.scrolled,undefined);
 b.sandbox.document.activeElement=b.ui.rows[1].input;b.get('follow-playback').checked=true;b.get('result-player').currentTime=2;b.ui.update();assert.equal(b.ui.rows[1].row.scrolled,undefined);
 b.sandbox.document.activeElement=null;b.get('result-player').currentTime=0;b.ui.update();assert.equal(b.ui.rows[0].row.scrolled,true);
});
test('playback rate and bounded skip controls use the original player',()=>{
 const b=harness();b.get('playback-rate').value='1.5';b.get('playback-rate').events.change();assert.equal(b.get('result-player').playbackRate,1.5);
 b.ui.skip(-5);assert.equal(b.get('result-player').currentTime,0);b.ui.skip(50);assert.equal(b.get('result-player').currentTime,4);
 // HTMLMediaElement resets playbackRate when a new source loads; restore the visible choice.
 b.get('result-player').playbackRate=1;b.get('result-player').events.loadedmetadata();assert.equal(b.get('result-player').playbackRate,1.5);
});
test('Persian search filters rows without modifying text; keyboard navigation selects visible matches',()=>{
 const b=harness();b.get('transcript-search').value='دنیا';b.ui.filter();assert.equal(b.ui.rows[0].row.hidden,true);assert.equal(b.ui.rows[1].row.hidden,false);
 b.get('segment-list').events.keydown({target:{tagName:'BUTTON'},key:'Home',preventDefault(){}});assert.equal(b.ui.selected,1);assert.equal(b.ui.rows[1].seek.focused,true);
});
test('missing/zero/overlap/uncertain intervals cannot drive audio or subtitle export',()=>{
 for(const mode of ['missing','zero','overlap','uncertain']){
  const b=harness();const r=JSON.parse(JSON.stringify(b.result));
  if(mode==='missing')delete r.segments[0].start;if(mode==='zero')r.segments[0].end=0;
  if(mode==='overlap')r.segments[0].end=3;if(mode==='uncertain')r.warnings=['Uncertain segment timestamps'];
  const c=harness(r);assert.equal(c.get('edited-vtt').disabled,true);assert.equal(c.ui.rows[0].seek.disabled,true);
  if(mode==='overlap')assert.equal(c.ui.rows[1].seek.disabled,true);
 }
});
test('word-alignment warning permits segment baseline without word-level timing',()=>{
 const b=harness();b.result.warnings=['Incomplete word alignment; entire segment retained'];assert.equal(b.timing(b.result).exportable,true);
 assert.equal(b.result.segments[0].words,undefined);
});
test('audio-not-yet-loaded and playback rejection are explicit without losing edits',async()=>{
 const b=harness();b.get('result-player').removeAttribute('src');b.ui.select(0,true);assert.equal(b.notes.length,1);
 b.get('result-player').setAttribute('src','blob:audio');b.get('result-player').play=async()=>{throw Error('blocked');};await b.ui.play(true);assert.equal(b.notes.length,2);
 assert.equal(b.ui.rows[0].input.value,'سلام');
});


test('focused search edit stays visible with caret until blur or explicit query change',()=>{
 const b=harness(),input=b.ui.rows[0].input;b.get('transcript-search').value='سلام';b.ui.filter();
 b.sandbox.document.activeElement=input;input.value='درود';input.selectionStart=2;input.selectionEnd=2;input.events.input({isComposing:false});
 assert.equal(b.ui.rows[0].row.hidden,false);assert.equal(input.selectionStart,2);assert.equal(input.selectionEnd,2);
 b.sandbox.document.activeElement=null;input.events.blur();assert.equal(b.ui.rows[0].row.hidden,true);
 b.sandbox.document.activeElement=input;b.get('transcript-search').value='درود';b.ui.filter(true);assert.equal(b.ui.rows[0].row.hidden,false);
 b.get('transcript-search').value='ناموجود';b.get('transcript-search').events.input();assert.equal(b.ui.rows[0].row.hidden,true);
});

test('IME composition does not autosave partial candidates or rewrite the native field on refresh',()=>{
 const b=harness(),input=b.ui.rows[0].input;b.sandbox.document.activeElement=input;b.get('transcript-search').value='سلام';
 input.events.compositionstart();input.value='فارسی‌';input.selectionStart=6;input.events.input({isComposing:true});
 b.ui.apply({text:'نسخه سرور',segment_texts:{'0':'نسخه','1':'سرور'}});
 assert.equal(input.value,'فارسی‌');assert.equal(input.selectionStart,6);assert.equal(b.edits.length,0);assert.equal(b.ui.rows[0].row.hidden,false);
 input.value='فارسی‌نویسی';input.events.compositionend();assert.equal(b.edits.length,1);assert.equal(b.edits[0].segments['0'],'فارسی‌نویسی');
 input.events.input({isComposing:false});assert.equal(b.edits.length,1);assert.equal(b.ui.rows[0].row.hidden,false);
 b.sandbox.document.activeElement=null;input.events.blur();assert.equal(b.ui.rows[0].row.hidden,true);
});

test('timestamp display rounds before decomposition and never changes metadata',()=>{
 const b=harness(),before=JSON.stringify(b.result);
 for(const [seconds,expected] of [[59.999,'01:00.00'],[3599.999,'01:00:00.00'],[59.994,'00:59.99'],[0,'00:00.00'],[3601.2,'01:00:01.20'],[NaN,'—'],[-1,'—']])assert.equal(b.stamp(seconds),expected);
 assert.equal(JSON.stringify(b.result),before);
});


function regionJob(b,complete=false){
 const raw='یک 🙂 بی‌زمان پایان',values=['یک',' 🙂 بی‌زمان',' پایان'];let at=0,cp=0;
 const regions=values.map((text,i)=>{const r={id:'r-stable-'+i,text,utf16_start:at,utf16_end:at+text.length,raw_start:cp,raw_end:cp+[...text].length,start:i===1&&!complete?null:i*1.2,end:i===1&&!complete?null:i*1.2+1,alignment:i===1&&!complete?'unaligned':'aligned'};at+=text.length;cp+=[...text].length;return r;});
 const job={id:'regions',result:{...b.result,raw_text:raw,display_text:raw,segments:[]},transcript:{schema_version:'persianasr-transcript-1.0',raw_text:raw,regions}};
 b.ui.load(job);b.ui.apply({text:raw,segment_texts:null,ready:true});return job;
}

test('B2 partial regions all render in order; only valid regions seek and highlight',()=>{
 const b=harness(),job=regionJob(b);assert.equal(b.ui.rows.length,3);
 assert.equal(b.ui.rows[1].input.value,' 🙂 بی‌زمان');assert.equal(b.ui.rows[1].seek.disabled,true);
 assert.equal(b.ui.rows[0].seek.disabled,undefined);assert.equal(b.ui.rows[2].seek.disabled,undefined);
 b.ui.select(2,true);assert.equal(b.get('result-player').currentTime,2.4);
 b.ui.select(1,true);assert.equal(b.get('result-player').currentTime,2.4);
 b.get('result-player').currentTime=1.5;b.ui.update();assert.equal(b.ui.active,-1);
 assert.equal(b.get('edited-srt').disabled,true);assert.equal(job.transcript.regions[1].start,null);
});

test('B2 timed and untimed edits retain identities and exact text through reload and search',()=>{
 const b=harness(),job=regionJob(b),before=JSON.stringify(job);
 b.ui.rows[0].input.value='درود';b.ui.rows[0].input.events.input();
 b.ui.rows[1].input.value=' متن بی‌زمان تازه';b.ui.rows[1].input.events.input();
 const saved=b.edits.at(-1);assert.equal(saved.text,'درود متن بی‌زمان تازه پایان');
 assert.deepEqual(Object.keys(saved.segments),['r-stable-0','r-stable-1','r-stable-2']);
 b.ui.load(job);b.ui.apply({text:saved.text,segment_texts:saved.segments,ready:true});
 assert.equal(b.ui.rows[1].input.value,' متن بی‌زمان تازه');assert.equal(b.ui.rows[1].input.readOnly,false);
 b.get('transcript-search').value='بی‌زمان';b.ui.filter(true);
 assert.equal(b.ui.rows[1].row.hidden,false);assert.equal(b.ui.rows[0].row.hidden,true);
 assert.equal(b.ui.rows[1].row.dataset.regionId,'r-stable-1');assert.equal(JSON.stringify(job),before);
});

test('B2 complete canonical regions allow subtitles while invalid UTF16 offsets fall back safely',()=>{
 const b=harness(),job=regionJob(b,true);assert.equal(b.get('edited-vtt').disabled,false);
 job.transcript.regions[1].utf16_end--;
 b.ui.load(job);b.ui.apply({text:job.result.display_text});
 assert.equal(b.ui.canonical,false);assert.equal(b.get('edited-vtt').disabled,true);
});
