// Suche, Filter und Sortierung der Referenzen.
import { $ } from '../dom.js';
import { esc } from '../html.js';
import { storeJson } from '../storage.js';
import { KLASSIFIZIERUNGEN, KRITIS, STORAGE, THEMEN } from './config.js';
import { fmtRange, yearSpan } from './format.js';
import { klasseOf, kritisOf, state } from './zustand.js';

// Auswahlfelder über der Tabelle -> Text vor dem gewählten Wert
const FILTERS = { fKritis: 'Sektor: ', fThema: 'Thema: ', fKlass: 'Klassifizierung: ', fVon: 'ab ', fBis: 'bis ' };
const YEAR_FILTERS = ['fVon', 'fBis'];

const field = (id) => $(`#${id}`);
const selects = Object.keys(FILTERS).map(field);
const inputs = [field('q'), ...selects];

export const filterActive = () => inputs.some((input) => input.value.trim());

// ---------- Sortierung (im Browser gespeichert) ----------
const remembered = storeJson(STORAGE.sort);
export const sort = { key: remembered?.k ?? 'von', dir: remembered?.d ?? -1 };

// Hier steht das Größte bzw. Neueste zuerst
const DESCENDING = ['von', 'vol'];

/** Erster Klick auf eine Spalte sortiert nach ihr, ein weiterer dreht die Richtung um. */
export function sortBy(key) {
  if (sort.key === key) sort.dir = -sort.dir;
  else Object.assign(sort, { key, dir: DESCENDING.includes(key) ? -1 : 1 });
  storeJson(STORAGE.sort, { k: sort.key, d: sort.dir });
}

const byText = (key) => (a, b) => (a[key] || '').localeCompare(b[key] || '', 'de');

/** Nach Euro-Wert; Referenzen nur mit PT kommen danach, sortiert nach PT. */
function byVolume(a, b) {
  const [hasA, hasB] = [a.volumenEUR != null, b.volumenEUR != null];
  if (hasA !== hasB) return hasA ? 1 : -1;
  return hasA ? a.volumenEUR - b.volumenEUR : (a.volumenPT || 0) - (b.volumenPT || 0);
}

/** Nach Schutzbedarf. Unbekannte Einstufungen zählen wie „Intern“. */
function classLevel(r) {
  const level = KLASSIFIZIERUNGEN.indexOf(klasseOf(r));
  return level < 0 ? 1 : level;
}

const COMPARE = {
  refnr: byText('refnr'),
  name: byText('name'),
  kunde: byText('kunde'),
  kritis: (a, b) => kritisOf(a).localeCompare(kritisOf(b), 'de'),
  von: (a, b) => (a.von || '').localeCompare(b.von || ''),
  vol: byVolume,
  cls: (a, b) => classLevel(a) - classLevel(b),
};

// ---------- Suche und Filter ----------
const searchText = (r) => [
  r.refnr, r.name, r.kunde, r.beschreibung, r.situation, r.herausforderungen, r.loesung, r.sonstiges,
  r.abteilung, r.kritis, (r.themen || []).join(' '), fmtRange(r),
].join(' ').toLowerCase();

/** Prüfung für die aktuellen Eingaben: (Referenz) => passt sie? */
function matcher() {
  const [kritis, thema, klasse, from, to] = selects.map((select) => select.value);
  const terms = inputs[0].value.trim().toLowerCase().split(/\s+/).filter(Boolean);

  function inYears(r) {
    if (!from && !to) return true;
    const [first, last] = yearSpan(r);
    return first != null && (!from || last >= Number(from)) && (!to || first <= Number(to));
  }

  return (r) => {
    if (kritis && kritisOf(r) !== kritis) return false;
    if (thema && !(r.themen || []).includes(thema)) return false;
    if (klasse && klasseOf(r) !== klasse) return false;
    if (!inYears(r)) return false;
    if (!terms.length) return true;
    const text = searchText(r);
    return terms.every((term) => text.includes(term));
  };
}

/** Die passenden Referenzen in der gewählten Reihenfolge. */
export function filtered() {
  const compare = COMPARE[sort.key] || COMPARE.name;
  return state.items.filter(matcher())
    .sort((a, b) => sort.dir * compare(a, b) || (a.refnr || '').localeCompare(b.refnr || ''));
}

// ---------- Anzeige ----------
/** Optionen zeigen „Sektor: Energie“ usw., der Wert bleibt „Energie“. */
const options = (id, values) => values
  .map((value) => `<option value="${esc(value)}">${esc(FILTERS[id] + value)}</option>`).join('');

/** Jahresauswahl der Zeitraum-Filter aus den vorhandenen Referenzen. */
export function fillYears() {
  const latest = new Date().getFullYear() + 5;
  const years = new Set();
  for (const [first, last] of state.items.map(yearSpan)) {
    for (let year = first; first && year <= Math.min(last, latest); year++) years.add(year);
  }
  const list = [...years].sort((a, b) => b - a);
  for (const id of YEAR_FILTERS) {
    const select = field(id);
    const current = select.value;
    select.replaceChildren(select.options[0]);   // „alle“ bleibt dasselbe Element, sonst ginge der deutsche Text verloren
    select.insertAdjacentHTML('beforeend', options(id, list));
    if (list.includes(Number(current))) select.value = current;
  }
}

/** Gesetzte Filter hervorheben. */
export function drawFilters() {
  selects.forEach((select) => select.classList.toggle('on', !!select.value));
  $('#btnReset').hidden = !filterActive();
}

export function initFilter(onChange) {
  for (const [id, values] of Object.entries({ fKritis: KRITIS, fThema: THEMEN, fKlass: KLASSIFIZIERUNGEN })) {
    field(id).insertAdjacentHTML('beforeend', options(id, values));
  }
  inputs.forEach((input) => input.addEventListener('input', onChange));
  $('#btnReset').addEventListener('click', () => {
    inputs.forEach((input) => { input.value = ''; });
    onChange();
  });
}
