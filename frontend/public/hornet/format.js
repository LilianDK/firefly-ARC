/* Reine Hilfsfunktionen: Formatierung von Zahlen, Daten und HTML. */
import { NEW_BADGE_MONTHS } from "./config.js";

const nf = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 2 });
const eur = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });

/** HTML-sicherer Text. */
export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

/** "420 PT · 95.000 €" oder nur der angegebene Teil. */
export function fmtVol(r) {
  const t = [];
  if (r.volumenPT != null && r.volumenPT !== "") t.push(nf.format(r.volumenPT) + " PT");
  if (r.volumenEUR != null && r.volumenEUR !== "") t.push(eur.format(r.volumenEUR));
  return t.join(" · ") || "–";
}

// Datumsangaben sind "JJJJ-MM" oder nur "JJJJ"
export const DATE_RE = /^\d{4}(-(0[1-9]|1[0-2]))?$/;
export const startOf = d => d.length === 4 ? d + "-01" : d;
export const endOf = d => d.length === 4 ? d + "-12" : d;
export function fmtMonth(m) { if (!m) return ""; const [y, mo] = m.split("-"); return mo ? mo + "/" + y : y; }
export function fmtRange(r) { return fmtMonth(r.von) + " – " + (r.laufend ? "heute" : fmtMonth(r.bis)); }
export const yearOf = m => m ? Number(String(m).slice(0, 4)) : null;

/** Erstes und letztes Jahr einer Referenz (laufend = bis heute). */
export function yearSpan(r) {
  const a = yearOf(r.von), b = r.laufend ? new Date().getFullYear() : (yearOf(r.bis) || a);
  return [a, b];
}

/** Laufzeit in Monaten, oder null. */
export function months(r) {
  if (!r.von) return null;
  const end = r.laufend ? new Date().toISOString().slice(0, 7) : r.bis;
  if (!end) return null;
  const [y1, m1 = 1] = r.von.split("-").map(Number), [y2, m2 = 12] = end.split("-").map(Number);
  const n = (y2 - y1) * 12 + (m2 - m1) + 1;
  return n > 0 ? n : null;
}
/** Nur ungefähr, wenn Start oder Ende nur als Jahr angegeben ist. */
export function isApprox(r) { return r.von.length === 4 || (!r.laufend && (r.bis || "").length === 4); }
export function fmtDuration(n, ca) { if (!n) return ""; return (ca ? "ca. " : "") + (n === 1 ? "1 Monat" : n + " Monate"); }

/** „Neu“: in den ersten Monaten nach dem Anlegen (createdAt, nicht die letzte Änderung). */
export function isNew(r) {
  if (!r.createdAt) return false;
  const c = new Date(r.createdAt); if (isNaN(c)) return false;
  const until = new Date(c); until.setMonth(until.getMonth() + NEW_BADGE_MONTHS);
  return new Date() < until;
}
export const newBadge = r => isNew(r)
  ? `<span class="neu" title="Angelegt am ${esc(new Date(r.createdAt).toLocaleDateString("de-DE"))}">Neu</span>` : "";

export const plural = (n, one, many) => n === 1 ? one : many;
