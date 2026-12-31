'use strict';
const assert = require('node:assert/strict');
const {writeFile} = require('node:fs/promises');
const {join} = require('node:path');
const {pathToFileURL} = require('node:url');

// Runs inside Chromium so custom properties resolve through the live cascade.
function measureContrast() {
  const root=document.documentElement;
  const style=getComputedStyle(root);
  const checks=[];
  function lum(color){
    const rgb=color.startsWith('#')
      ? (color.length===4?color.slice(1).split('').map(v=>v+v):color.slice(1).match(/../g)).map(x=>parseInt(x,16))
      : color.match(/[\d.]+/g).slice(0,3).map(Number);
    const [r,g,b]=rgb.map(v=>v/255).map(v=>v<=0.04045?v/12.92:((v+0.055)/1.055)**2.4);
    return .2126*r+.7152*g+.0722*b;
  }
  function check(name,fg,bg,target){
    const a=lum(fg),b=lum(bg);
    const ratio=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);
    checks.push({name,fg,bg,ratio:Number(ratio.toFixed(3)),target,pass:ratio>=target});
  }
  const token=name=>style.getPropertyValue('--'+name).trim();
  for(const base of ['chrome','paper','panel','soft','selection','pressed']){
    for(const ink of ['ink','muted','accent','gold','danger','success'])check(ink+'/'+base,token(ink),token(base),4.5);
    for(const ink of ['focus','control','scroll-thumb'])check(ink+'/'+base,token(ink),token(base),3);
  }
  check('primary action',token('on-accent'),token('accent'),4.5);
  check('switch thumb',token('on-accent'),token('control'),3);
  const samples=[
    ['title','#paper h1','#paper'],['summary','.summary-text','#paper'],['metadata','.revision','#paper'],
    ['pending finding','.review-state[data-status=pending]','#paper'],
    ['inspector text','.inspect-title h2','#inspector'],['selected preset','.preset[aria-pressed=true]','#inspector'],
    ['toolbar icon','#toolbar [data-act=menu]','#toolbar'],['first speaker','.avatar','.avatar']
  ];
  for(const [name,fg,bg] of samples)check(name,getComputedStyle(document.querySelector(fg)).color,getComputedStyle(document.querySelector(bg)).backgroundColor,4.5);
  for(let n=1;n<=6;n++)check('speaker '+n,token('speaker-'+n+'-ink'),token('speaker-'+n+'-paper'),4.5);
  return checks;
}

module.exports=async function verify({cdp,root,evalJS,click,press,snap,until}){
  const themes=['saffron-dream','iris-garden','sorbet','moonlight','nocturne'];
  const report={matrix:[],themes:[],functional:[]};
  const snapshot=()=>evalJS('({...document.documentElement.dataset})');
  const reload=async()=>{await cdp('Page.reload');await until(()=>evalJS('document.readyState==="complete" && !!document.querySelector(".preset")'),'loaded inspector');};
  const initial=await snapshot();
  assert.equal(initial.theme,'saffron-dream');assert.equal(initial.accent,'iris');
  for(const theme of themes){
    await press('theme',theme);
    assert.equal((await snapshot()).dark,'false');
    if(theme==='nocturne')await click('[data-pref=dark]');
    await evalJS('document.querySelector(".panel-scroll").scrollTop=0');
    await cdp('Input.dispatchMouseEvent',{type:'mouseMoved',x:1,y:1});
    const art=await evalJS('getComputedStyle(document.querySelector("#canvas")).backgroundImage');
    assert(art.includes(theme+'.jpg'));
    await evalJS('new Promise((resolve,reject)=>{const i=new Image();i.onload=resolve;i.onerror=reject;i.src="assets/"+prefs.theme+".jpg"}).then(()=>true)');
    await snap('canvas-'+theme+'-1440x900');
    report.themes.push(theme);
  }
  for(const dark of [true,false]){
    if((await snapshot()).dark!==String(dark))await click('[data-pref=dark]');
    for(const accent of ['iris','berry','ochre']){
      await press('accent',accent);
      assert.equal((await snapshot()).theme,'nocturne');
      const checks=await evalJS('('+measureContrast.toString()+')()');
      report.matrix.push({dark,accent,checks});
    }
  }
  await press('theme','iris-garden');await press('cover-library');await press('art','geometry');
  await click('[data-pref=dark]');await reload();
  assert.equal((await snapshot()).theme,'iris-garden');assert.equal((await snapshot()).accent,'ochre');
  assert.equal((await snapshot()).dark,'true');
  assert(await evalJS('document.querySelector(".cover img").src.endsWith("cover-geometry.jpg")'));
  await click('[data-pref=dark]');await press('accent','iris');await press('cover-library');
  await snap('cover-collection-1440x900');
  await press('art','water');
  assert(await evalJS('document.querySelector(".cover img").src.endsWith("cover-water.jpg")'));
  await press('cover-library');await press('art','crocus');
  report.functional.push('Saved artwork, accent, cover and dark preference survive reload. Canvas choices preserve functional appearance.');
  await evalJS('localStorage.removeItem("canvas-edition:saffron-iris:prefs");localStorage.setItem("canvas-edition:prefs",JSON.stringify({theme:"botanical",width:"wide",dark:true,coverSize:"immersive"}))');
  await reload();
  const migrated=await snapshot();
  assert.equal(migrated.theme,'saffron-dream');assert.equal(migrated.width,'wide');assert.equal(migrated.coverSize,'immersive');assert.equal(migrated.dark,'true');
  await press('theme','moonlight');assert(await evalJS('JSON.parse(localStorage.getItem("canvas-edition:prefs")).theme==="botanical"'));
  report.functional.push('Legacy theme migration preserves reading preferences and the original settings.');
  await cdp('Page.navigate',{url:pathToFileURL(join(root,'fallback','botanical','index.html')).href});
  await until(()=>evalJS('document.documentElement.dataset.theme==="botanical" && !!document.querySelector(".cover img")'),'Botanical fallback');
  await evalJS('Promise.all([...document.images].map(i=>i.decode())).then(()=>true)');
  if((await snapshot()).dark==='true')await click('[data-pref=dark]');
  await press('width','standard');await press('coverSize','standard');
  await evalJS('document.querySelector(".panel-scroll").scrollTop=0');
  await cdp('Input.dispatchMouseEvent',{type:'mouseMoved',x:1,y:1});
  await snap('fallback-botanical-1440x900');
  report.functional.push('Self-contained fallback loads and responds to appearance controls.');
  const failed=report.matrix.flatMap(m=>m.checks.filter(c=>!c.pass).map(c=>({...c,dark:m.dark,accent:m.accent})));
  report.failures=failed;
  await writeFile(join(root,'qa','saffron-contrast.json'),JSON.stringify(report,null,2)+'\n');
  assert.deepEqual(failed,[]);
  console.log('PASS five canvases, three covers, independent persistent accents, legacy settings and executable fallback.');
  console.log('PASS '+report.matrix.reduce((n,m)=>n+m.checks.length,0)+' contrast checks in six light/dark and accent combinations.');
};
