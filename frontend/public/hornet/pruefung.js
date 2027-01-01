// Prüfung der Formularwerte vor dem Speichern (der Dienst prüft in app/hornet/models.py noch einmal).
import { name } from './begriffe.js';
import { DATE_RE, endOf, startOf } from './format.js';

const missing = (key) => `Bitte „${name(key)}“ ausfüllen.`;

function periodError({ von, bis, laufend }) {
  if (!von) return missing('von');
  if (!DATE_RE.test(von)) return 'Start bitte als JJJJ-MM oder JJJJ angeben, z. B. 2024-03 oder 2024.';
  if (laufend) return '';
  if (!bis) return `Bitte „${name('bis')}“ ausfüllen oder „${name('laufend')}“ wählen.`;
  if (!DATE_RE.test(bis)) return 'Ende bitte als JJJJ-MM oder JJJJ angeben, z. B. 2025-06 oder 2025.';
  return endOf(bis) < startOf(von) ? 'Das Ende liegt vor dem Start.' : '';
}

function volumeError({ volumenPT, volumenEUR }) {
  const amounts = [volumenPT, volumenEUR].filter((x) => x != null);
  if (!amounts.length) return `Bitte „${name('volumen')}“ in PT oder EUR angeben (oder beides).`;
  return amounts.some((x) => Number.isNaN(x) || x < 0) ? 'Bitte das Volumen als positive Zahl angeben.' : '';
}

/** Liste der Fehler als [Feld (data-f in index.html), Meldung]. Leer, wenn alles stimmt. */
export function findErrors(values) {
  return [
    ['name', !values.name && missing('name')],
    ['kunde', !values.kunde && missing('kunde')],
    ['abteilung', !values.abteilung && missing('abteilung')],
    ['zeitraum', periodError(values)],
    ['volumen', volumeError(values)],
    ['beschreibung', !values.beschreibung && missing('beschreibung')],
  ].filter(([, message]) => message);
}
