// Lokale Ablage im Browser: mit Wert schreiben, ohne Wert lesen. Darf fehlschlagen.
export function store(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(key);
    localStorage.setItem(key, value);
  } catch { /* privates Fenster o. Ä. */ }
  return null;
}
