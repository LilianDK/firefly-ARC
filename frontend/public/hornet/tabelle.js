/* Referenztabelle mit Spaltenköpfen, Merk-Häkchen und Seitenwechsel. */
import { FILTERS, PAGE_SIZE, TABLE_COLUMNS } from "./config.js";
import { $, $$ } from "./dom.js";
import { filterActive, filtered, initFilter, sort, sortBy } from "./filter.js";
import { esc, fmtRange, fmtVol, newBadge, plural } from "./format.js";
import { isMarked, setMarks } from "./merkliste.js";
import { hasItem, klasseOf, kritisOf, state } from "./zustand.js";

let page = 1;

function tableHead(allMarked) {
  return TABLE_COLUMNS.map(([c, title, k]) => {
    if (c === "c-mark") return `<th class="c-mark"><input type="checkbox" data-markpage ${allMarked ? "checked" : ""} aria-label="Alle Referenzen dieser Seite merken" title="Alle auf dieser Seite merken"></th>`;
    const on = k === sort.key;
    return `<th class="${c}" data-sort="${k}" aria-sort="${on ? (sort.dir > 0 ? "ascending" : "descending") : "none"}" tabindex="0">${title}<span class="ar">${on ? (sort.dir > 0 ? "▲" : "▼") : ""}</span></th>`;
  }).join("");
}

function tableRow(r) {
  const cls = klasseOf(r), themen = r.themen || [];
  return `<tr data-id="${esc(r.id)}" tabindex="0" aria-selected="${r.id === state.selectedId}">
    <td class="c-mark"><input type="checkbox" data-mark="${esc(r.id)}" ${isMarked(r.id) ? "checked" : ""} aria-label="${esc(r.name)} merken" title="Merken"></td>
    <td class="c-id">${esc(r.refnr || "")}</td>
    <td class="c-name"><span class="t">${esc(r.name)}${newBadge(r)}</span>${themen.length ? `<span class="th">${themen.map(esc).join(" | ")}</span>` : ""}</td>
    <td class="c-kunde">${esc(r.kunde)}</td>
    <td class="c-sek">${esc(kritisOf(r))}</td>
    <td class="c-zeit">${esc(fmtRange(r))}</td>
    <td class="c-vol">${esc(fmtVol(r))}</td>
    <td class="c-cls"><span class="cls" data-cls="${esc(cls)}">${esc(cls)}</span></td>
  </tr>`;
}

export function renderList() {
  const arr = filtered(), list = $("list");
  Object.keys(FILTERS).forEach(id => $(id).classList.toggle("on", !!$(id).value));
  $("btnReset").hidden = !filterActive();
  $("main").classList.toggle("split", hasItem(state.selectedId));
  $("count").innerHTML = !state.items.length ? "" : filterActive()
    ? `<b>${arr.length}</b> von ${state.items.length} Referenzen`
    : `<b>${state.items.length}</b> ${plural(state.items.length, "Referenz", "Referenzen")}`;
  const pages = Math.max(1, Math.ceil(arr.length / PAGE_SIZE));
  page = Math.min(Math.max(1, page), pages);
  renderPager(arr.length, pages);
  if (!state.items.length) { list.innerHTML = '<div class="empty-list">Noch keine Referenzen. Mit „+ Neue Referenz“ legen Sie die erste an.</div>'; return; }
  if (!arr.length) { list.innerHTML = '<div class="empty-list">Keine Referenz passt zu Suche und Filtern.</div>'; return; }
  const rows = arr.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  list.innerHTML = `<table class="rt"><thead><tr>${tableHead(rows.every(r => isMarked(r.id)))}</tr></thead><tbody>${rows.map(tableRow).join("")}</tbody></table>`;
}

function renderPager(n, pages) {
  const pg = $("pager");
  if (pages <= 1) { pg.hidden = true; pg.innerHTML = ""; return; }
  pg.hidden = false;
  const nums = [];
  for (let i = 1; i <= pages; i++) {
    if (i === 1 || i === pages || Math.abs(i - page) <= 1) nums.push(i);
    else if (nums[nums.length - 1] !== "…") nums.push("…");
  }
  pg.innerHTML = `<span>${(page - 1) * PAGE_SIZE + 1}–${Math.min(page * PAGE_SIZE, n)} von ${n}</span>
    <button class="btn" type="button" data-page="${page - 1}" ${page === 1 ? "disabled" : ""} aria-label="Vorherige Seite">‹</button>
    ${nums.map(x => x === "…" ? '<span class="gap">…</span>' : `<button class="btn" type="button" data-page="${x}" ${x === page ? 'aria-current="page"' : ""}>${x}</button>`).join("")}
    <button class="btn" type="button" data-page="${page + 1}" ${page === pages ? "disabled" : ""} aria-label="Nächste Seite">›</button>`;
}

/** `onOpen(id)` wird aufgerufen, wenn eine Zeile angeklickt oder mit Enter geöffnet wird. */
export function initTabelle({ onOpen }) {
  /** Klick oder Tastendruck auf einen Spaltenkopf (sortieren) oder eine Zeile (öffnen). */
  const activate = target => {
    const th = target.closest("th[data-sort]"), tr = target.closest("tr[data-id]");
    if (th) { sortBy(th.dataset.sort); renderList(); }
    else if (tr) onOpen(tr.dataset.id);
    return !!(th || tr);
  };
  $("list").addEventListener("click", e => { if (!e.target.closest("input")) activate(e.target); });
  $("list").addEventListener("keydown", e => {
    if ((e.key !== "Enter" && e.key !== " ") || e.target.matches("input")) return;
    if (activate(e.target)) e.preventDefault();
  });
  $("list").addEventListener("change", e => {
    const m = e.target.closest("[data-mark]");
    if (m) return setMarks([m.dataset.mark], m.checked);
    if (e.target.matches("[data-markpage]")) setMarks($$("#list [data-mark]").map(x => x.dataset.mark), e.target.checked);
  });
  $("pager").addEventListener("click", e => {
    const b = e.target.closest("[data-page]"); if (!b || b.disabled) return;
    page = Number(b.dataset.page); renderList(); $("list").scrollIntoView({ block: "nearest" });
  });
  initFilter(() => { page = 1; renderList(); });
}
