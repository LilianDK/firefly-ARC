/* Kleine Helfer für den Zugriff auf die Seite. */

export const $ = (id) => document.getElementById(id);
export const $$ = (sel) => [...document.querySelectorAll(sel)];

/** Bietet eine Datei zum Speichern an. */
export function saveBlob(blob, filename) {
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
