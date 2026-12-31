import { project } from './project.mjs';
import { applicationScope } from './scope.mjs';
import { openValue } from './storage.mjs';
import { palettes } from './palettes.mjs';
import { applyTheme, defaultTheme } from './theme.mjs';
import { exampleRecords, setupRecords, validRecords } from './records.mjs';
import { setupControls } from './controls.mjs';
import { setupPwa } from './pwa.mjs';

const get = id => document.getElementById(id);
const report = message => { get('status').textContent = message; };
const scope = applicationScope(project.slug, new URL('./', import.meta.url));
const defaults = { theme: defaultTheme, compact: false };
const preferences = openValue(scope.storagePrefix, 'preferences', defaults,
  value => Object.hasOwn(palettes, value?.theme) && typeof value.compact === 'boolean', report);
const records = openValue(scope.storagePrefix, 'records', exampleRecords, validRecords, report);
const pages = [...document.querySelectorAll('main > .page')];
const links = [...get('navigation').querySelectorAll('a')];
const compactScreen = matchMedia('(max-width: 64rem)');
let page = 'workspace';
let selected;

const context = {
  workspace: ['Overview', 'Open a record or choose an example from the navigation.'],
  data: ['Record selection', 'Select a record to view its details or make changes.'],
  controls: ['Control examples', 'Use the tabs to switch between inputs and feedback.'],
  settings: ['Preferences', 'Theme and spacing changes apply across the workspace.'],
  about: ['Application', project.name],
};

function renderInspector() {
  const [title, detail] = page === 'data' && selected
    ? [selected.name, selected.notes || selected.state]
    : context[page];
  get('context-title').textContent = title;
  get('context-detail').textContent = detail;
}

function panel(id, visible) {
  get(id).hidden = !visible;
  get(`${id}-toggle`).setAttribute('aria-expanded', visible);
}

function showPage(moveFocus) {
  const active = pages.find(section => `#${section.id}` === location.hash) ?? pages[0];
  page = active.id;
  for (const section of pages) section.hidden = section !== active;
  for (const link of links) {
    if (link.hash === `#${page}`) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  renderInspector();
  if (moveFocus) active.querySelector('h1').focus({ preventScroll: true });
}

for (const id of ['navigation', 'inspector']) {
  get(`${id}-toggle`).addEventListener('click', () => panel(id, get(id).hidden));
}
for (const link of links) {
  link.addEventListener('click', () => {
    if (compactScreen.matches) {
      panel('navigation', false);
      showPage(true);
    }
  });
}
const resetPanels = () => {
  panel('navigation', !compactScreen.matches);
  panel('inspector', !compactScreen.matches);
};
compactScreen.addEventListener('change', resetPanels);
window.addEventListener('hashchange', () => {
  showPage(true);
  window.scrollTo(0, 0);
});

for (const [id, palette] of Object.entries(palettes)) get('theme').add(new Option(palette.name, id));
function showPreferences() {
  const { theme, compact } = preferences.read();
  applyTheme(theme);
  get('theme').value = theme;
  get('compact').checked = compact;
  get('current-theme').textContent = palettes[theme].name;
  document.documentElement.dataset.compact = compact;
}
get('preferences').addEventListener('submit', event => event.preventDefault());
get('preferences').addEventListener('change', () => {
  const saved = preferences.write({ theme: get('theme').value, compact: get('compact').checked });
  showPreferences();
  if (saved) report('Preferences saved.');
});
get('reset-preferences').addEventListener('click', () => {
  const removed = preferences.remove();
  showPreferences();
  if (removed) report('Preferences restored.');
});

setupRecords(records, report, (items, current) => {
  selected = current;
  get('record-count').textContent = items.length;
  const open = items.filter(record => record.state !== 'Complete').length;
  get('record-summary').textContent = `${open} open · ${items.length - open} complete`;
  get('no-recent').hidden = items.length > 0;
  get('recent-records').replaceChildren(...items.slice(0, 4).map(record => {
    const li = document.createElement('li');
    li.className = 'row';
    const name = document.createElement('span');
    const state = document.createElement('span');
    name.textContent = record.name;
    state.className = 'record-state';
    state.textContent = record.state;
    li.append(name, state);
    return li;
  }));
  renderInspector();
});

get('version').textContent = project.version;
showPreferences();
resetPanels();
showPage(false);
setupControls();
setupPwa(scope);
