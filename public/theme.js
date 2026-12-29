// Loaded in <head>, so a saved theme is applied before the page is drawn.
const root = document.documentElement;
const systemDark = matchMedia("(prefers-color-scheme: dark)");

function readTheme() {
  try { return localStorage.getItem("theme"); } catch { return null; }  // storage may be blocked
}

const saved = readTheme();
if (saved === "light" || saved === "dark") root.dataset.theme = saved;

document.addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("theme-button");
  const isDark = () => (root.dataset.theme || (systemDark.matches ? "dark" : "light")) === "dark";
  const setLabel = () => { button.textContent = isDark() ? "Light theme" : "Dark theme"; };

  button.addEventListener("click", () => {
    root.dataset.theme = isDark() ? "light" : "dark";
    try { localStorage.setItem("theme", root.dataset.theme); } catch { /* works until reload */ }
    setLabel();
  });
  systemDark.addEventListener("change", setLabel);
  setLabel();
  button.hidden = false;  // the button is useless without JavaScript, so it starts hidden
});
