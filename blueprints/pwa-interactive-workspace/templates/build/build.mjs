import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { join, resolve, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { project } from '../app/project.mjs';
import { defaultTheme, themeRoles } from '../app/theme.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const worker = new URL('./worker.mjs', import.meta.url);
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const reserved = ['manifest.webmanifest', 'service-worker.js', 'LICENSE'];

/** Build a complete release for an origin-relative deployment directory, with a trailing slash. */
export function buildRelease(deploymentPath = `/${encodeURIComponent(project.slug)}/`) {
  if (Number(process.versions.node.split('.')[0]) < 22) throw new Error('Install Node.js 22 or newer.');
  if (!deploymentPath.startsWith('/') || deploymentPath.includes('//') ||
      !deploymentPath.endsWith('/') || /[\\?#\s\x00-\x1f]/.test(deploymentPath)) {
    throw new Error('Use an origin-relative deployment directory with a trailing slash, or / for the origin root.');
  }
  const identityPath = new URL(deploymentPath, 'https://example.invalid').pathname;
  const files = new Map();
  function collect(dir, prefix = '') {
    for (const entry of readdirSync(dir, { withFileTypes: true }).sort((a, b) =>
      Number(a.name > b.name) - Number(a.name < b.name))) {
      if (!/^[a-z0-9][a-z0-9._-]*$/.test(entry.name)) {
        throw new Error(`Use lowercase portable public file names: ${entry.name}`);
      }
      const path = prefix + entry.name;
      const source = join(dir, entry.name);
      if (entry.isDirectory()) collect(source, path + '/');
      else if (entry.isFile() && !reserved.includes(path)) files.set(path, readFileSync(source));
      else throw new Error(`Unsupported or reserved public file: ${path}`);
    }
  }
  collect(join(root, 'app'));

  const { background } = themeRoles(defaultTheme);
  const manifest = {
    name: project.name,
    short_name: [...project.name].slice(0, 24).join(''),
    description: project.description,
    lang: 'en',
    // IDs resolve against the origin. Keep the original fallback identity even if the launch URL changes.
    id: `${identityPath}?app=${encodeURIComponent(project.slug)}`,
    start_url: `./?app=${encodeURIComponent(project.slug)}`,
    scope: './',
    display: 'standalone',
    background_color: background,
    theme_color: background,
    icons: [192, 512].map(size => ({
      src: `./icons/workspace-${size}.png`,
      sizes: `${size}x${size}`,
      type: 'image/png',
      purpose: size === 512 ? 'any maskable' : 'any',
    })),
  };
  files.set('manifest.webmanifest', Buffer.from(JSON.stringify(manifest, null, 2) + '\n'));
  files.set('LICENSE', readFileSync(join(root, 'LICENSE')));
  const assets = Array.from(files, ([path, bytes]) => [path, sha256(bytes)]);
  const template = readFileSync(worker, 'utf8');
  const marker = '/* BUILD_DESCRIPTOR */ null';
  if (template.split(marker).length !== 2) throw new Error('Expected exactly one worker build marker.');
  const release = sha256(JSON.stringify([project.slug, sha256(template), assets]));
  const descriptor = JSON.stringify({ slug: project.slug, release, assets }, null, 2);
  files.set('service-worker.js', Buffer.from(template.replace(marker, () => descriptor)));
  return { release, files };
}

/** Publish immutable assets under dist/<release>, checking an existing output byte for byte. */
export function writeRelease(parent = join(root, 'dist'), deploymentPath) {
  const { release, files } = buildRelease(deploymentPath);
  mkdirSync(parent, { recursive: true });
  const directory = join(parent, release);
  const stage = mkdtempSync(join(parent, '.workspace-build-'));
  try {
    for (const [path, bytes] of files) {
      const target = join(stage, path);
      mkdirSync(dirname(target), { recursive: true });
      writeFileSync(target, bytes);
    }
    try {
      renameSync(stage, directory);
    } catch (error) {
      if (!['EEXIST', 'ENOTEMPTY', 'EPERM'].includes(error.code)) throw error;
      const present = readdirSync(directory, { recursive: true, withFileTypes: true })
        .filter(entry => !entry.isDirectory()).length;
      if (present !== files.size || [...files].some(([path, bytes]) => !bytes.equals(readFileSync(join(directory, path))))) {
        throw new Error(`Release directory has changed. Move it aside and rebuild: ${directory}`, { cause: error });
      }
    }
    return { directory, release, files };
  } finally {
    // Only remove this invocation's uniquely created staging directory.
    rmSync(stage, { recursive: true, force: true });
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const { directory, files } = writeRelease(undefined, process.argv[2]);
  console.log(`Built ${files.size} static resources in ${directory}`);
}
