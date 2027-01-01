/** Verify both generated starters in a disposable native Chromium profile. */
import assert from 'node:assert/strict';
import { execFile, spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { once } from 'node:events';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { join, resolve, extname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';
import { promisify } from 'node:util';

const [work, executable, evidence, ...options] = process.argv.slice(2);
if (!evidence) throw new Error('Usage: node tests/pwa_mobile_browser.mjs WORK BROWSER EVIDENCE [--headless] [--no-references] [--windows-install]');
const headless = options.includes('--headless');
const nativeDialog = options.includes('--windows-install');
const report = { checks: [], errors: [], browser: '' };
if (headless) report.installationLimitation = 'Headless run checks browser installability. Native installation requires a headed run.';
const record = (check, details) => report.checks.push({ check, details });
const contentTypes = { '.html': 'text/html', '.mjs': 'text/javascript', '.js': 'text/javascript',
  '.css': 'text/css', '.json': 'application/json', '.webmanifest': 'application/manifest+json', '.png': 'image/png',
  '.svg': 'image/svg+xml', '.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.ogg': 'audio/ogg' };
const mounts = new Map();
const build = (slug, mount) => import(pathToFileURL(resolve(work, slug, 'build/build.mjs')))
  .then(({ buildRelease }) => buildRelease(mount));
for (const mode of ['basic', 'interactive']) {
  for (const variant of ['zero', 'single', 'multi']) {
    const slug = 'pwa-mobile-' + mode + '-' + variant;
    const mount = variant === 'multi' && mode === 'interactive' ? '/tools/' + slug + '/' : '/' + slug + '/';
    mounts.set(mount, { slug, mode, variant, ...await build(slug, mount) });
  }
}
const workspaceMount = '/workspace-reference/';
mounts.set(workspaceMount, await build('pwa-interactive-workspace-zero', workspaceMount));
mounts.set('/', await build('pwa-mobile-basic-zero', '/'));
const references = new Map([
  ['/say-reference/', join(work, 'references/say/dist')],
  ['/meds-reference/', join(work, 'references/meds/dist')],
  ['/chord-reference/', join(work, 'references/chord/dist')],
]);
const server = createServer(async (request, response) => {
  const url = new URL(request.url, 'http://localhost');
  const mount = [...mounts.keys()].find(path => path !== '/' && url.pathname.startsWith(path));
  const reference = [...references.keys()].find(path => url.pathname.startsWith(path));
  const prefix = mount ?? reference ?? '/';
  const path = url.pathname.slice(prefix.length) || 'index.html';
  const type = contentTypes[extname(path)] ?? 'application/octet-stream';
  try {
    const file = reference ? await readFile(join(references.get(reference), path)) : mounts.get(prefix).files.get(path);
    if (!file) throw new Error('Missing asset');
    response.writeHead(200, { 'Content-Type': type, 'Cache-Control': 'no-cache' }).end(file);
  } catch {
    response.writeHead(404).end();
  }
});
server.listen(0, '127.0.0.1');
await once(server, 'listening');
const origin = 'http://127.0.0.1:' + server.address().port;
await mkdir(evidence, { recursive: true });
const profile = await mkdtemp(join(work, 'mobile-browser-'));
const chromium = spawn(executable, [...(headless ? ['--headless=new'] : []), '--remote-debugging-port=0', '--user-data-dir=' + profile, '--no-first-run',
  '--no-default-browser-check', '--disable-background-networking', '--disable-gpu', 'about:blank'], { stdio: 'ignore' });
chromium.on('error', error => report.errors.push(error.message));

async function until(probe, label, attempts = 55) {
  for (let index = 0; index < attempts; index++) {
    const result = await probe();
    if (result) return result;
    await delay(180);
  }
  throw new Error('Timed out: ' + label);
}

async function connect(url, events = () => {}) {
  const socket = new WebSocket(url);
  await once(socket, 'open');
  let sequence = 0;
  const pending = new Map();
  socket.addEventListener('message', ({ data }) => {
    const event = JSON.parse(data);
    if (!event.id) { events(event); return; }
    const request = pending.get(event.id);
    if (!request) return;
    clearTimeout(request.timer);
    pending.delete(event.id);
    if (event.error) request.reject(new Error(event.error.message));
    else request.resolve(event.result);
  });
  return {
    send(method, params = {}) {
      return new Promise((resolve, reject) => {
        const id = ++sequence;
        const timer = setTimeout(() => reject(new Error('Protocol timeout: ' + method)), 12000);
        pending.set(id, { resolve, reject, timer });
        socket.send(JSON.stringify({ id, method, params }));
      });
    },
    close: () => socket.close(),
  };
}

let browser;
let tab;
let phase = '';
const captures = [];
const installIds = [];
const nativeInstalls = [];
try {
  const port = await until(async () => {
    try { return (await readFile(join(profile, 'DevToolsActivePort'), 'utf8')).split(/\r?\n/)[0]; }
    catch { return null; }
  }, 'browser startup');
  const debug = 'http://127.0.0.1:' + port;
  const version = await (await fetch(debug + '/json/version')).json();
  report.browser = version.Browser;
  browser = await connect(version.webSocketDebuggerUrl);
  const { targetId } = await browser.send('Target.createTarget', { url: 'about:blank' });
  const pages = () => fetch(debug + '/json/list').then(response => response.json());
  const target = await until(async () => {
    return (await pages()).find(item => item.id === targetId);
  }, 'new page target');
  tab = await connect(target.webSocketDebuggerUrl, ({ method, params }) => {
    if (method === 'Runtime.exceptionThrown' || method === 'Log.entryAdded' && params.entry.level === 'error' ||
        method === 'Network.responseReceived' && params.response.status >= 400) captures.push({ phase, method, params });
  });
  const send = (method, args) => tab.send(method, args);
  const evaluate = async expression => {
    const response = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (response.exceptionDetails) throw new Error(response.exceptionDetails.exception?.description ?? response.exceptionDetails.text);
    return response.result.value;
  };
  const check = (expression, label) => until(() => evaluate('Boolean(' + expression + ')'), label);
  const click = selector => evaluate('document.querySelector(' + JSON.stringify(selector) + ').click()');
  const set = (selector, value, event = 'change') => evaluate(
    '((e) => {e.value = ' + JSON.stringify(value) + '; e.dispatchEvent(new Event(' + JSON.stringify(event) + ', {bubbles:true}));})(document.querySelector(' + JSON.stringify(selector) + '))');
  const text = selector => evaluate('document.querySelector(' + JSON.stringify(selector) + ').textContent');
  async function navigate(path, ready = '#current-theme') {
    phase = path;
    const previous = await evaluate('performance.timeOrigin');
    const result = await send('Page.navigate', { url: origin + path });
    assert.equal(result.errorText, undefined);
    if (!result.loaderId) await send('Page.reload');
    await check('performance.timeOrigin !== ' + previous + ' && document.readyState === "complete" && document.querySelector(' + JSON.stringify(ready) + ')?.textContent.trim()', path);
  }
  const resize = (width, height) => send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1,
    mobile: width < 900, screenOrientation: { angle: width < height ? 0 : 90, type: width < height ? 'portraitPrimary' : 'landscapePrimary' } });
  async function screenshot(name) {
    const { data } = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
    await writeFile(join(evidence, 'mobile-' + name + '.png'), Buffer.from(data, 'base64'));
  }
  async function geometry(label) {
    const result = await evaluate(`(() => {
      const width = document.documentElement.clientWidth;
      const buttonRects = [...document.querySelectorAll('button, nav a')].filter(el => el.getClientRects().length).map(el => [el.textContent.trim(), el.getBoundingClientRect()]);
      return { width, scroll: document.documentElement.scrollWidth, clipped: buttonRects.filter(([, box]) => box.left < -1 || box.right > width + 1 || box.height < 43).map(([label]) => label) };
    })()`);
    assert.ok(result.scroll <= result.width + 1, label + ': ' + JSON.stringify(result));
    assert.deepEqual(result.clipped, [], label);
    record(label, result);
  }
  async function importJson(value) {
    await evaluate(`(() => {
      const transfer = new DataTransfer();
      transfer.items.add(new File([${JSON.stringify(JSON.stringify(value))}], 'sample.json', {type:'application/json'}));
      const input = document.querySelector('#import');
      input.files = transfer.files;
      input.dispatchEvent(new Event('change'));
    })()`);
  }
  async function exportJson() {
    await evaluate(`(() => {
      const create = URL.createObjectURL.bind(URL);
      URL.createObjectURL = blob => { window.lastExport = blob.text(); return create(blob); };
    })()`);
    await click('#export');
    return JSON.parse(await evaluate('window.lastExport'));
  }
  async function confirmRestore() {
    await check('document.querySelector("#restore-confirm").open', 'restore requires confirmation');
    await click('#restore-confirm [value="restore"]');
    await check('document.querySelector("#backup-status").textContent.includes("restored")', 'backup restored');
  }
  const basicSettings = () => click('[href="#settings"]');
  async function toolView(id) {
    const group = ['curve', 'grid'].includes(id) ? 'tools' : 'session';
    const toggle = '[data-group="' + group + '"]';
    if (await evaluate('document.querySelector(' + JSON.stringify(toggle) + ').getClientRects().length > 0')) await click(toggle);
    await click('[data-view="' + id + '"]');
  }
  async function verifyAppWindow(manifestId, previous, offline = false) {
    const target = await until(async () => (await pages()).find(page =>
      page.type === 'page' && !previous.has(page.id) && page.url === manifestId), 'standalone window');
    const installed = await connect(target.webSocketDebuggerUrl);
    try {
      await until(async () => {
        const mode = await installed.send('Runtime.evaluate', {
          expression: 'matchMedia("(display-mode: standalone)").matches && Boolean(navigator.serviceWorker.controller && document.querySelector("#current-theme")?.textContent)',
          returnByValue: true,
        });
        return mode.result.value;
      }, 'standalone app shell');
      if (offline) {
        const { result } = await installed.send('Runtime.evaluate', {
          expression: 'Object.fromEntries(Object.entries(localStorage).filter(([key]) => key.includes(location.pathname)))',
          returnByValue: true,
        });
        const storage = JSON.stringify(result.value);
        assert.match(storage, /forest-mint-dark/);
        assert.match(storage, manifestId.includes('basic') ? /Route notes/ : /abs-mobile-tools/);
      }
    } finally {
      installed.close();
      await browser.send('Target.closeTarget', { targetId: target.id });
    }
  }
  await send('Runtime.enable');
  await send('Network.enable');
  await send('Log.enable');
  await resize(1440, 900);

  for (const [mount, asset] of mounts) {
    if (!asset.variant) continue;
    const { mode, variant, slug, files } = asset;
    await navigate(mount);
    await check('document.querySelector("#offline").textContent === "Ready offline"', 'offline cache ready');
    const manifest = JSON.parse(files.get('manifest.webmanifest'));
    const identity = origin + mount + '?app=' + slug;
    const appId = await send('Page.getAppId');
    assert.equal(appId.appId, identity);
    assert.deepEqual((await send('Page.getInstallabilityErrors')).installabilityErrors, []);
    assert.equal(await evaluate('navigator.serviceWorker.ready.then(r => r.scope)'), origin + mount);
    assert.ok(files.has('palette-bundle.json'));
    assert.equal(manifest.name, mode === 'basic' ? 'Pocket Records' : 'Shape Lab');
    const showSettings = mode === 'basic' ? basicSettings : () => toolView('settings');
    await showSettings();
    const expected = variant === 'multi' ? 'rgb(247, 235, 228)' : variant === 'single' ? 'rgb(16, 26, 24)'
      : mode === 'basic' ? 'rgb(245, 242, 234)' : 'rgb(18, 23, 37)';
    const color = () => evaluate('getComputedStyle(document.body).backgroundColor');
    assert.equal(await color(), expected);
    const background = selector => evaluate('getComputedStyle(document.querySelector(' + JSON.stringify(selector) + ')).backgroundColor');
    const foreground = selector => evaluate('getComputedStyle(document.querySelector(' + JSON.stringify(selector) + ')).color');
    const roles = await evaluate(`import('./theme.mjs').then(m => {
      const roles = m.themeRoles(m.defaultTheme);
      return Object.fromEntries(Object.entries(roles).filter(([, value]) => value.startsWith('#')).map(([name, value]) => [name, 'rgb(' + [1,3,5].map(i => parseInt(value.slice(i,i+2),16)).join(', ') + ')']));
    })`);
    assert.equal(await foreground('body'), roles.text);
    assert.equal(await background('.card'), roles.surface);
    assert.equal(await background('.primary'), roles.primary);
    assert.equal(await foreground('.primary'), roles['on-primary']);
    assert.equal(await background('dialog'), roles.surface);
    assert.equal(await background('#offline'), roles.raised);
    const navigation = mode === 'basic' ? 'nav a[aria-current]' : '[data-view][aria-pressed="true"]';
    assert.equal(await background(navigation), roles['navigation-active']);
    assert.equal(await foreground(navigation), roles['on-navigation-active']);
    assert.equal(await background('#import'), roles.surface);
    assert.equal(await evaluate('document.querySelector("#palette-picker").hidden'), variant !== 'multi');
    if (variant === 'multi') {
      const preference = mode === 'basic' ? '#show-complete' : '#show-guides';
      await click(preference);
      await set('#palette', 'forest-mint-dark');
      assert.equal(await color(), 'rgb(16, 26, 24)');
      await navigate(mount);
      await showSettings();
      assert.equal(await color(), 'rgb(16, 26, 24)');
      assert.equal(await evaluate('document.querySelector("' + preference + '").checked'), false);
      await evaluate(`(() => {const key = Object.keys(localStorage).find(key => key.includes(location.href.split('#')[0]) && key.endsWith('preferences-v1'));const value = JSON.parse(localStorage.getItem(key));value.palette = 'unavailable';localStorage.setItem(key, JSON.stringify(value));})()`);
      await navigate(mount);
      await showSettings();
      assert.equal(await color(), expected);
      assert.equal(await evaluate('document.querySelector("' + preference + '").checked'), false);
      await set('#palette', 'forest-mint-dark');
    }
    record(mode + ' ' + variant + ' palette and installability', { identity, expected, background: await color(), roles });
  }

  const basicMount = '/pwa-mobile-basic-multi/';
  const interactiveMount = '/tools/pwa-mobile-interactive-multi/';
  await navigate(basicMount);
  await resize(320, 640);
  await click('[data-new]');
  await set('[name="title"]', '   ');
  await click('#record-form [type="submit"]');
  assert.match(await text('#editor-error'), /Enter a title/);
  await set('[name="title"]', 'Weekend notes');
  await set('[name="notes"]', 'Check the route before leaving.');
  await screenshot('basic-editor-320');
  await click('#record-form [type="submit"]');
  await check('document.querySelector("#recent").textContent.includes("Weekend notes")', 'create record');
  await click('#recent .entry');
  assert.match(await text('#detail-notes'), /Check the route/);
  await click('#edit');
  await set('[name="title"]', 'Route notes');
  await click('[name="done"]');
  await click('#record-form [type="submit"]');
  await click('[href="#records"]');
  await check('!document.querySelector("#records").hidden', 'open records');
  await set('#search', 'route', 'input');
  await set('#filter', 'open');
  assert.match(await text('#record-count'), /No matching/);
  await set('#filter', 'done');
  assert.match(await text('#list'), /Route notes/);
  await navigate(basicMount + '#records');
  assert.match(await text('#list'), /Route notes/);
  await basicSettings();
  await check('!document.querySelector("#settings").hidden', 'open basic settings');
  const records = await exportJson();
  assert.equal(records.records[0].title, 'Route notes');
  await importJson({ format: 'broken' });
  await check('document.querySelector("#backup-status").textContent.includes("version 1")', 'invalid record backup rejected');
  await click('[href="#records"]');
  await click('#list .entry');
  await click('#remove');
  await click('#confirm-delete');
  assert.match(await text('#record-count'), /No matching/);
  await basicSettings();
  await importJson(records);
  await confirmRestore();
  await click('[href="#records"]');
  assert.match(await text('#list'), /Route notes/);
  record('Basic CRUD, filter, reload, export, invalid import and restore');

  await navigate(interactiveMount);
  await toolView('curve');
  await evaluate('document.querySelector("#input-gain").focus()');
  for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: 'ArrowRight', code: 'ArrowRight', windowsVirtualKeyCode: 39 });
  assert.match(await text('#result'), /^3 at x/);
  await set('#input-direction', 'fall', 'input');
  assert.match(await text('#result'), /^-3 at x/);
  await click('#input-mirror');
  assert.match(await text('#result'), /^3 at x/);
  await click('#snapshot');
  await toolView('grid');
  await set('#input-columns', '4', 'input');
  await set('#input-rows', '5', 'input');
  assert.match(await text('#result'), /^20 square units/);
  assert.equal(await evaluate('document.querySelectorAll("#chart rect").length'), 20);
  await click('#input-cells');
  assert.equal(await evaluate('document.querySelectorAll("#chart rect").length'), 1);
  const signal = await evaluate('getComputedStyle(document.querySelector("#chart rect")).stroke');
  assert.notEqual(signal, 'none');
  await click('#snapshot');
  await click('#review');
  assert.match(await text('#history-list'), /20 square units/);
  const session = await exportJson();
  assert.equal(session.history.length, 2);
  await click('#history-list li:nth-child(2) button');
  assert.match(await text('#result'), /^3 at x/);
  await navigate(interactiveMount);
  assert.match(await text('#result'), /^3 at x/);
  await toolView('history');
  await importJson({ format: 'broken' });
  await check('document.querySelector("#backup-status").textContent.includes("version 1")', 'invalid session rejected');
  await importJson(session);
  await confirmRestore();
  await toolView('grid');
  assert.match(await text('#result'), /^20 square units/);
  record('Interactive tool switching, keyboard slider, curve and grid results, chart, snapshot, reload, invalid import and restore', { signal });

  for (const [width, height] of [[320, 640], [390, 844], [844, 390], [768, 1024], [1440, 900]]) {
    await resize(width, height);
    await navigate(basicMount + '#records');
    await geometry('Basic ' + width + ' × ' + height);
    await screenshot('basic-' + width);
    await navigate(interactiveMount);
    await geometry('Interactive ' + width + ' × ' + height);
    assert.equal(await evaluate('document.querySelector(".groups").getClientRects().length > 0'), width < 928);
    await screenshot('interactive-' + width);
  }
  const referenceViews = [
    ['workspace', workspaceMount, '#current-theme'],
    ['say', '/say-reference/', 'h1'],
    ['meds', '/meds-reference/', 'h1'],
    ['chord', '/chord-reference/', 'h1'],
  ];
  for (const [label, path, ready] of options.includes('--no-references') ? [] : referenceViews) {
    for (const [width, height] of [[390, 844], [1440, 900]]) {
      await resize(width, height);
      await navigate(path, ready);
      // Some reference shells reload immediately when their first worker claims the page.
      await delay(750);
      await check('document.readyState === "complete" && document.querySelector(' + JSON.stringify(ready) + ')?.textContent.trim()', path);
      try {
        await screenshot(label + '-' + width);
        record('Rendered reference ' + label + ' ' + width);
      } catch (error) {
        report.errors.push('Reference capture ' + path + ': ' + error.message);
      }
    }
  }
  await navigate('/');
  const rootId = (await send('Page.getAppId')).appId;
  assert.equal(rootId, origin + '/?app=pwa-mobile-basic-zero');
  assert.equal(await evaluate('navigator.serviceWorker.ready.then(r => r.scope)'), origin + '/');
  record('Actual origin-root manifest and worker registration', { rootId });

  for (const mount of headless ? [] : [basicMount, interactiveMount]) {
    await navigate(mount);
    const { appId } = await send('Page.getAppId');
    try {
      if (nativeDialog) {
        const before = new Set((await pages()).map(page => page.id));
        await send('Page.bringToFront');
        const [x, y] = await evaluate('(() => {const rect = document.querySelector("#install").getBoundingClientRect();return [rect.x + rect.width / 2, rect.y + rect.height / 2];})()');
        for (const type of ['mousePressed', 'mouseReleased']) {
          await send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
        }
        const script = await readFile(fileURLToPath(new URL('./pwa_mobile_install_windows.ps1', import.meta.url)), 'utf8');
        const name = mount === basicMount ? 'Pocket Records' : 'Shape Lab';
        const command = '& {' + script + '} -BrowserProcessId ' + chromium.pid + " -AppName '" + name + "'";
        await promisify(execFile)('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', command], { timeout: 15000, windowsHide: true });
        const hash = createHash('sha256').update(appId).digest();
        const appKey = createHash('sha256').update(hash).digest('hex').slice(0, 32)
          .replace(/./g, digit => 'abcdefghijklmnop'[parseInt(digit, 16)]);
        nativeInstalls.push({ manifestId: appId, appKey });
        await verifyAppWindow(appId, before);
        record('Installed and launched ' + mount, { appId, appKey, displayMode: 'standalone' });
        continue;
      }
      await browser.send('PWA.install', { manifestId: appId, installUrlOrBundleUrl: appId });
      installIds.push(appId);
      const app = await browser.send('PWA.getOsAppState', { manifestId: appId });
      const { targetId } = await browser.send('PWA.launch', { manifestId: appId });
      await until(async () => (await browser.send('Target.getTargetInfo', { targetId })).targetInfo.url.startsWith(appId), 'installed launch');
      record('Installed and launched ' + mount, { appId, app });
    } catch (error) {
      report.errors.push('Native install ' + mount + ': ' + (error.stderr?.trim().split(/\r?\n/)[0] ?? error.message));
    }
  }
  await navigate(basicMount);
  const oldOrigin = await evaluate('performance.timeOrigin');
  const asset = mounts.get(basicMount);
  const index = join(work, asset.slug, 'app/index.html');
  const original = await readFile(index);
  let replacement;
  try {
    await writeFile(index, Buffer.concat([original, Buffer.from('\n<!-- Verification release -->\n')]));
    replacement = await build(asset.slug, basicMount);
  } finally {
    await writeFile(index, original);
  }
  const nextRelease = replacement.release;
  assert.notEqual(nextRelease, asset.release);
  mounts.set(basicMount, { ...asset, ...replacement });
  await evaluate('navigator.serviceWorker.ready.then(r => r.update()).then(() => true)');
  await basicSettings();
  await check('!document.querySelector("#update-notice").hidden', 'waiting update');
  const unchangedId = (await send('Page.getAppId')).appId;
  await click('#update');
  await click('#update-confirm [value="update"]');
  await check('performance.timeOrigin !== ' + oldOrigin + ' && document.querySelector("#offline")?.textContent.includes("Ready offline")', 'confirmed update reload');
  assert.equal((await send('Page.getAppId')).appId, unchangedId);
  const keys = await evaluate('caches.keys()');
  assert.ok(keys.some(key => key.includes(basicMount) && key.endsWith(nextRelease)));
  assert.ok(!keys.some(key => key.includes(basicMount) && key.endsWith(asset.release)));
  assert.ok(keys.some(key => key.includes(interactiveMount) && key.endsWith(mounts.get(interactiveMount).release)));
  record('Controlled update and sibling cache ownership', { manifestId: unchangedId, keys });

  await new Promise(resolve => server.close(resolve));
  await navigate(interactiveMount + '#offline');
  assert.match(await text('#result'), /^20 square units/);
  assert.equal(await evaluate('getComputedStyle(document.body).backgroundColor'), 'rgb(16, 26, 24)');
  await navigate(basicMount + '#records');
  assert.match(await text('#list'), /Route notes/);
  assert.equal(await evaluate('getComputedStyle(document.body).backgroundColor'), 'rgb(16, 26, 24)');
  for (const manifestId of installIds) {
    const { targetId } = await browser.send('PWA.launch', { manifestId });
    await until(async () => (await browser.send('Target.getTargetInfo', { targetId })).targetInfo.url.startsWith(manifestId), 'offline installed launch');
  }
  for (const { manifestId, appKey } of nativeInstalls) {
    const before = new Set((await pages()).map(page => page.id));
    const launch = spawn(executable, ['--user-data-dir=' + profile, '--app-id=' + appKey], { stdio: 'ignore' });
    launch.on('error', error => report.errors.push(error.message));
    await verifyAppWindow(manifestId, before, true);
    record('Reopened installed standalone window offline', { manifestId, appKey });
  }
  record('Server-off cold reopen with both sibling palettes and data');
} catch (error) {
  report.errors.push(error.stack);
} finally {
  if (server.listening) server.close();
  tab?.close();
  if (browser) {
    for (const manifestId of installIds) await browser.send('PWA.uninstall', { manifestId }).catch(() => {});
    await browser.send('Browser.close').catch(() => {});
    browser.close();
  } else chromium.kill();
  report.browserEvents = captures.map(({ phase, method, params }) => ({
    phase, method, detail: params.response?.url ?? params.entry?.text ?? params.exceptionDetails?.exception?.description,
  }));
  const modelErrors = report.browserEvents.filter(event => event.phase.includes('/pwa-mobile-'));
  if (modelErrors.length) report.errors.push('Unexpected errors in generated applications. See browserEvents.');
  await writeFile(join(evidence, 'pwa-mobile-browser.json'), JSON.stringify(report, null, 2) + '\n');
  console.log(JSON.stringify({ browser: report.browser, checks: report.checks.length, errors: report.errors }));
  if (report.errors.length) process.exitCode = 1;
}
