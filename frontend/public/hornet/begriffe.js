// Bezeichnungen und Auswahllisten, wie Admins sie pflegen (app/hornet/begriffe.py), in der Sprache der Oberfläche.
// Referenzen speichern den deutschen Namen eines Listeneintrags. Die Namen sind schon übersetzt: Elemente damit brauchen translate="no".
import { $$ } from '../dom.js';

let data = { bezeichnungen: {}, listen: { klassifizierung: [], themen: [], kritis: [] }, standard: {} };

/** Neuen Stand übernehmen. Gibt zurück, ob sich etwas geändert hat. */
export function setBegriffe(next) {
  const changed = JSON.stringify(next) !== JSON.stringify(data);
  data = next;
  return changed;
}

/** Bezeichnung eines Feldes, z. B. name('abteilung'). */
export const name = (key) => data.bezeichnungen[key]?.[Lang.current] ?? key;

export const eintraege = (liste) => data.listen[liste];

// Ältere Referenzen ohne Angabe zählen als Standardwert. Findet auch einen früheren Namen, etwa in einem offenen Formular
const find = (liste, wert) => (wert
  ? data.listen[liste].find((e) => e.de === wert) ?? data.listen[liste].find((e) => e.frueher.includes(wert))
  : data.listen[liste].find((e) => e.id === data.standard[liste]));

/** Heutiger deutscher Name, so steht er in der Referenz. */
export const wertOf = (liste, wert) => find(liste, wert)?.de ?? wert ?? '';
/** Feste Kennung des Eintrags; was nicht in der Liste steht, ist seine eigene Kennung. */
export const idOf = (liste, wert) => find(liste, wert)?.id ?? wert ?? '';
/** Name zum Anzeigen. */
export const textOf = (liste, wert) => find(liste, wert)?.[Lang.current] ?? wert ?? '';

/** Zur Wahl stehende Werte als [deutscher Name, Anzeige]; `gesetzt` bleibt dabei, auch wenn es ausgeblendet ist. */
export function auswahl(liste, gesetzt = []) {
  const werte = data.listen[liste].filter((e) => e.aktiv || gesetzt.includes(e.de)).map((e) => e.de);
  return [...new Set([...werte, ...gesetzt])].map((wert) => [wert, textOf(liste, wert)]);
}

/** Beschriftungen in index.html: <span data-b="Schlüssel" translate="no">. */
export function drawNamen() {
  $$('#hornet [data-b]').forEach((node) => { node.textContent = name(node.dataset.b); });
}
