// Runs before first paint. Same rule as resolveTheme in src/utils/theme.js.
(function () {
  var stored = null;
  try {
    stored = localStorage.getItem("arranger-view.theme");
  } catch (e) {
    /* private mode */
  }
  var dark =
    stored === "dark" ||
    (stored !== "light" && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
  var root = document.documentElement;
  if (dark) root.classList.add("dark");
  root.style.colorScheme = dark ? "dark" : "light";
  var meta = document.querySelector('meta[name="theme-color"]');
  if (meta && dark) meta.setAttribute("content", "#0f172a");
})();
