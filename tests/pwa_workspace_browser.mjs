/** Exercise the single ABS-generated project in a disposable Chromium profile. */
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { once } from 'node:events';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';

const [destination, executable, evidenceDirectory, workDirectory, previousRelease] = process.argv.slice(2);
if (!workDirectory) {
  throw new Error('Usage: node tests/pwa_workspace_browser.mjs PROJECT BROWSER EVIDENCE WORK [PREVIOUS_RELEASE]');
}
const load = path => import(pathToFileURL(resolve(destination, path)));
const { buildRelease } = await load('build/build.mjs');
const { staticServer } = await load('build/serve.mjs');
const { applicationScope } = await load('app/scope.mjs');
const { project } = await load('app/project.mjs');
const { files, release } = buildRelease();
const report = { browser: '', executable, node: process.version, project: destination, release, previousRelease, checks: [], errors: [] };
const record = (check, data = {}) => report.checks.push({ check, ...data });
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const mount = '/preview/workspace/';
if (previousRelease) assert.match(previousRelease, /^[a-f0-9]{64}$/);
const served = previousRelease ? new Map(await Promise.all([...files.keys()].map(async path =>
  [path, await readFile(join(destination, 'dist', previousRelease, path))]))) : files;
if (previousRelease) {
  assert.ok(served.get('service-worker.js').includes(previousRelease));
  assert.notEqual(previousRelease, release);
}
const server = staticServer(served, mount);
server.listen(0, '127.0.0.1');
await once(server, 'listening');
const base = `http://127.0.0.1:${server.address().port}${mount}`;
const scope = applicationScope(project.slug, base);
await mkdir(workDirectory, { recursive: true });
await mkdir(evidenceDirectory, { recursive: true });
const profile = await mkdtemp(join(workDirectory, 'workspace-chromium-'));
const chrome = spawn(executable, [
  '--remote-debugging-port=0', `--user-data-dir=${resolve(profile)}`, '--no-first-run',
  '--no-default-browser-check', '--disable-background-networking', 'about:blank',
], { stdio: 'ignore' });
chrome.on('error', error => report.errors.push(error.message));

async function until(fn, label, attempts = 80) {
  for (let attempt = 0; attempt < attempts; attempt++) {
    const value = await fn();
    if (value) return value;
    await delay(200);
  }
  throw new Error(`Timed out: ${label}`);
}

async function connect(url) {
  const socket = new WebSocket(url);
  await new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true });
    socket.addEventListener('error', reject, { once: true });
  });
  const requests = new Map();
  let id = 0;
  socket.addEventListener('message', ({ data }) => {
    const message = JSON.parse(data);
    const pending = requests.get(message.id);
    if (!pending) return;
    requests.delete(message.id);
    clearTimeout(pending.timer);
    if (message.error) pending.reject(new Error(message.error.message));
    else pending.resolve(message.result);
  });
  return {
    close: () => socket.close(),
    send(method, params = {}) {
      return new Promise((resolve, reject) => {
        const request = ++id;
        const timer = setTimeout(() => {
          requests.delete(request);
          reject(new Error(`Protocol timeout: ${method}`));
        }, 15000);
        requests.set(request, { resolve, reject, timer });
        socket.send(JSON.stringify({ id: request, method, params }));
      });
    },
  };
}

let browser;
let tab;
try {
  const port = await until(async () => {
    try {
      return (await readFile(join(profile, 'DevToolsActivePort'), 'utf8')).split(/\r?\n/)[0];
    } catch {
      return undefined;
    }
  }, 'Chromium debug protocol');
  const debug = `http://127.0.0.1:${port}`;
  const version = await (await fetch(debug + '/json/version')).json();
  report.browser = version.Browser;
  browser = await connect(version.webSocketDebuggerUrl);
  const targets = await (await fetch(debug + '/json/list')).json();
  tab = await connect(targets.find(target => target.type === 'page').webSocketDebuggerUrl);
  const send = (method, params) => tab.send(method, params);
  async function evaluate(expression) {
    const response = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (response.exceptionDetails) throw new Error(response.exceptionDetails.exception?.description ?? response.exceptionDetails.text);
    return response.result.value;
  }
  const check = (expression, label) => until(() => evaluate(`(async () => Boolean(await (${expression})))()`), label);
  const click = selector => evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
  const navigate = async url => {
    const timeOrigin = await evaluate('performance.timeOrigin');
    const previous = await evaluate("location.href.split('#')[0]");
    const result = await send('Page.navigate', { url });
    assert.equal(result.errorText, undefined);
    if (previous === url.split('#')[0]) await send('Page.reload');
    await check(`performance.timeOrigin !== ${timeOrigin} && document.readyState === 'complete' && document.querySelector('#current-theme')?.textContent`, url);
  };
  const screenshot = async file => {
    const result = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
    await writeFile(join(evidenceDirectory, file), Buffer.from(result.data, 'base64'));
  };
  const selectPage = async id => {
    await evaluate(`location.hash = ${JSON.stringify(id)}`);
    await check(`!document.querySelector('#${id}').hidden`, id);
  };

  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await navigate(base);
  await check("document.querySelector('#offline').textContent === 'Ready offline'", 'worker precaches release');
  await navigate(scope.start);
  await check('navigator.serviceWorker.controller', 'worker controls start URL');
  const manifest = await send('Page.getAppManifest');
  assert.equal(manifest.errors.filter(error => error.critical).length, 0);
  assert.equal(new URL(manifest.manifest?.startUrl ?? JSON.parse(manifest.data).start_url, manifest.url).href, scope.start);
  const appId = await send('Page.getAppId');
  assert.equal(appId.appId, scope.start);
  const installability = await send('Page.getInstallabilityErrors');
  assert.deepEqual(installability.installabilityErrors, []);
  record('Nested manifest, installability and worker scope', { identity: appId.appId,
    scope: await evaluate('navigator.serviceWorker.ready.then(r => r.scope)') });
  if (previousRelease) {
    await verifyInstalledUpdate();
  } else {
    await verifyWorkspace();
  }

  async function verifyInstalledUpdate() {
    const browserTab = tab;
    const manifestId = scope.start;
    const preferences = "document.querySelector('#theme').value + ':' + document.querySelector('#compact').checked";
    const savedRecord = "document.querySelector('#records').textContent.includes('Brave offline record')";
    const checkCache = releaseId => evaluate(`caches.has(${JSON.stringify(scope.cachePrefix + releaseId)})`);
    const waitForCache = releaseId => until(() => checkCache(releaseId), `cache for ${releaseId}`);

    // Brave does not expose the PWA CDP domain. Install through its browser UI,
    // then use the installed manifest identity for the native app relaunch.
    const appId = digest(Buffer.from(digest(manifestId), 'hex')).slice(0, 32).replace(/./g, digit =>
      'abcdefghijklmnop'[Number.parseInt(digit, 16)]);
    const pageIds = async () => new Set((await (await fetch(debug + '/json/list')).json()).map(page => page.id));
    async function connectInstalled(previousIds, attempts) {
      const target = await until(async () => {
        const pages = await (await fetch(debug + '/json/list')).json();
        return pages.find(page => !previousIds.has(page.id) && page.url === scope.start);
      }, 'standalone app target', attempts);
      tab = await connect(target.webSocketDebuggerUrl);
      await check("matchMedia('(display-mode: standalone)').matches && navigator.serviceWorker.controller && document.querySelector('#current-theme')?.textContent", 'standalone app is running');
      return target.id;
    }

    const beforeInstall = await pageIds();
    await send('Page.bringToFront');
    console.log(`Install Workspace Field Notes in the isolated Brave window at ${manifestId}`);
    const targetId = await connectInstalled(beforeInstall, 1200);
    await waitForCache(previousRelease);
    record('Installed through Brave UI and launched the original release in a standalone window', { manifestId, appId });

    await selectPage('data');
    await click('#new-record');
    await evaluate(`(() => {
      const form = document.querySelector('#record-form');
      form.elements.namedItem('name').value = 'Brave offline record';
      form.requestSubmit();
    })()`);
    await check(savedRecord, 'record saved in the installed app');
    await selectPage('settings');
    await evaluate(`(() => {
      const theme = document.querySelector('#theme');
      theme.value = 'warm-coral-light';
      theme.dispatchEvent(new Event('change', { bubbles: true }));
    })()`);
    await click('#compact');
    assert.equal(await evaluate(preferences), 'warm-coral-light:true');
    const storage = await evaluate(`Object.fromEntries(Object.entries(localStorage).filter(([key]) =>
      key.startsWith(${JSON.stringify(scope.storagePrefix)})))`);
    assert.ok(Object.values(storage).some(value => value.includes('Brave offline record')));
    assert.ok(Object.values(storage).some(value => value.includes('warm-coral-light')));
    record('Record and preferences stored in the app’s localStorage namespace');

    // Keep the origin and install identity while serving the complete corrected build.
    for (const [path, bytes] of files) served.set(path, bytes);
    await evaluate('navigator.serviceWorker.ready.then(r => r.update())');
    await check("!document.querySelector('#update-notice').hidden", 'corrected release is waiting for consent');
    const oldTimeOrigin = await evaluate('performance.timeOrigin');
    await click('#update');
    await click('#update-confirm button[value=cancel]');
    assert.equal(await evaluate('performance.timeOrigin'), oldTimeOrigin);
    assert.ok(await checkCache(previousRelease));
    assert.ok(await evaluate('navigator.serviceWorker.ready.then(r => Boolean(r.waiting))'));
    await click('#update');
    await click('#update-confirm button[value=update]');
    await check(`performance.timeOrigin !== ${oldTimeOrigin} && navigator.serviceWorker.controller && document.querySelector('#current-theme')?.textContent`, 'installed app reloaded after approval');
    await waitForCache(release);
    assert.equal(await checkCache(previousRelease), false);
    assert.equal(await evaluate(preferences), 'warm-coral-light:true');
    await selectPage('data');
    await check(savedRecord, 'record survived the installed app update');
    assert.deepEqual(await evaluate(`Object.fromEntries(Object.entries(localStorage).filter(([key]) =>
      key.startsWith(${JSON.stringify(scope.storagePrefix)})))`), storage);
    record('Approved update applied the corrected release in the installed app and preserved localStorage', {
      from: previousRelease, to: release,
    });

    // Close the app document and remove the server before attempting a fresh navigation.
    await browser.send('Target.closeTarget', { targetId });
    tab.close();
    tab = browserTab;
    await send('Page.navigate', { url: 'about:blank' });
    await check("location.href === 'about:blank'", 'browser tab is blank');
    await new Promise((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
    await assert.rejects(fetch(scope.start), error => error.cause?.code === 'ECONNREFUSED');
    for (const [route, assertion] of [['settings', `(${preferences}) === 'warm-coral-light:true'`], ['data', savedRecord]]) {
      await send('Page.navigate', { url: 'about:blank' });
      await check("location.href === 'about:blank'", 'fresh navigation starts outside the app');
      await navigate(`${scope.start}#${route}`);
      assert.equal(await evaluate('location.hash'), '#' + route);
      await check(`!document.querySelector('#${route}').hidden && (${assertion})`, `saved ${route} visible from a cold offline direct link`);
    }
    record('Cold offline direct links opened Settings and Data with saved values', { routes: ['#settings', '#data'], server: 'ECONNREFUSED' });

    const beforeRelaunch = await pageIds();
    const launcher = spawn(executable, [`--user-data-dir=${resolve(profile)}`, `--app-id=${appId}`], { stdio: 'ignore' });
    launcher.on('error', error => report.errors.push(error.message));
    await connectInstalled(beforeRelaunch);
    await selectPage('data');
    await check(savedRecord, 'installed app reopened offline with the saved record');
    await selectPage('settings');
    assert.equal(await evaluate(preferences), 'warm-coral-light:true');
    browserTab.close();
    record('Installed app reopened offline in a standalone window with saved data and settings');
  }

  async function verifyWorkspace() {
    await screenshot('pwa-workspace-desktop.png');
    await click('#navigation-toggle');
    assert.equal(await evaluate("document.querySelector('#navigation').hidden"), true);
    await click('#navigation-toggle');
    await click('#inspector-toggle');
    assert.equal(await evaluate("document.querySelector('#inspector').hidden"), true);
    await click('#inspector-toggle');
    record('Desktop workspace and both disclosures');

    await selectPage('data');
    await click('#new-record');
    await evaluate("document.querySelector('#record-form [name=name]').value = '   '; document.querySelector('#record-form').requestSubmit()");
    assert.equal(await evaluate("document.querySelector('#record-form [name=name]').validity.customError"), true);
    const fillRecord = async (name, notes) => evaluate(`(() => {
      const form = document.getElementById('record-form');
      const name = form.elements.namedItem('name');
      name.value = ${JSON.stringify(name)};
      name.dispatchEvent(new Event('input'));
      form.elements.notes.value = ${JSON.stringify(notes)};
      form.elements.state.value = 'Complete';
      form.requestSubmit();
    })()`);
    await fillRecord('Test record', '<b>Plain text</b>');
    await click('#view-record');
    assert.equal(await evaluate("document.querySelector('#record-view-notes').textContent"), '<b>Plain text</b>');
    await click('#record-view button');
    await click('#edit-record');
    await fillRecord('Updated record', 'Retained across the update');
    await click('#delete-record');
    await click('#record-confirm button[value=cancel]');
    assert.equal(await evaluate("document.querySelector('#records').textContent.includes('Updated record')"), true);
    await navigate(scope.start + '#data');
    await check("document.querySelector('#records').textContent.includes('Updated record')", 'record survives navigation');
    record('Record validation, create, selection, safe view, edit, cancel and persistence');

    await selectPage('settings');
    const colors = await evaluate(`[...document.querySelector('#theme').options].map(option => {
      const select = document.querySelector('#theme');
      select.value = option.value;
      select.dispatchEvent(new Event('change', { bubbles: true }));
      return [option.text, getComputedStyle(document.documentElement).getPropertyValue('--background').trim()];
    })`);
    assert.deepEqual(colors.map(([, color]) => color.toUpperCase()), ['#101418', '#101A18', '#111923', '#F2F5F9', '#261915', '#F7EBE4']);
    await click('#compact');
    await navigate(scope.start + '#settings');
    assert.equal(await evaluate("document.querySelector('#theme').value + ':' + document.querySelector('#compact').checked"), 'warm-coral-light:true');
    record('All six themes switch immediately and settings survive navigation', { colors });

    await send('Page.bringToFront');
    await send('Emulation.setFocusEmulationEnabled', { enabled: true });
    await selectPage('controls');
    await evaluate("document.querySelector('#input-tab').focus()");
    await check("document.activeElement.id === 'input-tab'", 'inputs tab has focus');
    await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'ArrowRight', code: 'ArrowRight', windowsVirtualKeyCode: 39 });
    await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'ArrowRight', code: 'ArrowRight', windowsVirtualKeyCode: 39 });
    const nativeArrow = await evaluate("document.activeElement.id === 'feedback-tab'");
    if (!nativeArrow) {
      await evaluate("document.querySelector('#input-tab').dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true, cancelable: true }))");
    }
    await check("document.activeElement.id === 'feedback-tab'", 'right arrow selects next tab');
    await click('#feedback-panel summary');
    assert.equal(await evaluate("document.querySelector('#feedback-panel details').open"), true);
    await click('#show-preview');
    assert.equal(await evaluate("document.querySelector('#control-preview').open"), true);
    await click('#control-preview button');
    await click('#input-tab');
    await evaluate(`(() => {
      const form = document.querySelector('#controls-form');
      form.elements.title.value = 'Preview title';
      form.elements.notes.value = 'Preview note';
      form.elements.category.value = 'Reference';
      form.elements.presentation.value = 'Cards';
      form.elements.pinned.checked = true;
      form.elements.priority.value = 5;
      form.elements.priority.dispatchEvent(new Event('input'));
      form.requestSubmit();
    })()`);
    assert.deepEqual(await evaluate("[...document.querySelectorAll('#preview-values dd')].map(el => el.textContent)"),
      ['Preview title', 'Preview note', 'Reference', 'Cards', 'Yes', '5']);
    assert.equal(await evaluate("document.querySelector('#priority-value').value"), '5');
    await click('#control-preview button');
    await click('#controls-form button[type=reset]');
    await check("document.querySelector('#priority-value').value === '3'", 'controls reset');
    record('Keyboard tabs, disclosures and all functional control input types', { nativeArrow });

    await send('Emulation.setDeviceMetricsOverride', { width: 820, height: 1180, deviceScaleFactor: 1, mobile: true });
    await check("document.querySelector('#navigation').hidden && document.documentElement.scrollWidth === innerWidth", 'tablet layout');
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
    await send('Emulation.setTouchEmulationEnabled', { enabled: true });
    async function tap(selector) {
      const [x, y] = await evaluate(`(() => {
        const {x,y,width,height} = document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect();
        return [x + width / 2, y + height / 2];
      })()`);
      await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
      await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    }
    await tap('#navigation-toggle');
    await check("!document.querySelector('#navigation').hidden", 'touch opens navigation');
    await tap('nav [href="#about"]');
    await check("!document.querySelector('#about').hidden && document.querySelector('#navigation').hidden", 'touch opens About');
    assert.equal(await evaluate("document.querySelector('#version').textContent"), project.version);
    assert.equal(await evaluate("document.querySelector('#about article h2').textContent"), project.name);
    assert.equal(await evaluate('document.documentElement.scrollWidth'), 390);
    await screenshot('pwa-workspace-mobile.png');
    record('Tablet and 390px phone layouts, touch navigation and generated About metadata');
    await send('Emulation.setTouchEmulationEnabled', { enabled: false });
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

    const unrelatedCache = scope.cachePrefix.replace('/workspace/', '/workspace/child/') + 'b'.repeat(64);
    await evaluate(`caches.open(${JSON.stringify(unrelatedCache)}).then(() => localStorage.setItem('unrelated-fixture', 'keep'))`);
    // Swap only the files of this generated project in the test server.
    const updateHtml = Buffer.from(files.get('index.html').toString().replace('Recent records', 'Latest records'));
    const second = digest(updateHtml);
    const originalWorker = files.get('service-worker.js');
    const originalHtml = files.get('index.html');
    const changedWorker = originalWorker.toString()
      .replace(release, second)
      .replace(digest(originalHtml), digest(updateHtml));
    files.set('service-worker.js', Buffer.from(changedWorker));
    await evaluate('navigator.serviceWorker.ready.then(r => r.update()).then(() => true, () => false)');
    await check("navigator.serviceWorker.ready.then(r => r.waiting || r.installing).then(w => !w)", 'mixed release rejected');
    assert.ok((await evaluate('caches.keys()')).includes(scope.cachePrefix + release));
    assert.ok(!(await evaluate('caches.keys()')).includes(scope.cachePrefix + second));
    files.set('index.html', updateHtml);
    await evaluate('navigator.serviceWorker.ready.then(r => r.update())');
    await check("!document.querySelector('#update-notice').hidden", 'update waits for consent');
    await selectPage('workspace');
    assert.equal(await evaluate("document.querySelector('.activity h2').textContent"), 'Recent records');
    await click('#update');
    await click('#update-confirm button[value=cancel]');
    assert.equal(await evaluate("document.querySelector('.activity h2').textContent"), 'Recent records');
    await click('#update');
    await click('#update-confirm button[value=update]');
    await check("document.querySelector('.activity h2')?.textContent === 'Latest records'", 'consent reloads updated release');
    await check('navigator.serviceWorker.controller', 'updated release has a controller');
    const cacheKeys = await evaluate('caches.keys()');
    assert.ok(cacheKeys.includes(unrelatedCache));
    assert.ok(cacheKeys.includes(scope.cachePrefix + second));
    assert.ok(!cacheKeys.includes(scope.cachePrefix + release));
    assert.equal(await evaluate("localStorage.getItem('unrelated-fixture')"), 'keep');
    record('Mixed release rejection, consent, activation and exact cache cleanup');

    // Remove the network path altogether. A fresh page load still uses the worker.
    await new Promise(resolve => server.close(resolve));
    await send('Page.navigate', { url: 'about:blank' });
    await check("location.href === 'about:blank'", 'close the app document');
    await navigate(scope.start);
    await selectPage('data');
    assert.equal(await evaluate("document.querySelector('#records').textContent.includes('Updated record')"), true);
    await evaluate("[...document.querySelectorAll('#records button')].find(button => button.textContent.startsWith('Updated record')).click()");
    await click('#delete-record');
    await click('#record-confirm button[value=delete]');
    await check("!document.querySelector('#records').textContent.includes('Updated record')", 'offline deletion');
    await selectPage('settings');
    assert.equal(await evaluate("document.querySelector('#theme').value + ':' + document.querySelector('#compact').checked"), 'warm-coral-light:true');
    await click('#reset-preferences');
    await send('Page.navigate', { url: 'about:blank' });
    await check("location.href === 'about:blank'", 'close the offline app document');
    try {
      await navigate(scope.start + '#settings');
      record('Server-off cold navigation directly to a hash route');
    } catch (error) {
      report.errors.push(`Offline hash route: ${error.message}`);
      process.exitCode = 1;
      await navigate(scope.start);
      await selectPage('settings');
    }
    assert.equal(await evaluate("document.querySelector('#theme').value"), 'open-foto-touch-default');
    await selectPage('data');
    assert.equal(await evaluate("document.querySelector('#records').textContent.includes('Updated record')"), false);
    record('Server-off cold navigation, offline CRUD and settings persistence');

    server.listen(Number(new URL(base).port), '127.0.0.1');
    await once(server, 'listening');
    try {
      await browser.send('PWA.install', { manifestId: scope.start, installUrlOrBundleUrl: scope.start });
      try {
        const state = await browser.send('PWA.getOsAppState', { manifestId: scope.start });
        const launched = await browser.send('PWA.launch', { manifestId: scope.start });
        const installedUrl = await until(async () => {
          const { targetInfo } = await browser.send('Target.getTargetInfo', { targetId: launched.targetId });
          return targetInfo.url.startsWith(scope.start) ? targetInfo.url : undefined;
        }, 'launch installed workspace');
        record('Native Chromium installation and launch', { installedUrl, state });
      } finally {
        await browser.send('PWA.uninstall', { manifestId: scope.start });
      }
    } catch (error) {
      report.installationLimitation = error.message;
    }
  }
} catch (error) {
  report.errors.push(error.stack);
  process.exitCode = 1;
} finally {
  if (server.listening) server.close();
  tab?.close();
  if (browser) {
    await browser.send('Browser.close').catch(() => {});
    browser.close();
  } else chrome.kill();
  const filename = previousRelease ? 'pwa-workspace-brave-windows.json' : 'pwa-workspace-browser-windows.json';
  await writeFile(join(evidenceDirectory, filename), JSON.stringify(report, null, 2) + '\n');
  console.log(JSON.stringify(report, null, 2));
}
