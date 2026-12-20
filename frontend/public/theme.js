// Hell/Dunkel-Modus. Wird im <head> geladen, damit beim Start nichts aufblitzt.
// Ohne gespeicherte Wahl folgt die Seite der Systemeinstellung.
(function () {
  var KEY = 'firefly-theme';
  var root = document.documentElement;
  var media = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;

  function saved() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }
  function apply(theme) {
    root.dataset.theme = theme;
    var btn = document.getElementById('btn-theme');
    if (btn) btn.setAttribute('aria-pressed', String(theme === 'dark'));
  }
  function current() {
    return saved() || (media && media.matches ? 'dark' : 'light');
  }

  apply(current());
  if (media && media.addEventListener) {
    media.addEventListener('change', function () { if (!saved()) apply(current()); });
  }

  document.addEventListener('DOMContentLoaded', function () {
    var btn = document.getElementById('btn-theme');
    if (!btn) return;
    apply(current());
    btn.addEventListener('click', function () {
      var next = root.dataset.theme === 'dark' ? 'light' : 'dark';
      try { localStorage.setItem(KEY, next); } catch (e) {}
      apply(next);
    });
  });
})();
