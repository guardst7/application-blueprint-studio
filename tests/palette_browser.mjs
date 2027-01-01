/** Check real Chromium styles and storage on zero/single/multiple generated web and PWA apps. */
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { readFile, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

const [executable, profile, evidence, web, pwa] = process.argv.slice(2);
const browser = spawn(executable, [
  '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${resolve(profile)}`,
  '--no-first-run', '--disable-background-networking', '--window-size=1200,850', 'about:blank',
], { stdio: 'ignore' });
let launchError;
browser.on('error', error => { launchError = error; });
let socket;
const results = {};

async function until(read, message) {
  for (let attempt = 0; attempt < 100; attempt++) {
    if (launchError) throw launchError;
    const result = await read();
    if (result) return result;
    await delay(100);
  }
  throw new Error(message);
}

try {
  const port = await until(async () => {
    try { return (await readFile(join(profile, 'DevToolsActivePort'), 'utf8')).split(/\r?\n/)[0]; }
    catch { return null; }
  }, 'Chromium did not open its local test endpoint');
  const endpoint = `http://127.0.0.1:${port}`;
  const version = await (await fetch(endpoint + '/json/version')).json();
  results.browser = version.Browser;
  const pages = await (await fetch(endpoint + '/json/list')).json();
  socket = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  let counter = 0;
  const pending = new Map();
  socket.addEventListener('message', ({ data }) => {
    const response = JSON.parse(data);
    const handle = pending.get(response.id);
    if (handle) {
      pending.delete(response.id);
      handle(response);
    }
  });
  const command = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++counter;
    const timer = setTimeout(() => reject(new Error(method + ' timed out')), 10000);
    pending.set(id, response => {
      clearTimeout(timer);
      if (response.error) reject(new Error(response.error.message));
      else resolve(response.result);
    });
    socket.send(JSON.stringify({ id, method, params }));
  });
  async function evaluate(expression) {
    const response = await command('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (response.exceptionDetails) throw new Error(response.exceptionDetails.exception?.description);
    return response.result.value;
  }

  const coral = ['rgb(247, 235, 228)', 'rgb(56, 34, 28)', 'rgb(152, 61, 44)', 'rgb(255, 249, 244)'];
  const mint = ['rgb(16, 26, 24)', 'rgb(240, 242, 233)', 'rgb(184, 232, 201)', 'rgb(21, 39, 28)'];
  for (const [kind, origin, selector, initial] of [
    ['web', web, '[data-palette-picker]', ['rgb(245, 247, 250)', 'rgb(23, 37, 51)', 'rgb(7, 93, 85)', 'rgb(255, 255, 255)']],
    ['pwa', pwa, '#theme', ['rgb(16, 20, 24)', 'rgb(230, 237, 242)', 'rgb(183, 127, 61)', 'rgb(24, 20, 15)']],
  ]) {
    const picker = `document.querySelector(${JSON.stringify(selector)})`;
    const target = kind === 'pwa' ? '#new-record' : '.button.primary';
    const css = `(() => {
      const bg = getComputedStyle(${kind === 'pwa' ? 'document.documentElement' : 'document.body'});
      const button = document.querySelector(${JSON.stringify(target)});
      if (!button) return null;
      const action = getComputedStyle(button);
      return [bg.backgroundColor, bg.color, action.backgroundColor, action.color];
    })()`;
    async function open(mount, colors) {
      const url = `${origin}/${mount}/`;
      const previous = await evaluate('performance.timeOrigin');
      const current = await evaluate('location.href');
      if (current === url) {
        await command('Page.reload');
      } else {
        const navigation = await command('Page.navigate', { url });
        if (!navigation.loaderId) await command('Page.reload');
      }
      try {
        await until(() => evaluate(`performance.timeOrigin !== ${previous} && document.readyState === 'complete'
          && JSON.stringify(${css}) === ${JSON.stringify(JSON.stringify(colors))}`), 'Navigation or theme did not settle');
      } catch (error) {
        throw new Error(`${kind}/${mount} expected ${colors}; actual ${JSON.stringify(await evaluate(css).catch(() => null))}`,
                        { cause: error });
      }
    }
    await open('zero', initial);
    if (kind === 'pwa') await until(() => evaluate(`!${picker}`), 'Zero-palette PWA renders a chooser');
    assert.equal(await evaluate(`!!${picker}`), false);
    await open('single', mint);
    assert.equal(await evaluate(`!!${picker}`), false);
    await open('multi', coral);
    assert.deepEqual(await evaluate(`Array.from(${picker}.options, option => option.value)`),
                     ['forest-mint-dark', 'warm-coral-light']);
    assert.equal(await evaluate(`${picker}.value`), 'warm-coral-light');
    if (kind === 'pwa') {
      const manifest = await evaluate("fetch('./manifest.webmanifest').then(r => r.json())");
      assert.equal(manifest.id.split('?')[0], '/multi/');
      assert.equal(manifest.scope, './');
      assert.equal(manifest.theme_color, '#F7EBE4');
      assert.match(manifest.start_url, /^\.\/\?app=/);
      await evaluate("location.hash = '#settings'");
      await until(() => evaluate(`${picker}.getBoundingClientRect().height > 0`), 'PWA palette chooser is not visible');
    }
    await evaluate(`${picker}.value = 'forest-mint-dark'; ${picker}.dispatchEvent(new Event('change', {bubbles: true}));`);
    assert.deepEqual(await evaluate(css), mint);
    await open('multi', mint);
    const key = await evaluate(`Object.keys(localStorage).find(key => key.includes('/multi/')
      && key.includes(${JSON.stringify(kind === 'pwa' ? 'preferences' : 'abs-web-palette:')}))`);
    assert.ok(key);
    await open('other', coral);
    await open('multi', mint);
    if (kind === 'pwa') {
      await until(() => evaluate("!!navigator.serviceWorker.controller"), 'Palette PWA is not controlled');
      assert.equal(await evaluate("caches.match(new URL('palette-bundle.json', location.href)).then(Boolean)"), true);
      await command('Network.enable');
      await command('Network.emulateNetworkConditions', {
        offline: true, latency: 0, downloadThroughput: 0, uploadThroughput: 0,
      });
      await open('multi', mint);
      await command('Network.emulateNetworkConditions', {
        offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1,
      });
      await evaluate("location.hash = '#settings'");
      await until(() => evaluate(`${picker}.getBoundingClientRect().height > 0`), 'PWA palette chooser is not visible');
    }
    const screenshot = await command('Page.captureScreenshot', { format: 'png' });
    await writeFile(join(evidence, `color-palettes-${kind}-windows.png`), Buffer.from(screenshot.data, 'base64'));
    const newValue = kind === 'pwa' ? JSON.stringify({ theme: 'unavailable', compact: true }) : 'unavailable';
    await evaluate(`localStorage.setItem(${JSON.stringify(key)}, ${JSON.stringify(newValue)})`);
    await open('multi', coral);
    if (kind === 'pwa') assert.equal(await evaluate('document.documentElement.dataset.compact'), 'true');
    results[kind] = { zero: initial, single: mint, default: coral, switched: mint,
                      persisted: true, siblingMountIsolated: true, unavailableFallsBack: true,
                      ...(kind === 'pwa' ? { offlinePaletteReload: true } : {}) };
  }
  console.log(JSON.stringify(results));
} finally {
  socket?.close();
  browser.kill();
  if (browser.exitCode === null) await once(browser, 'exit');
}
