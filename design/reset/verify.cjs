'use strict';

const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { mkdir, mkdtemp, readFile, writeFile } = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const { pathToFileURL } = require('node:url');
const { setTimeout: sleep } = require('node:timers/promises');

const chrome = process.argv[2] || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const concepts = ['narrative', 'listening', 'review'];
const root = __dirname;
const audioFixture = join(root, 'assets', 'timing-preview.wav');
const action = (name, value) => '[data-act="'+name+'"]'+(value ? '[data-value="'+value+'"]' : '');

async function until(check, label) {
  for (let attempt = 0; attempt < 120; attempt++) {
    const result = await check();
    if (result) return result;
    await sleep(80);
  }
  throw new Error('Timed out waiting for '+label);
}

async function useChrome(run) {
  const temporary = await mkdtemp(join(tmpdir(), 'persianasr-design-reset-'));
  const profile = join(temporary, 'chrome');
  const browser = spawn(chrome, [
    '--headless=new', '--no-first-run', '--no-default-browser-check', '--disable-sync',
    '--disable-background-networking', '--disable-component-update', '--no-proxy-server',
    '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
    '--remote-debugging-port=0', '--user-data-dir='+profile, 'about:blank',
  ], {windowsHide:true, stdio:'ignore'});
  const exited = new Promise(resolve => {
    browser.once('exit', resolve);
    browser.once('error', resolve);
  });
  let socket;
  try {
    const port = await until(async () => {
      try { return (await readFile(join(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0]; }
      catch { return false; }
    }, 'Chrome debugger');
    const tabs = await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
    socket = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      socket.addEventListener('open', resolve, {once:true});
      socket.addEventListener('error', reject, {once:true});
    });
    const handlers = new Map(), exceptions = [], requests = [];
    let serial = 0;
    socket.addEventListener('message', event => {
      const message = JSON.parse(event.data);
      if (message.method === 'Runtime.exceptionThrown') {
        exceptions.push(message.params.exceptionDetails.exception?.description ?? message.params.exceptionDetails.text);
      }
      if (message.method === 'Network.requestWillBeSent') requests.push(message.params.request.url);
      if (!handlers.has(message.id)) return;
      const {resolve,reject} = handlers.get(message.id);
      handlers.delete(message.id);
      if (message.error) reject(new Error(message.error.message));
      else resolve(message.result);
    });
    const cdp = (method, params = {}) => new Promise((resolve,reject) => {
      handlers.set(++serial, {resolve,reject});
      socket.send(JSON.stringify({id:serial, method, params}));
    });
    await cdp('Page.enable');
    await cdp('Runtime.enable');
    await cdp('DOM.enable');
    await cdp('Network.enable');
    try { await run(cdp, temporary); }
    catch (error) {
      if (exceptions.length) console.error('Browser exceptions:',exceptions);
      throw error;
    }
    assert.deepEqual(exceptions, []);
    assert.deepEqual(requests.filter(url => /^https?:/.test(url)), []);
    assert(requests.some(url => url.endsWith('Vazirmatn-Regular.woff2')));
    console.log('PASS page isolation: local files and browser blobs only, with no uncaught exceptions');
  } finally {
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({id:900000,method:'Browser.close'}));
      await Promise.race([exited,sleep(1500)]);
    }
    if (browser.exitCode === null && browser.signalCode === null) browser.kill();
    await exited;
    socket?.close();
  }
}

useChrome(async (cdp,temporary) => {
  const output = join(root, 'screenshots');
  const q = selector => 'document.querySelector('+JSON.stringify(selector)+')';
  const evaluate = async expression => {
    const result = await cdp('Runtime.evaluate', {expression,returnByValue:true,awaitPromise:true,userGesture:true});
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description ?? result.exceptionDetails.text);
    return result.result.value;
  };
  const exists = selector => until(() => evaluate('!!'+q(selector)), selector);
  const state = view => exists('body[data-view="'+view+'"]');
  const hasText = (selector, value) => until(() => evaluate(q(selector)+'?.textContent.includes('+JSON.stringify(value)+')'), value);
  const hidden = selector => until(() => evaluate('!'+q(selector)), 'disappearance of '+selector);
  const click = async selector => {
    await exists(selector);
    const rect = await evaluate(`(() => {
      const element = ${q(selector)};
      if (element.disabled) throw new Error('Disabled control');
      element.scrollIntoView({block:'nearest'});
      const rect = element.getBoundingClientRect();
      return {x:rect.x+rect.width/2,y:rect.y+rect.height/2};
    })()`);
    await cdp('Input.dispatchMouseEvent', {type:'mousePressed',button:'left',clickCount:1,...rect});
    await cdp('Input.dispatchMouseEvent', {type:'mouseReleased',button:'left',clickCount:1,...rect});
  };
  const key = async (value, code, windowsVirtualKeyCode, modifiers=0) => {
    await cdp('Input.dispatchKeyEvent', {type:'keyDown',key:value,code,windowsVirtualKeyCode,modifiers});
    await cdp('Input.dispatchKeyEvent', {type:'keyUp',key:value,code,windowsVirtualKeyCode,modifiers});
  };
  const insert = text => cdp('Input.insertText', {text});
  const size = (width,height,deviceScaleFactor) => cdp('Emulation.setDeviceMetricsOverride', {
    width,height,deviceScaleFactor,mobile:false,screenWidth:width,screenHeight:height,
  });
  const shot = async (concept, name, top=true) => {
    if (top) await evaluate('window.scrollTo(0,0)');
    await evaluate('document.fonts.ready.then(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true)))))');
    assert(await evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'),concept+' '+name+' horizontal overflow');
    const { data } = await cdp('Page.captureScreenshot', {format:'png',captureBeyondViewport:false});
    await writeFile(join(output,concept+'-'+name+'.png'),Buffer.from(data,'base64'));
  };
  const nav = view => click('.section-nav '+action('view',view));
  const pause = async () => {
    if (await evaluate('!document.querySelector("audio").paused')) await click('#play-toggle');
  };

  await mkdir(output,{recursive:true});
  await cdp('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'reduce'}]});
  for (const concept of concepts) {
    const downloadPath = join(temporary,concept+'-downloads');
    await mkdir(downloadPath,{recursive:true});
    await cdp('Browser.setDownloadBehavior',{behavior:'allow',downloadPath});
    await size(1440,1000,1.5);
    await cdp('Page.navigate',{url:pathToFileURL(join(root,concept,'index.html')).href});
    await state('home');
    await shot(concept,'01-home');

    await key('k','KeyK',75,2);
    assert(await evaluate('document.activeElement?.id === "query"'));
    await insert('افتتاح');
    assert.equal(await evaluate('document.querySelectorAll("#results .archive-row").length'),1);
    await shot(concept,'01b-search');
    await key('ArrowDown','ArrowDown',40);
    assert(await evaluate('document.activeElement?.matches("#results .archive-row")'));
    await key('Enter','Enter',13);
    await state({narrative:'recap',listening:'transcript',review:'review'}[concept]);
    console.log('PASS '+concept+' keyboard search and distinct meeting entry');

    await click('.brand');
    await click(action('intake'));
    await shot(concept,'02-intake');
    await click(action('demo-process'));
    await hasText('.processing','آماده‌سازی متن');
    await until(() => evaluate('document.querySelector(".processing li:nth-child(2)")?.dataset.step === "active"'),'middle processing phase');
    await shot(concept,'03-processing');
    await click(action('cancel-process'));
    await hidden('dialog[open]');
    await state('home');
    await click(action('intake'));
    await click(action('demo-process'));
    await state({narrative:'recap',listening:'transcript',review:'review'}[concept]);

    await nav('recap');
    await hasText('.recap-body','افتتاح آزمایشی');
    await shot(concept,'04-recap');
    await click('.recap-findings '+action('evidence','pilot'));
    await hasText('.evidence-block','تأیید کتبی ایمنی تا چهارشنبه');
    await shot(concept,'05-evidence',false);
    if (concept === 'narrative') await click(action('evidence-close'));
    else {
      await key('Escape','Escape',27);
      await hidden('dialog[open]');
      assert(await evaluate('document.activeElement?.dataset.value === "pilot"'));
    }

    await nav('transcript');
    await click(action('speaker','2'));
    assert.equal(await evaluate('document.querySelectorAll(".transcript-line").length'),2);
    await click('.transcript-line '+action('cue','guide'));
    await until(() => evaluate('!document.querySelector("audio").paused && document.querySelector("audio").currentTime >= 15'),'timed media playback');
    await exists('[data-segment="guide"].playing-line');
    await pause();
    await click(action('speaker','-1'));
    if(concept==='listening'){
      await click(action('chapter','hours'));
      await until(() => evaluate('document.querySelector("audio").currentTime >= 23'),'topic seek');
      await pause();
    }
    await until(() => evaluate('!document.querySelector("#toast").textContent'),'playback announcement cleared');
    await shot(concept,'06-transcript');

    await nav('review');
    await shot(concept,'07-review');
    await click(action('edit','task'));
    if(concept==='review'){
      await exists('.claim #edit-form');
      await exists('.source-paper .evidence-block');
      await key('Escape','Escape',27);
      await hidden('#edit-form');
      assert(await evaluate('document.activeElement?.dataset.act === "edit"'));
      await click(action('edit','task'));
    }
    await shot(concept,'08-correction',false);
    await click('#edit-form input[name=deadline]');
    await key('a','KeyA',65,2);
    await insert('تا جمعه');
    await click('#edit-form button[type=submit]');
    await hasText('#form-error','مطابق شاهد');
    await click('#edit-form input[name=deadline]');
    await key('a','KeyA',65,2);
    await insert('تا دوشنبه');
    await click('#edit-form button[type=submit]');
    await hidden('dialog[open] #edit-form, .claim #edit-form');
    await click(action('accept','task'));
    await click(action('reject','bad'));
    await click(action('reject-confirm','bad'));
    await nav('report');
    await click(action('finalize'));
    await click('#final-form input');
    await click('#final-form button[type=submit]');
    await hasText('.report-paper','گزارش نهایی');
    await hasText('.report-paper','دوشنبه');
    await hasText('.report-paper','تأیید کتبی ایمنی تا چهارشنبه');
    assert(!await evaluate(q('.report-paper')+'.textContent.includes("تا ساعت هشت")'));
    await until(() => evaluate('!document.querySelector("#toast").textContent'),'review announcement cleared');
    await shot(concept,'09-report');
    await click(action('export'));
    const exported = await until(async () => {
      try { return await readFile(join(downloadPath,'PersianASR-library.md'),'utf8'); }
      catch { return false; }
    }, 'downloaded Persian report');
    assert(exported.includes('تا دوشنبه'));
    assert(exported.includes('تأیید کتبی ایمنی تا چهارشنبه'));
    assert(exported.includes('00:15'));
    assert(!exported.includes('تا ساعت هشت'));
    if(concept==='narrative'){
      const examples=join(root,'examples');
      await mkdir(examples,{recursive:true});
      await writeFile(join(examples,'PersianASR-reviewed-sample.md'),exported);
    }
    await cdp('Page.reload');
    await state('home');
    await click('.archive '+action('meeting','library'));
    await nav('report');
    await hasText('.report-paper','گزارش نهایی');
    console.log('PASS '+concept+' processing cancel/retry, exact evidence, transcript filtering/cue, correction and rejection, finalized export and reload');

    await click('.brand');
    await click(action('intake'));
    const { root:documentNode } = await cdp('DOM.getDocument');
    const { nodeId } = await cdp('DOM.querySelector',{nodeId:documentNode.nodeId,selector:'#audio-file'});
    await cdp('DOM.setFileInputFiles',{nodeId,files:[audioFixture]});
    await state('local');
    await until(() => evaluate('document.querySelector("audio").duration === 55'),'real imported audio duration');
    await click('#play-toggle');
    await until(() => evaluate('!document.querySelector("audio").paused'),'imported media playback');
    await click('.brand');
    await click(action('intake'));
    await click(action('record'));
    await hasText('.dialog-head','در حال ضبط');
    await sleep(650);
    await click(action('stop-record'));
    await state('local');
    await hasText('h1','ضبط جلسه');
    await click('#play-toggle');
    await until(() => evaluate('!document.querySelector("audio").paused'),'captured audio playback');
    console.log('PASS '+concept+' local file import and recording/playback with a browser test microphone');

    await click('.brand');
    for (const width of [960,390]) {
      await size(width,800,1);
      assert(await evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'),concept+' home width '+width);
      await click('.archive '+action('meeting','library'));
      await nav('recap');
      assert(await evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'),concept+' recap width '+width);
      await click('.brand');
    }
    console.log('PASS '+concept+' no horizontal overflow on launch or recap at 960px and 390px');
  }
  console.log('Captured 30 native browser screenshots at 2160 × 1500.');
}).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
