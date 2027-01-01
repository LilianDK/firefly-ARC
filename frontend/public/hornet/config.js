// Feste Werte der Oberfläche. Bezeichnungen und Auswahllisten kommen vom Dienst, siehe begriffe.js.

export const PAGE_SIZE = 50;              // Referenzen je Tabellenseite
export const NEW_BADGE_MONTHS = 3;        // „Neu“-Kennzeichen so viele Monate nach dem Anlegen
export const REFRESH_MS = 30000;          // Liste alle 30 s neu laden
export const MOBILE_QUERY = '(max-width: 820px)';  // wie der Umbruchpunkt in hornet.css

// Schlüssel im Browser-Speicher (localStorage)
export const STORAGE = {
  marks: 'hornetArc.merkliste',           // Merkliste
  quelle: 'hornetArc.informationsquelle', // zuletzt verwendete Informationsquelle
  sort: 'ref-sort2',                      // Sortierung der Tabelle
};
