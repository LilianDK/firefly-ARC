// Die beiden Fenster der Anwendung: „Mein Profil“ und „Projektreferenzen“ (hornet).
// Welches offen ist, steht in der Adresse (#referenzen), so funktionieren Lesezeichen und „Zurück“.
// Beide bleiben beim Wechsel erhalten, ungespeicherte Eingaben gehen nicht verloren.
import { $ } from './dom.js';
import { t } from './i18n.js';

const TITLES = { profil: 'Mein Profil', referenzen: 'Projektreferenzen' };

export const currentView = () => (location.hash === '#referenzen' ? 'referenzen' : 'profil');

/** Titel im Browser-Tab, auch nach einem Sprachwechsel. */
export function drawTitle() {
  document.title = `firefly-ARC · ${t(TITLES[currentView()])}`;
}

/** @param {{profil: () => void, referenzen: () => void}} onShow  wird beim Öffnen einer Ansicht aufgerufen */
export function initViews(onShow) {
  function show() {
    const view = currentView();
    document.body.dataset.view = view;
    $('.layout').hidden = view !== 'profil';
    $('#hornet').hidden = view !== 'referenzen';
    document.querySelectorAll('[data-only]').forEach((n) => { n.classList.toggle('other-view', n.dataset.only !== view); });
    document.querySelectorAll('.view-nav a').forEach((a) => {
      if (a.dataset.view === view) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    drawTitle();
    onShow[view]();
  }
  window.addEventListener('hashchange', show);
  show();
}
