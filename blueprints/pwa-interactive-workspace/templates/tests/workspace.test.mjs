import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { buildRelease } from '../build/build.mjs';
import { applicationScope, inventoryKey, obsoleteCaches } from '../app/scope.mjs';
import { defaultTheme, palettes, themeRoles } from '../app/theme.mjs';
import { exampleRecords, validRecords } from '../app/records.mjs';
import { openValue } from '../app/storage.mjs';
import { bindInstall } from '../app/pwa.mjs';
import { project } from '../app/project.mjs';

test('build is deterministic, complete and uses deployment-relative identity', () => {
  const { files, release } = buildRelease();
  assert.deepEqual(buildRelease(), { files, release });
  const index = files.get('index.html').toString();
  const manifest = JSON.parse(files.get('manifest.webmanifest'));
  assert.equal(manifest.name, project.name);
  assert.ok(manifest.short_name);
  assert.equal(manifest.description, project.description);
  assert.equal(manifest.display, 'standalone');
  assert.equal(manifest.id, `/${project.slug}/?app=${encodeURIComponent(project.slug)}`);
  const root = 'https://example.test/';
  const nested = 'https://example.test/tools/workspace/';
  for (const base of [root, nested]) {
    const manifestUrl = new URL('./manifest.webmanifest', base);
    assert.equal(new URL(manifest.scope, manifestUrl).href, base);
    assert.equal(new URL(manifest.start_url, manifestUrl).href, applicationScope(project.slug, base).start);
  }
  assert.notEqual(applicationScope(project.slug, root).start, applicationScope(project.slug, nested).start);
  assert.notEqual(applicationScope('other-slug', root).start, applicationScope(project.slug, root).start);
  for (const [, file] of index.matchAll(/(?:href|src)="\.\/([^"]+)"/g)) assert.ok(files.has(file), file);
  for (const { src, sizes } of manifest.icons) {
    const png = files.get(src.slice(2));
    assert.equal(png.subarray(1, 4).toString(), 'PNG');
    assert.equal(`${png.readUInt32BE(16)}x${png.readUInt32BE(20)}`, sizes);
  }
  const worker = files.get('service-worker.js').toString();
  const descriptor = JSON.parse(worker.match(/= (\{[\s\S]*?\});/)[1]);
  assert.equal(descriptor.release, release);
  assert.deepEqual(descriptor.assets, [...files].filter(([name]) => name !== 'service-worker.js')
    .map(([name, bytes]) => [name, createHash('sha256').update(bytes).digest('hex')]));
  for (const [name, bytes] of files) {
    if (!/\.m?js$/.test(name)) continue;
    const checked = spawnSync(process.execPath, ['--input-type=module', '--check'], { input: bytes });
    assert.equal(checked.status, 0, `${name}: ${checked.stderr}`);
    for (const [, module] of bytes.toString().matchAll(/from ['"](\.\/[^'"]+)['"]/g)) {
      const url = new URL(module, new URL(name, root));
      assert.ok(files.has(url.pathname.slice(1)), `${name} imports ${module}`);
    }
  }
});

test('manifest identity preserves the legacy ID across deployment paths and launch URL changes', () => {
  const origin = 'https://example.test';
  const ids = ['/', `/${project.slug}/`, '/tools/renamed-repository/'].map(path => {
    const manifest = JSON.parse(buildRelease(path).files.get('manifest.webmanifest'));
    const manifestUrl = new URL(`${path}manifest.webmanifest`, origin);
    const legacyId = applicationScope(project.slug, manifestUrl).start;
    const effectiveId = start => new URL(manifest.id, new URL(start, manifestUrl).origin).href;
    assert.equal(effectiveId(manifest.start_url), legacyId);
    assert.equal(effectiveId('./index.html?mode=resume#settings'), legacyId);
    return legacyId;
  });
  assert.equal(new Set(ids).size, ids.length);
  assert.throws(() => buildRelease('//other.test/'), /origin-relative/);
});

test('only the app’s exact deployment and valid older release keys qualify for cleanup', () => {
  const base = 'https://example.test/work/';
  const app = applicationScope('demo', base);
  const others = [
    applicationScope('demo', 'https://example.test/work/edit/'),
    applicationScope('demo', 'https://example.test/workspace/'),
    applicationScope('demo-extra', base),
    applicationScope('other', base),
    applicationScope('demo', 'https://other.test/work/'),
    applicationScope('demo', 'https://example.test/'),
  ];
  const active = app.cachePrefix + 'a'.repeat(64);
  const older = app.cachePrefix + 'b'.repeat(64);
  const unrelated = others.map(scope => scope.cachePrefix + 'b'.repeat(64));
  assert.deepEqual(obsoleteCaches([active, ...unrelated, older, app.cachePrefix + 'notes', 'another-cache'], app.cachePrefix, active), [older]);
  assert.ok(others.every(scope => !scope.storagePrefix.startsWith(app.storagePrefix)));
  const index = base + 'index.html';
  const asset = base + 'workspace.mjs';
  const inventory = new Map([[index, 'digest'], [asset, 'digest']]);
  const key = (url, mode = 'navigate', method = 'GET') => inventoryKey({ method, mode, url }, base, app.start, inventory);
  assert.equal(key(app.start), index);
  assert.equal(key(app.start + '#settings'), index);
  assert.equal(key(index + '#data'), index);
  assert.equal(key(base), index);
  assert.equal(key(asset, 'cors'), asset);
  for (const url of [base + 'edit/', base + '?app=other', base + 'unknown.mjs',
    asset + '?unexpected=1', 'https://example.test/workspace/index.html', 'https://unrelated.test/work/index.html']) {
    assert.equal(key(url), null);
  }
  assert.equal(key(asset, 'cors', 'POST'), null);
});

test('storage initializes, restores, updates and removes only app-owned keys', () => {
  const backing = new Map();
  const storage = { getItem: key => backing.get(key) ?? null, setItem: (key, value) => backing.set(key, value), removeItem: key => backing.delete(key) };
  const messages = [];
  const prefix = applicationScope('demo', 'https://example.test/desk/').storagePrefix;
  const unrelated = applicationScope('demo', 'https://example.test/desk/child/').storagePrefix + 'records';
  backing.set(unrelated, 'keep');
  const open = () => openValue(prefix, 'records', exampleRecords, validRecords, text => messages.push(text), () => storage);
  assert.deepEqual(open().read(), exampleRecords);
  assert.ok(backing.has(prefix + 'records'));
  const changed = [{ id: 'new', name: 'Example', state: 'Complete', notes: '' }];
  assert.equal(open().write(changed), true);
  assert.deepEqual(open().read(), changed);
  assert.equal(open().write([]), true);
  assert.deepEqual(open().read(), []);
  assert.equal(open().remove(), true);
  assert.equal(backing.get(unrelated), 'keep');
  assert.equal(backing.has(prefix + 'records'), false);
  for (const invalid of ['{bad', '{"shape":"bad"}']) {
    backing.set(prefix + 'records', invalid);
    assert.deepEqual(open().read(), exampleRecords);
    assert.equal(backing.get(prefix + 'records'), invalid);
  }
  assert.equal(messages.length, 2);
  const blocked = openValue(prefix, 'records', [], validRecords, text => messages.push(text),
    () => { throw new Error('Storage disabled'); });
  assert.equal(blocked.write(changed), false);
  assert.deepEqual(blocked.read(), changed);
  assert.throws(() => blocked.write(null), /Invalid value/);
  assert.equal(messages.length, 4);
});

test('generated palettes map to shared roles and unknown IDs use the default', () => {
  assert.deepEqual(themeRoles('unknown'), themeRoles(defaultTheme));
  assert.equal(themeRoles(defaultTheme).background, palettes.get(defaultTheme)?.colors.background ?? '#101418');
  for (const [id, tokens] of palettes) {
    const { scheme, ...colors } = themeRoles(id);
    assert.match(scheme, /^(dark|light)$/);
    assert.equal(colors.background, tokens.colors.background);
    assert.equal(colors['on-primary'], tokens.colors.onPrimary);
    Object.values(colors).forEach(color => assert.match(color, /^#[0-9a-f]{6}$/i));
  }
});

test('install button consumes each prompt once and uses focused help as fallback', async () => {
  const window = Object.assign(new EventTarget(), { matchMedia: () => ({ matches: false }), navigator: {} });
  const button = new EventTarget();
  const help = { open: false, showModal() { this.open = true; }, close() { this.open = false; } };
  bindInstall(window, button, help);
  button.dispatchEvent(new Event('click'));
  assert.ok(help.open);
  help.close();
  let prompts = 0;
  const event = Object.assign(new Event('beforeinstallprompt', { cancelable: true }), {
    prompt() { prompts += 1; return Promise.resolve({ outcome: 'dismissed' }); },
  });
  window.dispatchEvent(event);
  assert.ok(event.defaultPrevented);
  button.dispatchEvent(new Event('click'));
  assert.equal(prompts, 1);
  await Promise.resolve();
  button.dispatchEvent(new Event('click'));
  assert.ok(help.open);
  window.dispatchEvent(new Event('appinstalled'));
  assert.ok(button.hidden);
  assert.equal(help.open, false);
});
