(() => {
  const key = "playkit.theme";
  const root = document.documentElement;
  const chromeColor = document.querySelector('meta[name="theme-color"]');

  function apply(theme) {
    root.dataset.theme = theme === "light" ? "light" : "dark";
    chromeColor.content = root.dataset.theme === "light" ? "#f5f6f1" : "#131515";
  }

  // Restore before styles paint. Embedded players can have storage disabled.
  function restore() {
    try { apply(localStorage.getItem(key)); }
    catch { if (!root.dataset.theme) apply("dark"); }
  }
  restore();
  document.addEventListener("click", event => {
    if (!event.target.closest("[data-theme-toggle]")) return;
    apply(root.dataset.theme === "dark" ? "light" : "dark");
    try { localStorage.setItem(key, root.dataset.theme); } catch { /* Use the choice for this page. */ }
  });
  window.addEventListener("storage", event => {
    if (event.key === key || event.key === null) restore();
  });
  window.addEventListener("pageshow", event => { if (event.persisted) restore(); });
})();
