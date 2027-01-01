import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { buildRelease } from '../build/build.mjs';
import { applicationScope, inventoryKey, obsoleteCaches } from '../app/scope.mjs';
import { defaultTheme, palettes, themeRoles } from '../app/theme.mjs';
import { bindInstall } from '../app/pwa.mjs';
import { project } from '../app/project.mjs';
import { backupFor, findRecords, validateBackup } from '../app/records.mjs';

test('records round-trip, filter through title or notes, and reject malformed data', () => {
  const finished = { id: 'a', title: 'First', notes: 'WATER', done: true, updated: 1 };
  const open = { id: 'b', title: 'Water plants', notes: '', done: false, updated: 2 };
  const records = [finished, open];
  assert.deepEqual(validateBackup(JSON.parse(JSON.stringify(backupFor(records)))), records);
  assert.deepEqual(findRecords(records, ' water '), [open, finished]);
  assert.deepEqual(findRecords(records, 'water', 'done'), [finished]);
  assert.deepEqual(findRecords(records, 'water', 'open'), [open]);
  assert.throws(() => validateBackup(backupFor([finished, finished])), /duplicate/);
  assert.throws(() => validateBackup(backupFor([{ ...open, title: ' ' }])), /invalid/);
});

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

test('manifest identity preserves the deployment ID across deployment paths and launch URL changes', () => {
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
  const asset = base + 'application.mjs';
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

test('generated palettes map to shared roles and unknown IDs use the default', () => {
  assert.deepEqual(themeRoles('unknown'), themeRoles(defaultTheme));
  assert.equal(themeRoles(defaultTheme).background, palettes.get(defaultTheme)?.colors.background ?? '#f5f2ea');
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
