// Prüfung der Formularwerte vor dem Speichern (der Dienst prüft in app/hornet/models.py noch einmal).
import { DATE_RE, endOf, startOf } from './format.js';

function periodError({ von, bis, laufend }) {
  if (!von) return 'Bitte den Start angeben (JJJJ-MM oder JJJJ).';
  if (!DATE_RE.test(von)) return 'Start bitte als JJJJ-MM oder JJJJ angeben, z. B. 2024-03 oder 2024.';
  if (laufend) return '';
  if (!bis) return 'Bitte das Ende angeben oder „Projekt läuft noch“ wählen.';
  if (!DATE_RE.test(bis)) return 'Ende bitte als JJJJ-MM oder JJJJ angeben, z. B. 2025-06 oder 2025.';
  return endOf(bis) < startOf(von) ? 'Das Ende liegt vor dem Start.' : '';
}

function volumeError({ volumenPT, volumenEUR }) {
  const amounts = [volumenPT, volumenEUR].filter((x) => x != null);
  if (!amounts.length) return 'Bitte ein Volumen in PT oder EUR angeben (oder beides).';
  return amounts.some((x) => Number.isNaN(x) || x < 0) ? 'Bitte das Volumen als positive Zahl angeben.' : '';
}

function linkError(url) {
  if (!url) return 'Bitte den Link zum SharePoint angeben.';
  return /^https?:\/\/\S+$/i.test(url) ? '' : 'Bitte einen vollständigen Link angeben, der mit https:// beginnt.';
}

/** Liste der Fehler als [Feld (data-f in index.html), Meldung]. Leer, wenn alles stimmt. */
export function findErrors(values) {
  return [
    ['name', !values.name && 'Bitte einen Projektnamen angeben.'],
    ['kunde', !values.kunde && 'Bitte den Auftraggeber angeben.'],
    ['abteilung', !values.abteilung && 'Bitte die Informationsquelle angeben (Abteilungskürzel).'],
    ['zeitraum', periodError(values)],
    ['volumen', volumeError(values)],
    ['beschreibung', !values.beschreibung && 'Bitte eine kurze Projektbeschreibung angeben.'],
    ['sharepoint', linkError(values.sharepoint)],
  ].filter(([, message]) => message);
}
