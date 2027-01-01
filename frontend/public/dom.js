// Kleine Helfer rund um das DOM

export const $ = (selector) => document.querySelector(selector);
export const $$ = (selector) => [...document.querySelectorAll(selector)];

// Element bauen: Attribute, Text und Ereignisse (onclick usw.) in einem Aufruf
export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'text') node.textContent = v;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else if (v === true) node.setAttribute(k, '');
    else node.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

/** Fenster schließen: über den Knopf oder mit einem Klick daneben (der Inhalt füllt den Dialog ganz aus). */
export function closeable(dialog, button) {
  button.addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', (e) => { if (e.target === dialog) dialog.close(); });
}

/** Menü in der Kopfzeile (<details>) schließen: nach der Auswahl, mit einem Klick daneben und mit Esc. */
export function closeableMenu(menu) {
  const summary = menu.querySelector('summary');
  document.addEventListener('click', (e) => { if (!summary.contains(e.target)) menu.open = false; });
  menu.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    menu.open = false;
    summary.focus();
  });
}

/** Knopf neben einem Eingabefeld: Der Fokus bleibt im Feld, sonst springt auf dem Handy die Tastatur. */
export function fieldButton(cls, text, onclick, attrs = {}) {
  return el('button', { type: 'button', class: cls, onclick, onmousedown: (e) => e.preventDefault(), ...attrs }, text);
}

/** Datei zum Speichern anbieten. */
export function saveFile({ blob, filename }) {
  const link = el('a', { href: URL.createObjectURL(blob), download: filename });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
}
