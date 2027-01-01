/** Shared application shell bindings and deployment-scoped local persistence. */
import { project } from './project.mjs';
import { setupPwa } from './pwa.mjs';
import { applicationScope } from './scope.mjs';
import { applyTheme, defaultTheme, palettes, themeName } from './theme.mjs';

export const get = id => document.getElementById(id);
const { storagePrefix, ...scope } = applicationScope(project.slug, import.meta.url);

/** Bind a small JSON document to this application and deployment. Writes can throw. */
export function localDocument(name) {
  const key = storagePrefix + name;
  return {
    read: () => JSON.parse(localStorage.getItem(key)),
    write: value => localStorage.setItem(key, JSON.stringify(value)),
  };
}

/** Load settings defensively and preserve unrelated fields when saving one preference. */
export function initializeShell() {
  const store = localDocument('preferences-v1');
  let preferences;
  try {
    preferences = store.read();
  } catch {
    get('preferences-status').textContent = 'Saved preferences could not be read.';
  }
  if (!preferences || Array.isArray(preferences) || typeof preferences !== 'object') preferences = {};
  const selected = palettes.size > 1 && palettes.has(preferences.palette) ? preferences.palette : defaultTheme;
  function save(change) {
    try {
      const next = { ...preferences, ...change };
      store.write(next);
      preferences = next;
      get('preferences-status').textContent = 'Preferences saved.';
      return true;
    } catch {
      get('preferences-status').textContent = 'Could not save preferences. Check browser storage.';
      return false;
    }
  }
  function showPalette(id) {
    applyTheme(id);
    get('current-theme').textContent = themeName(id);
  }
  showPalette(selected);
  const chooser = get('palette');
  if (palettes.size > 1) {
    for (const [id, tokens] of palettes) chooser.add(new Option(tokens.name, id));
    chooser.value = selected;
    get('palette-picker').hidden = false;
    chooser.addEventListener('change', () => {
      if (save({ palette: chooser.value })) showPalette(chooser.value);
      else chooser.value = palettes.has(preferences.palette) ? preferences.palette : defaultTheme;
    });
  }
  get('project-version').textContent = project.version;
  setupPwa(scope);
  return { preferences, save };
}

/** Download a JSON data document without sending it to a server. */
export function download(name, data) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Read a user-selected UTF-8 backup, bounded before parsing. */
export async function readBackup(file) {
  if (!file || file.size > 2_000_000) throw new Error('Choose a JSON backup smaller than 2 MB.');
  try {
    return JSON.parse(await file.text());
  } catch {
    throw new Error('The selected file is not valid JSON.');
  }
}
