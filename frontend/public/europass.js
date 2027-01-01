// Erklärung zu Europass: öffnet sich beim Klick auf den Begriff in der Einleitung von „Mein Profil“.
// Die Texte stehen in index.html, die englischen in en.js.
import { $, closeable } from './dom.js';

export function initEuropass() {
  const dialog = $('#europass');
  $('#btn-europass').addEventListener('click', () => dialog.showModal());
  closeable(dialog, $('#btn-europass-close'));
}
