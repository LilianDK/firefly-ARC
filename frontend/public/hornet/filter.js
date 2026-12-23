/* Suche, Filter und Sortierung der Referenzen. */
import { FILTERS, KLASSIFIZIERUNGEN, KRITIS, STORAGE, THEMEN } from "./config.js";
import { $ } from "./dom.js";
import { esc, fmtRange, yearSpan } from "./format.js";
import { store } from "./speicher.js";
import { klasseOf, kritisOf, state } from "./zustand.js";

const FILTER_IDS = ["q", ...Object.keys(FILTERS)];
export const filterActive = () => FILTER_IDS.some(id => $(id).value.trim());

// ---------- Sortierung (im Browser gespeichert) ----------
export const sort = { key: "von", dir: -1 };
{ const s = store.get(STORAGE.sort, null); if (s) { sort.key = s.k; sort.dir = s.d; } }

/** Erster Klick auf eine Spalte sortiert nach ihr, ein weiterer dreht die Richtung um. */
export function sortBy(key) {
  if (sort.key === key) sort.dir = -sort.dir;
  else { sort.key = key; sort.dir = (key === "von" || key === "vol") ? -1 : 1; }
  store.set(STORAGE.sort, { k: sort.key, d: sort.dir });
}

const CLS_ORDER = Object.fromEntries(KLASSIFIZIERUNGEN.map((k, i) => [k, i]));
const byText = k => (a, b) => (a[k] || "").localeCompare(b[k] || "", "de");
const COMPARE = {
  refnr: byText("refnr"), name: byText("name"), kunde: byText("kunde"),
  kritis: (a, b) => kritisOf(a).localeCompare(kritisOf(b), "de"),
  von: (a, b) => (a.von || "").localeCompare(b.von || ""),
  // nach Euro-Wert; Referenzen nur mit PT kommen danach, sortiert nach PT
  vol: (a, b) => (a.volumenEUR != null) !== (b.volumenEUR != null) ? (a.volumenEUR != null ? 1 : -1)
    : a.volumenEUR != null ? a.volumenEUR - b.volumenEUR : (a.volumenPT || 0) - (b.volumenPT || 0),
  cls: (a, b) => (CLS_ORDER[klasseOf(a)] ?? 1) - (CLS_ORDER[klasseOf(b)] ?? 1),
};

// ---------- Suche und Filter ----------
/** Die passenden Referenzen in der gewählten Reihenfolge. */
export function filtered() {
  const q = $("q").value.trim().toLowerCase();
  const fk = $("fKritis").value, ft = $("fThema").value, fc = $("fKlass").value;
  const fv = Number($("fVon").value) || null, fb = Number($("fBis").value) || null;
  const arr = state.items.filter(r => {
    if (fk && kritisOf(r) !== fk) return false;
    if (ft && !(r.themen || []).includes(ft)) return false;
    if (fc && klasseOf(r) !== fc) return false;
    if (fv || fb) {
      const [a, b] = yearSpan(r);
      if (a == null || (fv && b < fv) || (fb && a > fb)) return false;
    }
    if (!q) return true;
    const hay = [r.refnr, r.name, r.kunde, r.beschreibung, r.situation, r.herausforderungen, r.loesung, r.sonstiges,
      r.abteilung, r.kritis, (r.themen || []).join(" "), fmtRange(r)].join(" ").toLowerCase();
    return q.split(/\s+/).every(t => hay.includes(t));
  });
  const cmp = COMPARE[sort.key] || COMPARE.name;
  return arr.sort((a, b) => sort.dir * cmp(a, b) || (a.refnr || "").localeCompare(b.refnr || ""));
}

// ---------- Auswahlfelder ----------
const filterOptions = values => values.map(v => `<option>${esc(v)}</option>`).join("");

/** Filter-Optionen zeigen „Sektor: Energie“ usw. (wird nach dem Befüllen gesetzt, der Wert bleibt „Energie“). */
function prefixFilterOptions() {
  Object.entries(FILTERS).forEach(([id, prefix]) => [...$(id).options].forEach(o => {
    if (o.value && !o.dataset.p) { o.value = o.value; o.textContent = prefix + o.value; o.dataset.p = 1; }
  }));
}

/** Jahresauswahl der Zeitraum-Filter aus den vorhandenen Referenzen. */
export function fillYears() {
  const years = new Set(), now = new Date().getFullYear();
  state.items.forEach(r => { const [a, b] = yearSpan(r); if (a) for (let y = a; y <= Math.min(b || a, now + 5); y++) years.add(y); });
  const list = [...years].sort((x, y) => y - x);
  ["fVon", "fBis"].forEach(id => {
    const el = $(id), cur = el.value;
    el.innerHTML = el.options[0].outerHTML + filterOptions(list);
    if (cur && list.includes(Number(cur))) el.value = cur;
  });
  prefixFilterOptions();
}

export function initFilter(onChange) {
  $("fKritis").insertAdjacentHTML("beforeend", filterOptions(KRITIS));
  $("fThema").insertAdjacentHTML("beforeend", filterOptions(THEMEN));
  $("fKlass").insertAdjacentHTML("beforeend", filterOptions(KLASSIFIZIERUNGEN));
  FILTER_IDS.forEach(id => $(id).addEventListener("input", onChange));
  $("btnReset").addEventListener("click", () => { FILTER_IDS.forEach(id => $(id).value = ""); onChange(); });
}
