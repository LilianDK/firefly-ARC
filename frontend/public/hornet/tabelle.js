// Referenztabelle mit Spaltenköpfen, Merk-Häkchen und Seitenwechsel.
import { $, $$ } from '../dom.js';
import { esc } from '../html.js';
import { idOf, name, textOf } from './begriffe.js';
import { PAGE_SIZE } from './config.js';
import { drawFilters, filterActive, filtered, initFilter, sort, sortBy } from './filter.js';
import { fmtRange, fmtVol, newBadge, plural } from './format.js';
import { isMarked, setMarks } from './merkliste.js';
import { hasItem, state } from './zustand.js';

// Spalten nach dem Merk-Häkchen: [CSS-Klasse, Schlüssel der Überschrift (begriffe.js), Sortierschlüssel]
const COLUMNS = [
  ['c-id', '', 'refnr'],
  ['c-name', 'name_kurz', 'name'],
  ['c-kunde', 'kunde', 'kunde'],
  ['c-sek', 'kritis_kurz', 'kritis'],
  ['c-zeit', 'zeitraum_kurz', 'von'],
  ['c-vol', 'volumen', 'vol'],
  ['c-cls', 'klassifizierung_kurz', 'cls'],
];

let page = 1;

// ---------- Tabelle ----------
function columnHead([cls, label, key]) {
  let [order, arrow] = ['none', ''];
  if (key === sort.key) [order, arrow] = sort.dir > 0 ? ['ascending', '▲'] : ['descending', '▼'];
  return `<th class="${cls}" data-sort="${key}" aria-sort="${order}" tabindex="0"><span translate="no">${label ? esc(name(label)) : 'ID'}</span><span class="ar">${arrow}</span></th>`;
}

const tableHead = (allMarked) => `<tr>
  <th class="c-mark"><input type="checkbox" data-markpage ${allMarked ? 'checked' : ''} aria-label="Alle Referenzen dieser Seite merken" title="Alle auf dieser Seite merken"></th>
  ${COLUMNS.map(columnHead).join('')}
</tr>`;

function tableRow(r) {
  const themen = (r.themen || []).map((x) => `<span translate="no">${esc(textOf('themen', x))}</span>`).join(' | ');
  return `<tr data-id="${esc(r.id)}" tabindex="0" aria-selected="${r.id === state.selectedId}">
    <td class="c-mark"><input type="checkbox" data-mark="${esc(r.id)}" ${isMarked(r.id) ? 'checked' : ''} aria-label="${esc(r.name)} merken" title="Merken"></td>
    <td class="c-id">${esc(r.refnr)}</td>
    <td class="c-name"><span class="t"><span translate="no">${esc(r.name)}</span>${newBadge(r)}</span>${themen && `<span class="th">${themen}</span>`}</td>
    <td class="c-kunde" translate="no">${esc(r.kunde)}</td>
    <td class="c-sek" translate="no">${esc(textOf('kritis', r.kritis))}</td>
    <td class="c-zeit">${esc(fmtRange(r))}</td>
    <td class="c-vol">${esc(fmtVol(r))}</td>
    <td class="c-cls"><span class="cls" data-cls="${esc(idOf('klassifizierung', r.klassifizierung))}" translate="no">${esc(textOf('klassifizierung', r.klassifizierung))}</span></td>
  </tr>`;
}

function tableHtml(found) {
  const empty = (text) => `<div class="empty-list">${text}</div>`;
  if (!state.items.length) return empty('Noch keine Referenzen. Mit „+ Neue Referenz“ legen Sie die erste an.');
  if (!found.length) return empty('Keine Referenz passt zu Suche und Filtern.');
  const rows = found.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  return `<table class="rt">
    <thead>${tableHead(rows.every((r) => isMarked(r.id)))}</thead>
    <tbody>${rows.map(tableRow).join('')}</tbody>
  </table>`;
}

function countHtml(found) {
  const total = state.items.length;
  if (!total) return '';
  return filterActive()
    ? `<b>${found}</b> von ${total} Referenzen`
    : `<b>${total}</b> ${plural(total, 'Referenz', 'Referenzen')}`;
}

export function renderList() {
  const found = filtered();
  const pages = Math.max(1, Math.ceil(found.length / PAGE_SIZE));
  page = Math.min(Math.max(1, page), pages);
  drawFilters();
  $('#main').classList.toggle('split', hasItem(state.selectedId));
  $('#count').innerHTML = countHtml(found.length);
  $('#pager').hidden = pages <= 1;
  $('#pager').innerHTML = pages > 1 ? pagerHtml(found.length, pages) : '';
  $('#list').innerHTML = tableHtml(found);
}

// ---------- Seitenwechsel ----------
/** Erste, letzte und die Seiten um die aktuelle herum; Lücken als „…“. */
function pageNumbers(pages) {
  const numbers = [];
  for (let i = 1; i <= pages; i++) {
    if (i === 1 || i === pages || Math.abs(i - page) <= 1) numbers.push(i);
    else if (numbers.at(-1) !== '…') numbers.push('…');
  }
  return numbers;
}

function pagerHtml(total, pages) {
  const button = (target, label, attrs) => `<button class="btn" type="button" data-page="${target}" ${attrs}>${label}</button>`;
  return `<span>${(page - 1) * PAGE_SIZE + 1}–${Math.min(page * PAGE_SIZE, total)} von ${total}</span>
    ${button(page - 1, '‹', `${page === 1 ? 'disabled' : ''} aria-label="Vorherige Seite"`)}
    ${pageNumbers(pages).map((n) => (n === '…'
      ? '<span class="gap">…</span>'
      : button(n, n, n === page ? 'aria-current="page"' : ''))).join('')}
    ${button(page + 1, '›', `${page === pages ? 'disabled' : ''} aria-label="Nächste Seite"`)}`;
}

// ---------- Bedienung ----------
/** `onOpen(id)` wird aufgerufen, wenn eine Zeile angeklickt oder mit Enter geöffnet wird. */
export function initTabelle({ onOpen }) {
  const list = $('#list');

  /** Klick oder Tastendruck auf einen Spaltenkopf (sortieren) oder eine Zeile (öffnen). */
  function activate(target) {
    const head = target.closest('th[data-sort]');
    const row = target.closest('tr[data-id]');
    if (head) {
      sortBy(head.dataset.sort);
      renderList();
    } else if (row) onOpen(row.dataset.id);
    return !!(head || row);
  }

  list.addEventListener('click', (e) => { if (!e.target.closest('input')) activate(e.target); });
  list.addEventListener('keydown', (e) => {
    if (!['Enter', ' '].includes(e.key) || e.target.matches('input')) return;
    if (activate(e.target)) e.preventDefault();
  });
  list.addEventListener('change', ({ target }) => {
    if (target.matches('[data-mark]')) setMarks([target.dataset.mark], target.checked);
    else if (target.matches('[data-markpage]')) setMarks($$('#list [data-mark]').map((box) => box.dataset.mark), target.checked);
  });
  $('#pager').addEventListener('click', (e) => {
    const button = e.target.closest('[data-page]');
    if (!button) return;
    page = Number(button.dataset.page);
    renderList();
    list.scrollIntoView({ block: 'nearest' });
  });
  initFilter(() => {
    page = 1;
    renderList();
  });
}
