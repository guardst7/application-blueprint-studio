import { applicationScope, inventoryKey, obsoleteCaches } from './scope.mjs';

// The builder inserts a release descriptor containing the slug and content inventory.
const { slug, release, assets } = /* BUILD_DESCRIPTOR */ null;
const { root, start, cachePrefix } = applicationScope(slug, self.registration.scope);
const activeCache = cachePrefix + release;
const inventory = new Map(assets.map(([path, digest]) => [new URL(path, root).href, digest]));

/** Download an exact release asset. A partial deploy must leave the active worker usable. */
async function verifiedResponse(url, digest) {
  const download = new URL(url);
  download.searchParams.set('revision', release);
  const response = await fetch(download, { cache: 'reload', redirect: 'error' });
  if (!response.ok) throw new Error(`Could not fetch ${url} (${response.status})`);
  const bytes = await response.clone().arrayBuffer();
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  const actual = Array.from(hash, byte => byte.toString(16).padStart(2, '0')).join('');
  if (actual !== digest) throw new Error(`Incomplete deployment: ${url}`);
  return response;
}

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const downloaded = await Promise.all([...inventory].map(async ([url, digest]) =>
      [url, await verifiedResponse(url, digest)]));
    const existed = await caches.has(activeCache);
    const releaseCache = await caches.open(activeCache);
    try {
      // Sequential writes ensure cleanup cannot race outstanding cache puts.
      for (const [url, response] of downloaded) await releaseCache.put(url, response);
    } catch (error) {
      if (!existed) await caches.delete(activeCache);
      throw error;
    }
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const obsolete = obsoleteCaches(await caches.keys(), cachePrefix, activeCache);
    await Promise.all(obsolete.map(name => caches.delete(name)));
    // Normal navigation picks up the app worker. A root deployment need not claim other pages.
  })());
});

self.addEventListener('message', event => {
  if (event.data !== 'activate-workspace-update' || !event.source?.url) return;
  const url = new URL(event.source.url);
  url.hash = '';
  if (inventoryKey({ url, method: 'GET', mode: 'navigate' }, root, start, inventory) === new URL('index.html', root).href) {
    event.waitUntil(self.skipWaiting());
  }
});

self.addEventListener('fetch', event => {
  const key = inventoryKey(event.request, root, start, inventory);
  if (!key) return;
  event.respondWith((async () => {
    const saved = await caches.match(key, { cacheName: activeCache });
    if (saved) return saved;
    const response = await verifiedResponse(key, inventory.get(key));
    const releaseCache = await caches.open(activeCache);
    await releaseCache.put(key, response.clone());
    return response;
  })());
});
