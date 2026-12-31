/** Use a browser install prompt when available and specific instructions otherwise. */
export function bindInstall(window, button, help) {
  const standalone = () => window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone;
  let prompt;
  button.hidden = Boolean(standalone());
  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault();
    prompt = event;
    button.hidden = Boolean(standalone());
  });
  window.addEventListener('appinstalled', () => {
    prompt = undefined;
    button.hidden = true;
    if (help.open) help.close();
  });
  button.addEventListener('click', async () => {
    if (!prompt) {
      help.showModal();
      return;
    }
    const current = prompt;
    prompt = undefined;
    try {
      await current.prompt();
    } catch {
      if (!button.hidden && !help.open) help.showModal();
    }
  });
}

/** Register the worker under the deployment root and apply an update only after consent. */
export function setupPwa(scope) {
  const get = id => document.getElementById(id);
  bindInstall(window, get('install'), get('install-help'));
  const worker = navigator.serviceWorker;
  const status = get('offline');
  if (!worker || !window.isSecureContext) {
    status.textContent = 'Offline mode requires HTTPS or localhost';
    return;
  }

  let registration;
  let applying = false;
  function showStatus() {
    const ready = registration?.active?.state === 'activated';
    status.textContent = ready
      ? (navigator.onLine ? 'Ready offline' : 'Offline · ready')
      : (navigator.onLine ? 'Offline access unavailable' : 'Offline · download required');
    get('update-notice').hidden = !registration?.waiting || !registration.active;
  }
  async function initialize() {
    try {
      registration = await worker.register(new URL('service-worker.js', scope.root), {
        scope: scope.root,
        type: 'module',
        updateViaCache: 'none',
      });
      const observe = () => registration.installing?.addEventListener('statechange', showStatus);
      registration.addEventListener('updatefound', observe);
      observe();
      worker.ready.then(showStatus);
    } catch {
      // The normal static page still works when the worker cannot be installed.
    }
    showStatus();
  }
  get('update').addEventListener('click', () => {
    if (!registration?.waiting || document.querySelector('dialog[open]')) return;
    get('update-confirm').returnValue = 'cancel';
    get('update-confirm').showModal();
  });
  get('update-confirm').addEventListener('close', () => {
    const waiting = registration?.waiting;
    if (get('update-confirm').returnValue !== 'update' || !waiting) return;
    applying = true;
    get('update').disabled = true;
    waiting.addEventListener('statechange', () => {
      if (waiting.state === 'activated' && applying) location.reload();
      if (waiting.state === 'redundant') {
        applying = false;
        get('update').disabled = false;
        showStatus();
      }
    });
    waiting.postMessage('activate-workspace-update');
  });
  worker.addEventListener('controllerchange', () => {
    if (applying) {
      applying = false;
      location.reload();
    } else showStatus();
  });
  window.addEventListener('online', showStatus);
  window.addEventListener('offline', showStatus);
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && navigator.onLine) registration?.update().catch(() => {});
  });
  initialize();
}
