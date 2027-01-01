import { backupFor, historyLimit, newSession, tools, validateBackup } from './session.mjs';
import { download, get, initializeShell, localDocument, readBackup } from './shell.mjs';

const storage = localDocument('tools-v1');
const settings = initializeShell();
const restore = get('restore-confirm');
const chart = get('chart');
let session = newSession();
let incoming;
let guides = settings.preferences.showGuides !== false;
try {
  const saved = storage.read();
  if (saved !== null) session = validateBackup(saved);
} catch {
  get('status').textContent = 'Saved session could not be read. Import a session file to replace it.';
}
let view = session.active;
const groupFor = id => tools.has(id) ? 'tools' : 'session';

function persist(candidate) {
  try {
    storage.write(backupFor(candidate));
    session = candidate;
    return true;
  } catch {
    get('status').textContent = 'Could not save this change. Check available browser storage.';
    return false;
  }
}

function mark(name, attributes) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

function renderResult() {
  const tool = tools.get(session.active);
  const result = tool.calculate(session.inputs[session.active]);
  const axes = guides ? [mark('path', { d: 'M20 90H340 M180 15V165', class: 'guides' })] : [];
  get('chart-title').textContent = tool.label + '. ' + result.value + '. ' + result.explanation;
  chart.replaceChildren(get('chart-title'), ...axes, ...result.marks.map(([name, attrs]) => mark(name, attrs)));
  get('tool-heading').textContent = tool.label;
  get('result').value = result.value;
  get('summary').textContent = result.value;
  get('explanation').textContent = result.explanation;
}

/** Keep range input focus and drag interactions stable while redrawing the stage. */
function renderControls() {
  const id = session.active;
  const tool = tools.get(id);
  get('tool-controls').replaceChildren(...tool.fields.map(({ id: field, label: name, type, min, max, step, choices }) => {
    const label = document.createElement('label');
    label.textContent = name;
    const control = document.createElement(type === 'select' ? 'select' : 'input');
    control.id = 'input-' + field;
    const value = session.inputs[id][field];
    if (type === 'select') {
      for (const [key, text] of Object.entries(choices)) control.add(new Option(text, key));
    } else control.type = type;
    if (type === 'range') {
      Object.assign(control, { min, max, step });
      control.setAttribute('aria-valuetext', String(value));
    }
    if (type === 'checkbox') {
      control.checked = value;
      label.className = 'inline';
      label.prepend(control);
    } else {
      control.value = value;
      label.append(control);
    }
    control.addEventListener('input', () => {
      const nextValue = type === 'checkbox' ? control.checked : type === 'range' ? control.valueAsNumber : control.value;
      const inputs = { ...session.inputs, [id]: { ...session.inputs[id], [field]: nextValue } };
      if (persist({ ...session, inputs })) {
        if (type === 'range') control.setAttribute('aria-valuetext', String(nextValue));
        get('status').textContent = '';
        renderResult();
      } else if (type === 'checkbox') control.checked = session.inputs[id][field];
      else control.value = session.inputs[id][field];
    });
    return label;
  }));
}

function renderHistory() {
  get('history-empty').hidden = session.history.length > 0;
  get('history-count').textContent = session.history.length + (session.history.length === 1 ? ' saved snapshot' : ' saved snapshots');
  get('history-list').replaceChildren(...session.history.map(item => {
    const tool = tools.get(item.tool);
    const button = document.createElement('button');
    const row = document.createElement('li');
    button.textContent = tool.label + ' · ' + tool.calculate(item.inputs).value + ' · ' + new Date(item.time).toLocaleString();
    button.addEventListener('click', () => {
      const inputs = { ...session.inputs, [item.tool]: item.inputs };
      if (persist({ ...session, active: item.tool, inputs })) {
        show(item.tool);
        document.querySelector('[data-view="' + item.tool + '"]').focus();
      }
    });
    row.append(button);
    return row;
  }));
}

function show(id) {
  if (tools.has(id) && id !== session.active && !persist({ ...session, active: id })) return;
  view = id;
  for (const button of document.querySelectorAll('[data-view]')) button.setAttribute('aria-pressed', String(button.dataset.view === id));
  for (const button of document.querySelectorAll('[data-group]')) button.setAttribute('aria-pressed', String(button.dataset.group === groupFor(id)));
  for (const row of document.querySelectorAll('[data-view-group]')) row.classList.toggle('visible', row.dataset.viewGroup === groupFor(id));
  get('tool').hidden = !tools.has(id);
  get('history').hidden = id !== 'history';
  get('settings').hidden = id !== 'settings';
  if (tools.has(id)) renderControls();
  renderResult();
  renderHistory();
}

for (const button of document.querySelectorAll('[data-view]')) button.addEventListener('click', () => show(button.dataset.view));
let sessionPage = 'history';
for (const button of document.querySelectorAll('[data-group]')) button.addEventListener('click', () => {
  if (!tools.has(view)) sessionPage = view;
  show(button.dataset.group === 'tools' ? session.active : sessionPage);
});
get('snapshot').addEventListener('click', () => {
  const item = { tool: session.active, inputs: session.inputs[session.active], time: Date.now() };
  if (persist({ ...session, history: [item, ...session.history].slice(0, historyLimit) })) {
    renderHistory();
    get('status').textContent = 'Snapshot saved.';
  }
});
get('review').addEventListener('click', () => {
  show('history');
  document.querySelector('[data-view="history"]').focus();
});
get('show-guides').checked = guides;
get('show-guides').addEventListener('change', event => {
  if (settings.save({ showGuides: event.target.checked })) {
    guides = event.target.checked;
    renderResult();
  } else event.target.checked = guides;
});
get('export').addEventListener('click', () => {
  download('tool-session.json', backupFor(session));
  get('backup-status').textContent = 'Session download started.';
});
get('import').addEventListener('change', async event => {
  const input = event.target;
  try {
    incoming = validateBackup(await readBackup(input.files[0]));
    get('restore-detail').textContent = 'Replace both tools’ settings and restore ' + incoming.history.length + ' snapshots.';
    restore.returnValue = 'cancel';
    restore.showModal();
  } catch (error) {
    get('backup-status').textContent = error.message;
  } finally {
    input.value = '';
  }
});
restore.addEventListener('close', () => {
  if (restore.returnValue !== 'restore' || !persist(incoming)) return;
  show('history');
  get('backup-status').textContent = 'Session restored.';
});
show(view);
