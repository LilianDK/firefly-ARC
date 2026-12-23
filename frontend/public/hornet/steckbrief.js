/* Steckbrief einer Referenz (rechts neben der Tabelle). */
import { api } from "./api.js";
import { $, saveBlob } from "./dom.js";
import { esc, fmtDuration, fmtRange, fmtVol, isApprox, months, newBadge } from "./format.js";
import { SAVE_FAILED, notice, toast } from "./meldungen.js";
import { isMarked, setMarks } from "./merkliste.js";
import { klasseOf, kritisOf, select, selectedItem, state } from "./zustand.js";

const EMPTY_TEXT = "Hier erscheint der Steckbrief einer Referenz mit Zeitraum, Volumen, Ausgangssituation, Herausforderungen und Lösung. Legen Sie mit „Neue Referenz“ den ersten Eintrag an.";
const SECTIONS = [["Projektbeschreibung", "beschreibung"], ["Ausgangssituation des Kunden", "situation"],
  ["Herausforderungen", "herausforderungen"], ["Lösung", "loesung"], ["Sonstiges", "sonstiges"]];

function labelsHtml(r) {
  return `<span class="labels"><span class="lab kritis" title="KRITIS-Sektor">${esc(kritisOf(r))}</span>${(r.themen || []).map(t => `<span class="lab">${esc(t)}</span>`).join("")}</span>`;
}
function sectionHtml(title, text) {
  const has = text && String(text).trim();
  return `<div class="sec${has ? "" : " na"}"><h3>${esc(title)}</h3><p>${has ? esc(text) : "Keine Angabe"}</p></div>`;
}
const fact = (k, v) => `<div class="fact"><span class="k">${k}</span><span class="v">${v}</span></div>`;

export function renderDetail() {
  const d = $("detail"), r = selectedItem();
  if (!r) {
    d.innerHTML = `<div class="placeholder"><strong>${state.items.length ? "Referenz auswählen" : "Noch keine Referenz ausgewählt"}</strong>
      <span>${state.items.length ? "Wählen Sie links eine Referenz, um den Steckbrief zu sehen." : EMPTY_TEXT}</span>
      ${state.items.length ? "" : '<button class="btn primary" type="button" data-act="new">+ Neue Referenz</button>'}</div>`;
    return;
  }
  const cls = klasseOf(r), marked = isMarked(r.id);
  const upd = r.updatedAt ? new Date(r.updatedAt).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" }) : "";
  d.innerHTML = `
    <button class="btn ghost closer" type="button" data-act="close" aria-label="Steckbrief schließen" title="Schließen">✕</button>
    <div class="head">
      <div><span class="rid">${esc(r.refnr || "")}</span><h2>${esc(r.name)}${newBadge(r)}</h2><div class="client">${esc(r.kunde)}</div>${labelsHtml(r)}</div>
      <div class="actions">
        <button class="btn" type="button" data-act="mark" aria-pressed="${marked}">${marked ? "★ Gemerkt" : "☆ Merken"}</button>
        <button class="btn" type="button" data-act="word">Als Word herunterladen</button>
        <button class="btn" type="button" data-act="edit">Bearbeiten</button><button class="btn danger" type="button" data-act="del">Löschen</button>
      </div>
    </div>
    ${state.confirmDelete ? `<div class="confirm"><span>„${esc(r.name)}“ endgültig löschen?</span><button class="btn danger solid" type="button" data-act="del-yes">Ja, löschen</button><button class="btn" type="button" data-act="del-no">Abbrechen</button></div>` : ""}
    <div class="facts">
      ${fact("Zeitraum", esc(fmtRange(r)))}
      ${fact("Dauer", esc(fmtDuration(months(r), isApprox(r)) || "–"))}
      ${fact("Volumen", esc(fmtVol(r)))}
      ${fact("Klassifizierung", `<span class="cls" data-cls="${esc(cls)}">${esc(cls)}</span>`)}
    </div>
    ${SECTIONS.map(([title, key]) => sectionHtml(title, r[key])).join("")}
    ${/^https?:\/\//i.test(r.sharepoint || "") ? `<div class="splink"><a href="${esc(r.sharepoint)}" target="_blank" rel="noopener noreferrer">↗ Im SharePoint öffnen</a></div>` : ""}
    <div class="meta">${r.abteilung ? `Informationsquelle: <strong>${esc(r.abteilung)}</strong>` : "Informationsquelle: nicht angegeben"}${upd ? ` · Zuletzt geändert am ${esc(upd)}` : ""}</div>`;
}

function askDelete(on) { state.confirmDelete = on; renderDetail(); }

async function deleteItem(r, refresh) {
  try {
    await api.remove(r.id);
    select(null);
    toast("Referenz gelöscht");
    await refresh();
  } catch { notice(SAVE_FAILED, true); }
}

async function downloadWord(r) {
  try {
    const { blob, filename } = await api.word(r.id);
    saveBlob(blob, filename);
  } catch { toast("Download nicht möglich"); }
}

/** `openForm(r)`: Formular öffnen (null = neu), `render()`: alles neu zeichnen, `refresh()`: neu laden. */
export function initSteckbrief({ openForm, render, refresh }) {
  const actions = {  // data-act des Buttons -> Aktion
    new: () => openForm(null),
    close: () => { select(null); render(); },
    del: () => askDelete(true),
    "del-no": () => askDelete(false),
    edit: r => r && openForm(r),
    mark: r => r && setMarks([r.id], !isMarked(r.id)),
    word: r => r && downloadWord(r),
    "del-yes": r => r && deleteItem(r, refresh),
  };
  $("detail").addEventListener("click", e => {
    const act = e.target.closest("[data-act]")?.dataset.act;
    if (act) actions[act](selectedItem());
  });
}
