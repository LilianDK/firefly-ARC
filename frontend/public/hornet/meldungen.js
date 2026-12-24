// Meldungen: kurze Einblendung unten (toast) und Hinweisleiste oben (notice).
import { $ } from '../dom.js';

export const SAVE_FAILED = 'Speichern fehlgeschlagen. Bitte noch einmal versuchen.';

const TOAST_MS = 2600;
let toastTimer;

export function toast(message) {
  const node = $('#toast');
  node.textContent = message;
  node.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { node.hidden = true; }, TOAST_MS);
}

/** Ohne Text verschwindet die Leiste. */
export function notice(message, isError) {
  const node = $('#notice');
  node.hidden = !message;
  if (!message) return;
  node.className = isError ? 'notice err' : 'notice';
  node.textContent = message;
}
