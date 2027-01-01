// Schalter „Admin-Modus“ in der Kopfzeile, gemerkt im Browser. Er blendet die Funktionen für Admins nur ein und aus.
// Was jemand darf, entscheidet allein der Profil-Service.
import { $ } from './dom.js';
import { store } from './storage.js';

const KEY = 'firefly.adminModus';

export const adminMode = () => store(KEY) === 'an';

/** `allowed`: Hat die Person die Rolle admin? Nur dann gibt es den Schalter. */
export function drawAdminMode(allowed) {
  $('#admin-mode').hidden = !allowed;
  $('#admin-mode input').checked = adminMode();
  $('#admin-menu').hidden = !(allowed && adminMode());
}

export function initAdminMode() {
  $('#admin-mode input').addEventListener('change', (e) => {
    store(KEY, e.target.checked ? 'an' : 'aus');
    $('#admin-menu').hidden = !e.target.checked;
  });
}
