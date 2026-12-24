// Lokale Ablage im Browser: mit Wert schreiben, ohne Wert lesen. Darf fehlschlagen.
export function store(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(key);
    localStorage.setItem(key, value);
  } catch { /* privates Fenster o. Ä. */ }
  return null;
}

/** Dasselbe für Listen und Objekte. Fehlt der Wert oder ist er unlesbar, kommt `null` zurück. */
export function storeJson(key, value) {
  if (value !== undefined) return store(key, JSON.stringify(value));
  try {
    return JSON.parse(store(key));
  } catch {
    return null;
  }
}
