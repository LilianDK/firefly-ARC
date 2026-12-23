/* Meldungen: kurze Einblendung unten (toast) und Hinweisleiste oben (notice). */
import { $ } from "./dom.js";

export function toast(msg) {
  const t = $("toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(toast.timer); toast.timer = setTimeout(() => t.hidden = true, 2600);
}

export function notice(msg, isError) {
  const n = $("notice");
  if (!msg) { n.hidden = true; return; }
  n.className = "notice" + (isError ? " err" : ""); n.textContent = msg; n.hidden = false;
}

export const SAVE_FAILED = "Speichern fehlgeschlagen. Bitte noch einmal versuchen.";
