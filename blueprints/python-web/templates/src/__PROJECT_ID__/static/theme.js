const picker = document.querySelector("[data-palette-picker]");
const root = document.documentElement;
const mount = new URL("../", document.currentScript.src).pathname;
const key = "abs-web-palette:" + JSON.stringify([root.dataset.app, mount]);
const ids = new Set(root.dataset.palettes.split(" "));
let current = root.dataset.defaultPalette;
try {
  const saved = localStorage.getItem(key);
  if (ids.has(saved)) current = saved;
} catch {
  // The designated default is still available when local storage is disabled.
}

function apply(id) {
  root.dataset.palette = id;
  if (picker) picker.value = id;
}

apply(current);
picker?.addEventListener("change", () => {
  apply(picker.value);
  try {
    localStorage.setItem(key, picker.value);
  } catch {
    // The current page can still switch palettes when storage is unavailable.
  }
});
