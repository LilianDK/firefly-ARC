// Projekte aus hornet-ARC: suchen, mit dem Profil verknüpfen, Stand aktuell halten.
// Im Profil steht je Verknüpfung die hornet-ID mit einer Kopie der Angaben für den
// Lebenslauf (item.hornet, title, from, to, current) und die Eigenleistung (item.star).
import { el } from './dom.js';
import { t, getLang, MONTHS } from './i18n.js';
import { STAR_FIELDS } from './schema.js';

const TYPING_PAUSE = 300;

let api;
const live = new Map();       // hornet-ID -> letzter Stand aus hornet
const missing = new Set();    // in hornet nicht mehr vorhanden
// Suchfeld überlebt den Neuaufbau des Formulars
const search = { query: '', result: null, error: '', busy: false, open: false };
let timer;
let run = 0;
let draw = () => {};          // zeichnet die Trefferliste des aktuellen Formulars

export function initHornet(apiFn) {
  api = apiFn;
}

export const isLinked = (item) => !!item?.hornet?.id;
export const starDone = (item) => STAR_FIELDS.filter((f) => item.star?.[f.key]?.trim()).length;

function month(v) {
  const [y, m] = (v || '').split('-');
  return m ? `${MONTHS[getLang()][Number(m) - 1]} ${y}` : y;
}

function period(p) {
  return [month(p.from), p.current ? t('heute') : month(p.to)].filter(Boolean).join(' – ');
}

/** Angaben aus hornet in den Projekteintrag übernehmen. */
function fill(item, p) {
  item.title = p.title;
  item.from = p.from;
  item.to = p.to;
  item.current = p.current;
  item.hornet = {
    id: p.id,
    refnr: p.refnr,
    classification: p.classification,
    confidential: p.confidential,
    // Vertrauliches gar nicht erst ins Profil übernehmen, dann kann es nicht gedruckt werden
    customer: p.confidential ? '' : p.customer,
    summary: p.confidential ? '' : p.summary,
  };
  return item;
}

export function linkedItem(p) {
  return fill({ star: {} }, p);
}

/** Verknüpfte Projekte mit hornet abgleichen. Gibt zurück, ob sich etwas geändert hat. */
export async function refreshLinked(getProfiles) {
  const linked = () => getProfiles().flatMap((profile) => profile.projects.filter(isLinked));
  const ids = [...new Set(linked().map((it) => it.hornet.id))];
  if (!ids.length) return false;
  let res;
  try {
    res = await api('/hornet/projects/lookup', { method: 'POST', body: JSON.stringify({ ids }) });
  } catch {
    return false;   // hornet nicht erreichbar: gespeicherter Stand bleibt
  }
  res.projects.forEach((p) => { live.set(p.id, p); missing.delete(p.id); });
  res.missing.forEach((id) => missing.add(id));
  for (const item of linked()) {
    const p = live.get(item.hornet.id);
    if (p) fill(item, p);
  }
  return true;
}

// ---------- Suche ----------
async function runSearch() {
  const current = ++run;
  search.busy = true;
  search.error = '';
  draw();
  try {
    const result = await api(`/hornet/projects?q=${encodeURIComponent(search.query.trim())}`);
    if (current !== run) return;
    result.projects.forEach((p) => live.set(p.id, p));
    search.result = result;
  } catch (err) {
    if (current !== run) return;
    search.result = null;
    search.error = err.message;
  }
  search.busy = false;
  draw();
}

/**
 * Suchfeld mit Trefferliste.
 * @param {object[]} items  Projekte der aktuellen Sprachfassung
 * @param {(p: object) => void} onLink  wird beim Verknüpfen aufgerufen
 */
export function renderHornetSearch(items, onLink) {
  const input = el('input', {
    id: 'hornet-q', type: 'search', placeholder: t('Titel, Auftraggeber, Thema oder ID'), autocomplete: 'off',
    onfocus: () => { if (!search.open) { search.open = true; runSearch(); } },
    oninput: () => {
      search.query = input.value;
      search.open = true;
      clearTimeout(timer);
      timer = setTimeout(runSearch, TYPING_PAUSE);
    },
    onkeydown: (e) => {
      if (e.key === 'Enter') { e.preventDefault(); clearTimeout(timer); search.open = true; runSearch(); }
      if (e.key === 'Escape') { clearTimeout(timer); run++; search.open = false; search.busy = false; draw(); }
    },
  });
  input.value = search.query;
  const status = el('p', { class: 'hornet-status', 'aria-live': 'polite' });
  const list = el('ul', { class: 'hornet-results' });

  draw = () => {
    status.hidden = list.hidden = !search.open;
    if (!search.open) return;
    const { result, error, busy } = search;
    status.classList.toggle('error', !!error);
    if (error) status.textContent = t(error);
    else if (busy && !result) status.textContent = t('Suche …');
    else if (result && !result.projects.length) status.textContent = t('Kein Projekt gefunden. Du kannst es unten von Hand anlegen.');
    else if (result) {
      status.textContent = result.total > result.projects.length
        ? `${result.projects.length} ${t('von')} ${result.total} ${t('Treffern, Suche verfeinern')}`
        : `${result.total} ${t('Treffer')}`;
    }
    const used = new Set(items.filter(isLinked).map((it) => it.hornet.id));
    list.replaceChildren(...(result?.projects || []).map((p) => el('li', {},
      el('div', { class: 'hornet-hit' },
        el('strong', { text: p.title }),
        el('span', { class: 'hornet-meta', text: [p.customer, period(p), p.refnr].filter(Boolean).join(' · ') }),
      ),
      used.has(p.id)
        ? el('button', { type: 'button', disabled: true, text: t('Verknüpft ✓') })
        : el('button', {
          type: 'button', 'aria-label': `${t('Verknüpfen')}: ${p.title}`, text: t('Verknüpfen'),
          onclick: () => { search.open = false; search.query = ''; search.result = null; onLink(p); },
        }),
    )));
  };
  draw();
  return el('div', { class: 'hornet-search' }, el('label', { for: 'hornet-q', text: t('Projekt in hornet suchen') }), input, status, list);
}

// ---------- Angaben aus hornet im verknüpften Eintrag ----------
export function renderHornetInfo(item) {
  const h = item.hornet;
  const p = live.get(h.id);
  const context = p ? [
    ['Ausgangssituation', p.context.situation],
    ['Herausforderungen', p.context.challenges],
    ['Lösung', p.context.solution],
  ].filter(([, text]) => text) : [];
  const summary = p?.summary || h.summary;
  return el('div', { class: 'hornet-info' },
    el('p', { class: 'hornet-meta', text: [h.refnr, p?.customer || h.customer, period(item), h.classification].filter(Boolean).join(' · ') }),
    summary ? el('p', { text: summary }) : null,
    context.length ? el('details', {},
      el('summary', { text: t('Mehr zum Projekt aus hornet') }),
      context.map(([label, text]) => el('p', {}, el('b', { text: `${t(label)}: ` }), text)),
    ) : null,
    h.confidential ? el('p', { class: 'hornet-warn', text: t('In hornet als vertraulich eingestuft: Auftraggeber und Beschreibung erscheinen nicht im Lebenslauf. Bitte auch den Titel und deine eigenen Angaben darauf prüfen.') }) : null,
    missing.has(h.id) ? el('p', { class: 'hornet-warn', text: t('Dieses Projekt gibt es in hornet nicht mehr. Der letzte Stand bleibt im Profil.') }) : null,
  );
}
