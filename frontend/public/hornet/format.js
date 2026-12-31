// Reine Hilfsfunktionen: Zahlen, Datumsangaben und Kennzeichen als Text.
import { esc } from '../html.js';
import { NEW_BADGE_MONTHS } from './config.js';

const number = (n) => n.toLocaleString(Lang.locale, { maximumFractionDigits: 2 });
const euro = (n) => n.toLocaleString(Lang.locale, { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 });

export const plural = (n, one, many) => (n === 1 ? one : many);

const given = (value) => value != null && value !== '';

/** „420 PT · 95.000 €“ oder nur der angegebene Teil. */
export function fmtVol(r) {
  const parts = [];
  if (given(r.volumenPT)) parts.push(`${number(r.volumenPT)} PT`);
  if (given(r.volumenEUR)) parts.push(euro(r.volumenEUR));
  return parts.join(' · ') || '–';
}

// ---------- Zeitraum: Angaben sind „JJJJ-MM“ oder nur „JJJJ“ ----------
export const DATE_RE = /^\d{4}(-(0[1-9]|1[0-2]))?$/;
const isYear = (date) => date.length === 4;
export const startOf = (date) => (isYear(date) ? `${date}-01` : date);
export const endOf = (date) => (isYear(date) ? `${date}-12` : date);

function fmtMonth(date) {
  if (!date) return '';
  const [year, month] = date.split('-');
  return month ? `${month}/${year}` : year;
}

export const fmtRange = (r) => `${fmtMonth(r.von)} – ${r.laufend ? 'heute' : fmtMonth(r.bis)}`;

const yearOf = (date) => (date ? Number(String(date).slice(0, 4)) : null);

/** Erstes und letztes Jahr einer Referenz (laufend = bis heute). */
export function yearSpan(r) {
  const first = yearOf(r.von);
  return [first, r.laufend ? new Date().getFullYear() : (yearOf(r.bis) || first)];
}

/** Laufzeit in Monaten, oder null. */
function months(r) {
  const end = r.laufend ? new Date().toISOString().slice(0, 7) : r.bis;
  if (!r.von || !end) return null;
  const [y1, m1 = 1] = r.von.split('-').map(Number);
  const [y2, m2 = 12] = end.split('-').map(Number);
  const n = (y2 - y1) * 12 + (m2 - m1) + 1;
  return n > 0 ? n : null;
}

/** „5 Monate“, mit „ca.“, wenn Start oder Ende nur als Jahr angegeben ist. */
export function fmtDuration(r) {
  const n = months(r);
  if (!n) return '–';
  const approx = isYear(r.von) || (!r.laufend && isYear(r.bis));
  return `${approx ? 'ca. ' : ''}${n} ${plural(n, 'Monat', 'Monate')}`;
}

// ---------- „Neu“-Kennzeichen ----------
/** In den ersten Monaten nach dem Anlegen (createdAt, nicht die letzte Änderung). */
function isNew(r) {
  const until = new Date(r.createdAt || NaN);
  until.setMonth(until.getMonth() + NEW_BADGE_MONTHS);
  return new Date() < until;   // ohne lesbares Datum: false
}

export const newBadge = (r) => (isNew(r)
  ? `<span class="neu" title="Angelegt am ${esc(new Date(r.createdAt).toLocaleDateString(Lang.locale))}">Neu</span>` : '');
