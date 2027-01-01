// Suche, Filter und Sortierung der Referenzen.
import { $ } from '../dom.js';
import { esc } from '../html.js';
import { storeJson } from '../storage.js';
import { eintraege, idOf, name, textOf } from './begriffe.js';
import { STORAGE } from './config.js';
import { fmtRange, yearSpan } from './format.js';
import { state } from './zustand.js';

// Auswahlfelder über der Tabelle -> Auswahlliste bzw. Text vor dem Jahr
const LIST_FILTERS = { fKritis: 'kritis', fThema: 'themen', fKlass: 'klassifizierung' };
const YEAR_FILTERS = { fVon: 'ab', fBis: 'bis' };

const field = (id) => $(`#${id}`);
const selects = Object.keys({ ...LIST_FILTERS, ...YEAR_FILTERS }).map(field);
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

/** Nach Schutzbedarf, das ist die Reihenfolge der Liste. Unbekannte Einstufungen stehen wie die höchste. */
function classLevel(r) {
  const levels = eintraege('klassifizierung').map((e) => e.id);
  const level = levels.indexOf(idOf('klassifizierung', r.klassifizierung));
  return level < 0 ? levels.length : level;
}

const COMPARE = {
  refnr: byText('refnr'),
  name: byText('name'),
  kunde: byText('kunde'),
  kritis: (a, b) => textOf('kritis', a.kritis).localeCompare(textOf('kritis', b.kritis), 'de'),
  von: (a, b) => (a.von || '').localeCompare(b.von || ''),
  vol: byVolume,
  cls: (a, b) => classLevel(a) - classLevel(b),
};

// ---------- Suche und Filter ----------
const searchText = (r) => [
  r.refnr, r.name, r.kunde, r.beschreibung, r.situation, r.herausforderungen, r.loesung, r.sonstiges,
  r.abteilung, r.kritis, textOf('kritis', r.kritis), ...(r.themen || []).flatMap((thema) => [thema, textOf('themen', thema)]), fmtRange(r),
].join(' ').toLowerCase();

const themenIds = (r) => (r.themen || []).map((thema) => idOf('themen', thema));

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
    if (kritis && idOf('kritis', r.kritis) !== kritis) return false;
    if (thema && !themenIds(r).includes(thema)) return false;
    if (klasse && idOf('klassifizierung', r.klassifizierung) !== klasse) return false;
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
/** Optionen neu aufbauen: [Wert, Text], der erste steht für „alle“. Die Auswahl bleibt, wenn es den Wert noch gibt. */
function drawSelect(id, label, options) {
  const select = field(id);
  const current = select.value;
  select.setAttribute('aria-label', label);
  select.innerHTML = options.map(([value, text]) => `<option value="${esc(value)}">${esc(text)}</option>`).join('');
  select.value = options.some(([value]) => String(value) === current) ? current : '';
}

/** Listen zeigen „Sektor: Energie“ usw., der Wert ist die Kennung. Ausgeblendete Einträge nur, wenn sie noch vorkommen. */
function fillLists() {
  const used = {
    kritis: state.items.map((r) => idOf('kritis', r.kritis)),
    themen: state.items.flatMap(themenIds),
    klassifizierung: state.items.map((r) => idOf('klassifizierung', r.klassifizierung)),
  };
  for (const [id, liste] of Object.entries(LIST_FILTERS)) {
    const label = name(`${liste}_kurz`);
    const shown = eintraege(liste).filter((e) => e.aktiv || used[liste].includes(e.id));
    drawSelect(id, name(liste), [['', `${label}: ${Lang.t('alle')}`], ...shown.map((e) => [e.id, `${label}: ${e[Lang.current]}`])]);
  }
}

/** Jahresauswahl der Zeitraum-Filter aus den vorhandenen Referenzen. */
function fillYears() {
  const latest = new Date().getFullYear() + 5;
  const years = new Set();
  for (const [first, last] of state.items.map(yearSpan)) {
    for (let year = first; first && year <= Math.min(last, latest); year++) years.add(year);
  }
  const list = [...years].sort((a, b) => b - a);
  for (const [id, word] of Object.entries(YEAR_FILTERS)) {
    const label = `${name('zeitraum')} ${Lang.t(word)}`;
    drawSelect(id, label, [['', `${label}: ${Lang.t('alle')}`], ...list.map((year) => [year, `${Lang.t(word)} ${year}`])]);
  }
}

/** Auswahl der Filter neu aufbauen: nach dem Laden und nach einem Sprachwechsel. */
export function fillFilters() {
  fillLists();
  fillYears();
}

/** Gesetzte Filter hervorheben. */
export function drawFilters() {
  selects.forEach((select) => select.classList.toggle('on', !!select.value));
  $('#btnReset').hidden = !filterActive();
}

export function initFilter(onChange) {
  inputs.forEach((input) => input.addEventListener('input', onChange));
  $('#btnReset').addEventListener('click', () => {
    inputs.forEach((input) => { input.value = ''; });
    onChange();
  });
}
