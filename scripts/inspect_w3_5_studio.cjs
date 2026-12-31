// Capture the real Studio after reopening a qualification attempt.
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { readFile, writeFile } = require('node:fs/promises');
const { join } = require('node:path');
const { setTimeout: delay } = require('node:timers/promises');

const [chrome, profile, origin, job, output, fact, view] = process.argv.slice(2);

async function until(check, label) {
  for (let attempt = 0; attempt < 125; attempt += 1) {
    const result = await check();
    if (result) return result;
    await delay(80);
  }
  throw new Error('Timed out waiting for ' + label);
}

async function capture() {
  const browser = spawn(chrome, [
    '--headless=new', '--disable-background-networking', '--disable-component-update',
    '--no-first-run', '--no-default-browser-check', '--disable-sync', '--no-proxy-server',
    '--remote-debugging-port=0', '--user-data-dir=' + profile, 'about:blank',
  ], { windowsHide: true, stdio: 'ignore' });
  let socket;
  try {
    const port = await until(async () => {
      try {
        return (await readFile(join(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0];
      } catch {
        return false;
      }
    }, 'the local browser');
    const [page] = await (await fetch('http://127.0.0.1:' + port + '/json/list')).json();
    socket = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      socket.addEventListener('open', resolve, { once: true });
      socket.addEventListener('error', reject, { once: true });
    });
    const waiting = new Map();
    const pageRequests = [];
    let id = 0;
    socket.addEventListener('message', event => {
      const packet = JSON.parse(event.data);
      if (packet.method === 'Network.requestWillBeSent') {
        pageRequests.push(packet.params.request.url);
      }
      const call = waiting.get(packet.id);
      if (!call) return;
      waiting.delete(packet.id);
      if (packet.error) call.reject(new Error(packet.error.message));
      else call.resolve(packet.result);
    });
    function cdp(method, params = {}) {
      return new Promise((resolve, reject) => {
        id += 1;
        waiting.set(id, { resolve, reject });
        socket.send(JSON.stringify({ id, method, params }));
      });
    }
    async function evaluate(expression) {
      const reply = await cdp('Runtime.evaluate', {
        expression, returnByValue: true, awaitPromise: true, userGesture: true,
      });
      if (reply.exceptionDetails) throw new Error(reply.exceptionDetails.text);
      return reply.result.value;
    }
    async function click(selector) {
      const lookup = 'document.querySelector(' + JSON.stringify(selector) + ')';
      await until(() => evaluate('!!(' + lookup + '?.getClientRects().length)'), selector);
      await evaluate(lookup + '.click()');
    }
    await cdp('Page.enable');
    await cdp('Network.enable');
    await cdp('Emulation.setDeviceMetricsOverride', {
      width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false,
    });
    await cdp('Page.navigate', { url: origin });
    await click('[data-job-id="' + job + '"]');
    await click('#open-report');
    await until(() => evaluate(
      'document.querySelector(".w2-title")?.textContent.includes("W3.5")',
    ), 'the synthetic meeting title');
    await evaluate('document.fonts.ready.then(() => document.querySelector("#intelligence").scrollIntoView())');
    let evidence = null;
    if (fact) {
      const row = '[data-fact=' + JSON.stringify(fact) + ']';
      await click(row + ' .w2-citation');
      evidence = await until(() => evaluate(`
        (() => {
          const inspector = document.querySelector('.w2-inspector');
          const quote = inspector?.querySelector('blockquote')?.textContent;
          const region = inspector?.querySelector('.w2-region')?.textContent;
          const version = inspector?.querySelector('.w2-meta')?.textContent;
          return quote && region && version ? {quote, region, version} : null;
        })()
      `), 'the persisted citation and revision');
      assert.ok(evidence.region.includes(evidence.quote.trim()));
      assert.ok(evidence.version.includes('نسخهٔ ۱'));
      await click('.w2-inspector .w2-region summary');
      await evaluate(`document.querySelector(${JSON.stringify(row)}).scrollIntoView({block:'center'})`);
    }
    let quality = null;
    if (view === 'quality') {
      await click('#w2-tab-report');
      quality = await until(() => evaluate(`
        (() => {
          const heading = [...document.querySelectorAll('.w2-document-section h4')]
            .find(item => item.textContent === 'کیفیت و بازبینی');
          if (!heading) return null;
          heading.scrollIntoView({block:'center'});
          return heading.parentElement.innerText;
        })()
      `), 'the report quality section');
      assert.ok(quality.includes('ارجاع مبهم'));
      assert.ok(await evaluate('document.querySelector("#w2-history").textContent.includes("نسخهٔ ۱")'));
    }
    const text = await evaluate('document.querySelector("#intelligence").innerText');
    assert.ok(text.includes('W3.5'));
    const remote = pageRequests.filter(url => /^https?:/.test(url) && new URL(url).origin !== origin);
    assert.deepEqual(remote, []);
    const { data } = await cdp('Page.captureScreenshot', { format: 'png' });
    await writeFile(output, Buffer.from(data, 'base64'), { flag: 'wx' });
    console.log(JSON.stringify({ text, evidence, quality, external_page_requests: remote.length }));
  } finally {
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ id: 1000000, method: 'Browser.close' }));
      await Promise.race([
        new Promise(resolve => browser.once('exit', resolve)),
        delay(3000).then(() => browser.kill()),
      ]);
      socket.close();
    } else {
      browser.kill();
    }
  }
}

capture().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
