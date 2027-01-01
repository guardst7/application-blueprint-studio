/** Stable deployment URL identity and disjoint Cache Storage and localStorage prefixes. */
export function applicationScope(slug, deployment) {
  const root = new URL('./', deployment);
  const start = new URL(root);
  start.searchParams.set('app', slug);
  const key = JSON.stringify([slug, root.href]);
  return {
    root: root.href,
    start: start.href,
    cachePrefix: `abs-pwa-cache:${key}:`,
    storagePrefix: `abs-pwa-storage:${key}:`,
  };
}

/** Accept only keys with this exact namespace and the release format emitted by the builder. */
export function obsoleteCaches(names, prefix, active) {
  return names.filter(name => name !== active && name.startsWith(prefix) &&
    /^[a-f0-9]{64}$/.test(name.slice(prefix.length)));
}

/** Intercept app navigations and known inventory entries only. */
export function inventoryKey(request, root, start, inventory) {
  if (request.method !== 'GET') return null;
  const url = new URL(request.url);
  // Chrome can expose the fragment of a cold navigation in the worker's request.
  // The fragment selects a page in the shell and never identifies a separate asset.
  url.hash = '';
  const home = new URL('index.html', root);
  if (request.mode === 'navigate' && [root, start, home.href].includes(url.href)) {
    return home.href;
  }
  return inventory.has(url.href) ? url.href : null;
}
