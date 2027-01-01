export const recordStates = ['Planned', 'In progress', 'Complete'];
export const exampleRecords = [
  { id: 'sample-layout', name: 'Review workspace layout', state: 'In progress', notes: 'Try the navigation and inspector toggles on a narrow screen.' },
  { id: 'sample-colors', name: 'Review workspace appearance', state: 'Planned', notes: 'Open Settings to adjust the workspace display.' },
  { id: 'sample-records', name: 'Explore record actions', state: 'Complete', notes: 'Create or edit a record and reload to see it persist.' },
];

export function validRecords(value) {
  return Array.isArray(value) && value.every(record =>
    typeof record?.id === 'string' && record.id.length > 0 &&
    typeof record.name === 'string' && record.name.trim().length > 0 && record.name.length <= 80 &&
    recordStates.includes(record.state) && typeof record.notes === 'string' && record.notes.length <= 400
  ) && new Set(value.map(record => record.id)).size === value.length;
}

/** Bind record actions to one selection and redraw from the saved list after mutations. */
export function setupRecords(store, report, changed) {
  const list = document.querySelector('#records');
  const add = document.querySelector('#new-record');
  const view = document.querySelector('#view-record');
  const edit = document.querySelector('#edit-record');
  const remove = document.querySelector('#delete-record');
  const editor = document.querySelector('#record-form-dialog');
  const form = document.querySelector('#record-form');
  const readOnly = document.querySelector('#record-view');
  const confirm = document.querySelector('#record-confirm');
  const name = form.elements.namedItem('name');
  let selection;
  let editing;
  let deleting;
  const selected = () => store.read().find(record => record.id === selection);

  function syncSelection() {
    [view, edit, remove].forEach(button => { button.disabled = !selected(); });
    for (const button of list.querySelectorAll('button')) {
      button.setAttribute('aria-pressed', button.dataset.id === selection);
    }
    changed(store.read(), selected());
  }

  function render() {
    list.replaceChildren(...store.read().map(record => {
      const row = document.createElement('li');
      const button = document.createElement('button');
      const label = document.createElement('span');
      const state = document.createElement('span');
      button.type = 'button';
      button.dataset.id = record.id;
      label.textContent = record.name;
      state.className = 'record-state';
      state.textContent = record.state;
      button.append(label, state);
      button.addEventListener('click', () => {
        selection = selection === record.id ? undefined : record.id;
        syncSelection();
      });
      row.append(button);
      return row;
    }));
    document.querySelector('#no-records').hidden = list.children.length > 0;
    syncSelection();
  }

  function openEditor(record) {
    editing = record?.id;
    form.reset();
    name.setCustomValidity('');
    document.querySelector('#record-form-title').textContent = editing ? 'Edit record' : 'New record';
    if (record) {
      name.value = record.name;
      form.elements.state.value = record.state;
      form.elements.notes.value = record.notes;
    }
    editor.showModal();
  }

  add.addEventListener('click', () => openEditor());
  edit.addEventListener('click', () => openEditor(selected()));
  editor.querySelector('[data-close]').addEventListener('click', () => editor.close());
  name.addEventListener('input', () => name.setCustomValidity(''));
  form.addEventListener('submit', event => {
    event.preventDefault();
    const values = new FormData(form);
    const cleanName = values.get('name').trim();
    if (!cleanName) {
      name.setCustomValidity('Enter a name with at least one non-space character.');
      name.reportValidity();
      return;
    }
    const record = {
      id: editing ?? globalThis.crypto.randomUUID?.() ??
        Array.from(globalThis.crypto.getRandomValues(new Uint32Array(4)), n => n.toString(16).padStart(8, '0')).join(''),
      name: cleanName,
      state: values.get('state'),
      notes: values.get('notes').trim(),
    };
    const records = store.read();
    const next = editing ? records.map(item => item.id === editing ? record : item) : [record, ...records];
    const saved = store.write(next);
    selection = record.id;
    editor.close();
    render();
    if (saved) report(editing ? 'Record updated.' : 'Record created.');
  });

  view.addEventListener('click', () => {
    const record = selected();
    readOnly.querySelector('#record-view-title').textContent = record.name;
    readOnly.querySelector('#record-view-state').textContent = record.state;
    readOnly.querySelector('#record-view-notes').textContent = record.notes || 'No notes.';
    readOnly.showModal();
  });

  remove.addEventListener('click', () => {
    const record = selected();
    deleting = record.id;
    confirm.returnValue = 'cancel';
    confirm.querySelector('#record-confirm-text').textContent = `Delete “${record.name}” from this workspace?`;
    confirm.showModal();
  });
  confirm.addEventListener('close', () => {
    if (confirm.returnValue !== 'delete') return;
    const saved = store.write(store.read().filter(record => record.id !== deleting));
    selection = undefined;
    render();
    add.focus();
    if (saved) report('Record deleted.');
  });

  render();
}
