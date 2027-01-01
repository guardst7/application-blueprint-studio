import { backupFor, findRecords, validateBackup } from './records.mjs';
import { download, get, initializeShell, localDocument, readBackup } from './shell.mjs';

const store = localDocument('records-v1');
const settings = initializeShell();
const form = get('record-form');
const editor = get('editor');
const detail = get('detail');
const removal = get('delete-confirm');
const restore = get('restore-confirm');
let records = [];
let selected;
let editing;
let imported;
let includeComplete = settings.preferences.showComplete !== false;
try {
  const saved = store.read();
  if (saved !== null) records = validateBackup(saved);
} catch {
  get('status').textContent = 'Saved records could not be read. Restore a backup to replace them.';
}

function showPage(focus = false) {
  const requested = location.hash.slice(1);
  const page = ['home', 'records', 'settings'].includes(requested) ? requested : 'home';
  for (const id of ['home', 'records', 'settings']) {
    get(id).hidden = id !== page;
    const link = document.querySelector('nav a[href="#' + id + '"]');
    if (id === page) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  if (focus) get(page + '-heading').focus();
}

function showDetail(record) {
  selected = record;
  get('detail-heading').textContent = record.title;
  get('detail-status').textContent = record.done ? 'Complete' : 'Open';
  get('detail-notes').textContent = record.notes || 'No notes.';
  detail.showModal();
}

function showEditor(record) {
  editing = record;
  form.reset();
  form.elements.title.value = record?.title ?? '';
  form.elements.notes.value = record?.notes ?? '';
  form.elements.done.checked = record?.done ?? false;
  get('editor-heading').textContent = record ? 'Edit record' : 'New record';
  get('editor-error').textContent = '';
  editor.showModal();
}

function fillList(id, items) {
  get(id).replaceChildren(...items.map(record => {
    const item = document.createElement('li');
    const button = document.createElement('button');
    const title = document.createElement('span');
    const tag = document.createElement('small');
    button.className = 'entry';
    title.textContent = record.title;
    tag.textContent = record.done ? 'Complete' : 'Open';
    button.append(title, tag);
    item.append(button);
    button.addEventListener('click', () => showDetail(record));
    return item;
  }));
}

function render() {
  const recent = findRecords(records, '', includeComplete ? 'all' : 'open').slice(0, 3);
  const matches = findRecords(records, get('search').value, get('filter').value);
  get('total').textContent = records.length;
  get('completed').textContent = records.filter(record => record.done).length;
  get('recent-empty').hidden = recent.length > 0;
  get('recent-empty').textContent = records.length ? 'No open records to show.' : 'Create a record to get started.';
  get('record-count').textContent = matches.length ? matches.length + (matches.length === 1 ? ' record' : ' records') : 'No matching records.';
  fillList('recent', recent);
  fillList('list', matches);
}

/** Validate and persist before replacing the visible record list. */
function save(next) {
  const checked = validateBackup(backupFor(next));
  try {
    store.write(backupFor(checked));
  } catch {
    throw new Error('Could not save records. Check available browser storage.');
  }
  records = checked;
  render();
}

for (const button of document.querySelectorAll('[data-new]')) button.addEventListener('click', () => showEditor());
for (const button of document.querySelectorAll('[data-close]')) button.addEventListener('click', () => get(button.dataset.close).close());
get('edit').addEventListener('click', () => { detail.close(); showEditor(selected); });
get('remove').addEventListener('click', () => {
  detail.close();
  get('delete-detail').textContent = selected.title;
  get('delete-error').textContent = '';
  removal.showModal();
});
get('confirm-delete').addEventListener('click', event => {
  try {
    save(records.filter(record => record.id !== selected.id));
    get('status').textContent = 'Record deleted.';
    document.querySelector('main section:not([hidden]) h1').focus();
  } catch (error) {
    event.preventDefault();
    get('delete-error').textContent = error.message;
  }
});
form.addEventListener('submit', event => {
  event.preventDefault();
  const title = form.elements.title.value.trim();
  if (!title) {
    get('editor-error').textContent = 'Enter a title.';
    form.elements.title.focus();
    return;
  }
  const record = {
    id: editing?.id ?? crypto.randomUUID(),
    title, notes: form.elements.notes.value.trim(), done: form.elements.done.checked, updated: Date.now(),
  };
  try {
    save([...records.filter(item => item.id !== record.id), record]);
    editor.close();
    get('status').textContent = 'Record saved.';
    document.querySelector('main section:not([hidden]) h1').focus();
  } catch (error) {
    get('editor-error').textContent = error.message;
  }
});
get('search').addEventListener('input', render);
get('filter').addEventListener('change', render);
get('show-complete').checked = includeComplete;
get('show-complete').addEventListener('change', event => {
  if (settings.save({ showComplete: event.target.checked })) {
    includeComplete = event.target.checked;
    render();
  } else event.target.checked = includeComplete;
});
get('export').addEventListener('click', () => {
  download('records-backup.json', backupFor(records));
  get('backup-status').textContent = 'Backup download started.';
});
get('import').addEventListener('change', async event => {
  const input = event.target;
  try {
    imported = validateBackup(await readBackup(input.files[0]));
    get('restore-detail').textContent = 'Restore ' + imported.length + ' records from this backup.';
    restore.returnValue = 'cancel';
    restore.showModal();
  } catch (error) {
    get('backup-status').textContent = error.message;
  } finally {
    input.value = '';
  }
});
restore.addEventListener('close', () => {
  if (restore.returnValue !== 'restore') return;
  try {
    save(imported);
    get('backup-status').textContent = 'Records restored.';
  } catch (error) {
    get('backup-status').textContent = error.message;
  }
});
window.addEventListener('hashchange', () => showPage(true));
showPage();
render();
