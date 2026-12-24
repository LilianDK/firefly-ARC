// Feste Werte der Oberfläche. Die Auswahllisten müssen zu services/profile-service/app/hornet/labels.py passen
// (ein Test vergleicht sie, deshalb stehen sie als JSON da).

export const KRITIS = ["Energie", "Wasser", "Ernährung", "IT und TK", "Gesundheit", "Finanz- und Versicherungswesen",
  "Transport und Verkehr", "Staat und Verwaltung", "Medien und Kultur", "Siedlungsabfallentsorgung", "Kein KRITIS"];
export const THEMEN = ["Informationssicherheit", "Softwareentwicklung", "Trustworthy AI", "Souveräne Cloud"];
export const KLASSIFIZIERUNGEN = ["Öffentlich", "Intern", "Vertraulich", "Streng vertraulich"];
export const KEIN_KRITIS = 'Kein KRITIS';
export const STANDARD_KLASSIFIZIERUNG = 'Intern';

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
