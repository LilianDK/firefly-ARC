/* Prüfung der Formularwerte vor dem Speichern (der Dienst prüft in app/hornet/models.py noch einmal). */
import { DATE_RE, endOf, startOf } from "./format.js";

/** Liste der Fehler als [Feld (data-f in index.html), Meldung]. Leer, wenn alles stimmt. */
export function findErrors(v) {
  const errors = [];
  const err = (key, msg) => errors.push([key, msg]);
  if (!v.name) err("name", "Bitte einen Projektnamen angeben.");
  if (!v.kunde) err("kunde", "Bitte den Auftraggeber angeben.");
  if (!v.abteilung) err("abteilung", "Bitte die Informationsquelle angeben (Abteilungskürzel).");
  if (!v.von) err("zeitraum", "Bitte den Start angeben (JJJJ-MM oder JJJJ).");
  else if (!DATE_RE.test(v.von)) err("zeitraum", "Start bitte als JJJJ-MM oder JJJJ angeben, z. B. 2024-03 oder 2024.");
  else if (!v.laufend && !v.bis) err("zeitraum", "Bitte das Ende angeben oder „Projekt läuft noch“ wählen.");
  else if (!v.laufend && !DATE_RE.test(v.bis)) err("zeitraum", "Ende bitte als JJJJ-MM oder JJJJ angeben, z. B. 2025-06 oder 2025.");
  else if (!v.laufend && endOf(v.bis) < startOf(v.von)) err("zeitraum", "Das Ende liegt vor dem Start.");
  if (v.volumenPT == null && v.volumenEUR == null) err("volumen", "Bitte ein Volumen in PT oder EUR angeben (oder beides).");
  else if ([v.volumenPT, v.volumenEUR].some(x => x != null && (isNaN(x) || x < 0))) err("volumen", "Bitte das Volumen als positive Zahl angeben.");
  if (!v.beschreibung) err("beschreibung", "Bitte eine kurze Projektbeschreibung angeben.");
  if (!v.sharepoint) err("sharepoint", "Bitte den Link zum SharePoint angeben.");
  else if (!/^https?:\/\/\S+$/i.test(v.sharepoint)) err("sharepoint", "Bitte einen vollständigen Link angeben, der mit https:// beginnt.");
  return errors;
}
