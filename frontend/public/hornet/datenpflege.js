/* Datenpflege: Abteilungskürzel in allen Referenzen umbenennen. */
import { api } from "./api.js";
import { $, $$ } from "./dom.js";
import { esc, plural } from "./format.js";

async function loadAbteilungen() {
  const box = $("abtTable");
  try {
    const rows = await api.abteilungen();
    box.innerHTML = rows.length ? `<table class="pt"><thead><tr><th>Kürzel</th><th>Referenzen</th><th>Neues Kürzel</th><th></th></tr></thead><tbody>${rows.map(r =>
      `<tr><td>${r.kuerzel ? esc(r.kuerzel) : '<em class="hint">ohne Kürzel</em>'}</td><td>${r.anzahl}</td>
       <td><input type="text" maxlength="40" data-alt="${esc(r.kuerzel)}" aria-label="Neues Kürzel für ${esc(r.kuerzel || "ohne Kürzel")}" placeholder="neues Kürzel"></td>
       <td><button class="btn" type="button" data-rename="${esc(r.kuerzel)}">Umbenennen</button></td></tr>`).join("")}</tbody></table>`
      : '<p class="hint">Noch keine Referenzen.</p>';
  } catch { box.innerHTML = '<p class="hint">Der Dienst ist nicht erreichbar.</p>'; }
}
function openPflege() { $("pflegeMsg").textContent = ""; $("scrim").hidden = false; $("pflege").hidden = false; loadAbteilungen(); }
export function closePflege() { $("pflege").hidden = true; if ($("panel").hidden) $("scrim").hidden = true; }
async function renameAbteilung(alt, onRenamed) {
  const inp = $$("#abtTable input[data-alt]").find(i => i.dataset.alt === alt);
  const neu = (inp?.value || "").trim();
  if (!neu) { $("pflegeMsg").textContent = "Bitte ein neues Kürzel eingeben."; inp?.focus(); return; }
  let d;
  try { d = await api.umbenennen(alt, neu); }
  catch { $("pflegeMsg").textContent = "Umbenennen nicht möglich."; return; }
  $("pflegeMsg").textContent = `„${alt || "ohne Kürzel"}“ → „${neu}“ in ${d.geaendert} ${plural(d.geaendert, "Referenz", "Referenzen")} geändert.`;
  loadAbteilungen(); onRenamed();
}

/** `onRenamed()` wird nach dem Umbenennen aufgerufen und lädt die Liste neu. */
export function initDatenpflege({ onRenamed }) {
  $("btnPflege").addEventListener("click", openPflege);
  $("btnPflegeClose").addEventListener("click", closePflege);
  $("btnPflegeDone").addEventListener("click", closePflege);
  $("abtTable").addEventListener("click", e => { const b = e.target.closest("[data-rename]"); if (b) renameAbteilung(b.dataset.rename, onRenamed); });
  $("abtTable").addEventListener("keydown", e => {
    if (e.key === "Enter" && e.target.matches("input[data-alt]")) { e.preventDefault(); e.target.closest("tr").querySelector("[data-rename]").click(); }
  });
}
