const button = document.querySelector("[data-theme-toggle]");
const system = window.matchMedia("(prefers-color-scheme: dark)");
const key = "web-starter-theme";
let choice;
try {
  choice = localStorage.getItem(key);
} catch {
  choice = null;
}

function applyTheme() {
  const dark = choice === "dark" || (choice !== "light" && system.matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  button?.setAttribute("aria-pressed", String(dark));
}

applyTheme();
if (button) {
  button.hidden = false;
  button.addEventListener("click", () => {
    choice = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    try {
      localStorage.setItem(key, choice);
    } catch {
      // The current page can still switch themes when storage is unavailable.
    }
    applyTheme();
  });
}
system.addEventListener("change", applyTheme);
