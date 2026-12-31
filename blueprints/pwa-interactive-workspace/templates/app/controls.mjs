/** Wire native controls, a keyboard-operable tablist and a dialog preview. */
export function setupControls() {
  const form = document.querySelector('#controls-form');
  const tabs = [...document.querySelectorAll('[role="tab"]')];
  const preview = document.querySelector('#control-preview');
  const priority = form.elements.priority;
  const readout = document.querySelector('#priority-value');
  const refresh = () => { readout.value = priority.value; };
  priority.addEventListener('input', refresh);
  form.addEventListener('reset', () => setTimeout(refresh, 0));

  function selectTab(current, moveFocus) {
    for (const tab of tabs) {
      const selected = tab === current;
      tab.tabIndex = selected ? 0 : -1;
      tab.setAttribute('aria-selected', selected);
      document.getElementById(tab.getAttribute('aria-controls')).hidden = !selected;
    }
    if (moveFocus) current.focus();
  }

  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => selectTab(tab, false));
    tab.addEventListener('keydown', event => {
      const target = {
        Home: 0,
        End: tabs.length - 1,
        ArrowRight: (index + 1) % tabs.length,
        ArrowLeft: (index + tabs.length - 1) % tabs.length,
      }[event.key];
      if (typeof target !== 'number') return;
      event.preventDefault();
      selectTab(tabs[target], true);
    });
  });

  function showValues() {
    if (!form.checkValidity()) {
      selectTab(tabs[0], false);
      form.reportValidity();
      return;
    }
    const data = new FormData(form);
    const values = {
      Title: data.get('title'),
      Notes: data.get('notes') || 'No notes',
      Category: data.get('category'),
      Presentation: data.get('presentation'),
      Pinned: data.has('pinned') ? 'Yes' : 'No',
      Priority: data.get('priority'),
    };
    preview.querySelector('dl').replaceChildren(...Object.entries(values).flatMap(([label, value]) => {
      const term = document.createElement('dt');
      const detail = document.createElement('dd');
      term.textContent = label;
      detail.textContent = value;
      return [term, detail];
    }));
    preview.showModal();
  }

  form.addEventListener('submit', event => {
    event.preventDefault();
    showValues();
  });
  document.querySelector('#show-preview').addEventListener('click', showValues);
}
