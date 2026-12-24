// Projektsuche im Profil: Projektreferenzen (hornet) finden und verknüpfen.
import { api } from './api.js';
import { el } from './dom.js';
import { t } from './i18n.js';
import { period, remember } from './linked-projects.js';
import { isLinked } from './profile.js';

const TYPING_PAUSE = 300;     // ms ohne Eingabe, bevor gesucht wird

// Suchfeld überlebt den Neuaufbau des Formulars
const search = { query: '', result: null, error: '', busy: false, open: false };
let timer;
let run = 0;                  // nur die jüngste Suche darf das Ergebnis setzen
let draw = () => {};          // zeichnet die Trefferliste des aktuellen Formulars

/** Sofort suchen, auch wenn gerade noch getippt wurde. */
async function runSearch() {
  clearTimeout(timer);
  const current = ++run;
  Object.assign(search, { open: true, busy: true, error: '' });
  draw();
  try {
    const result = await api(`/hornet/projects?q=${encodeURIComponent(search.query.trim())}`);
    if (current !== run) return;
    remember(result.projects);
    search.result = result;
  } catch (err) {
    if (current !== run) return;
    search.result = null;
    search.error = err.message;
  }
  search.busy = false;
  draw();
}

function closeSearch() {
  clearTimeout(timer);
  run++;
  Object.assign(search, { open: false, busy: false });
  draw();
}

function statusText({ result, error, busy }) {
  if (error) return t(error);
  if (!result) return busy ? t('Suche …') : '';
  const found = result.projects.length;
  if (!found) return t('Kein Projekt gefunden. Du kannst es unten von Hand anlegen.');
  return result.total > found
    ? `${found} ${t('von')} ${result.total} ${t('Treffern, Suche verfeinern')}`
    : `${result.total} ${t('Treffer')}`;
}

function hit(p, used, onLink) {
  const link = () => {
    Object.assign(search, { open: false, query: '', result: null });
    onLink(p);
  };
  return el('li', {},
    el('div', { class: 'hornet-hit' },
      el('strong', { text: p.title }),
      el('span', { class: 'hornet-meta', text: [p.customer, period(p), p.refnr].filter(Boolean).join(' · ') })),
    used
      ? el('button', { type: 'button', disabled: true, text: t('Verknüpft ✓') })
      : el('button', { type: 'button', 'aria-label': `${t('Verknüpfen')}: ${p.title}`, text: t('Verknüpfen'), onclick: link }));
}

/**
 * Suchfeld mit Trefferliste.
 * @param {object[]} items  Projekte der aktuellen Sprachfassung
 * @param {(p: object) => void} onLink  wird beim Verknüpfen aufgerufen
 */
export function renderProjectSearch(items, onLink) {
  const input = el('input', {
    id: 'hornet-q', type: 'search', placeholder: t('Titel, Auftraggeber, Thema oder ID'), autocomplete: 'off',
    onfocus: () => { if (!search.open) runSearch(); },
    oninput: () => {
      search.query = input.value;
      search.open = true;
      clearTimeout(timer);
      timer = setTimeout(runSearch, TYPING_PAUSE);
    },
    onkeydown: (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        runSearch();
      }
      if (e.key === 'Escape') closeSearch();
    },
  });
  input.value = search.query;
  const status = el('p', { class: 'hornet-status', 'aria-live': 'polite' });
  const list = el('ul', { class: 'hornet-results' });

  draw = () => {
    status.hidden = list.hidden = !search.open;
    if (!search.open) return;
    status.classList.toggle('error', !!search.error);
    status.textContent = statusText(search);
    const used = new Set(items.filter(isLinked).map((it) => it.hornet.id));
    list.replaceChildren(...(search.result?.projects || []).map((p) => hit(p, used.has(p.id), onLink)));
  };
  draw();
  return el('div', { class: 'hornet-search' }, el('label', { for: 'hornet-q', text: t('Projekt in hornet suchen') }), input, status, list);
}
