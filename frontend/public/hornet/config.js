/* Feste Werte der Oberfläche. Die Auswahllisten müssen zu services/profile-service/app/hornet/labels.py passen. */

export const KRITIS = ["Energie", "Wasser", "Ernährung", "IT und TK", "Gesundheit", "Finanz- und Versicherungswesen",
  "Transport und Verkehr", "Staat und Verwaltung", "Medien und Kultur", "Siedlungsabfallentsorgung", "Kein KRITIS"];
export const KEIN_KRITIS = "Kein KRITIS";
export const THEMEN = ["Informationssicherheit", "Softwareentwicklung", "Trustworthy AI", "Souveräne Cloud"];
export const KLASSIFIZIERUNGEN = ["Öffentlich", "Intern", "Vertraulich", "Streng vertraulich"];
export const STANDARD_KLASSIFIZIERUNG = "Intern";

export const PAGE_SIZE = 50;              // Referenzen je Tabellenseite
export const NEW_BADGE_MONTHS = 3;        // „Neu“-Kennzeichen so viele Monate nach dem Anlegen
export const REFRESH_MS = 30000;          // Liste alle 30 s neu laden
export const MOBILE_QUERY = "(max-width: 820px)";  // wie der Umbruchpunkt in hornet.css

// Schlüssel im Browser-Speicher (localStorage)
export const STORAGE = {
  marks: "hornetArc.merkliste",           // Merkliste
  quelle: "hornetArc.informationsquelle", // zuletzt verwendete Informationsquelle
  sort: "ref-sort2",                      // Sortierung der Tabelle
};

// Tabellenspalten: [CSS-Klasse, Überschrift, Sortierschlüssel]
export const TABLE_COLUMNS = [["c-mark", ""], ["c-id", "ID", "refnr"], ["c-name", "Titel", "name"], ["c-kunde", "Auftraggeber", "kunde"],
  ["c-sek", "Sektor", "kritis"], ["c-zeit", "Laufzeit", "von"], ["c-vol", "Volumen", "vol"], ["c-cls", "Klassifizierung", "cls"]];

// Filter über der Tabelle: Element-ID -> Text vor dem gewählten Wert
export const FILTERS = { fKritis: "Sektor: ", fThema: "Thema: ", fKlass: "Klassifizierung: ", fVon: "ab ", fBis: "bis " };
