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
  window.dispatchEvent(new Event("studio-appearance"));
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

const scalePicker = document.querySelector("[data-scale-picker]");
const scaleKey = key + ":scale";
const scales = new Set(["100", "115", "125"]);
let scale = "100";
try {
  const saved = localStorage.getItem(scaleKey);
  if (scales.has(saved)) scale = saved;
} catch {
  // Default display scale remains available.
}
root.dataset.scale = scale;
if (scalePicker) scalePicker.value = scale;
scalePicker?.addEventListener("change", () => {
  root.dataset.scale = scalePicker.value;
  window.dispatchEvent(new Event("studio-appearance"));
  try {
    localStorage.setItem(scaleKey, scalePicker.value);
  } catch {
    // The current page can still apply the change.
  }
});
