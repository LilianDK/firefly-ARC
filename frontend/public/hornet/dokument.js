/* PDF oder Word hochladen: das Sprachmodell liest das Dokument und füllt das Formular vor. */
import { api } from "./api.js";
import { $ } from "./dom.js";

let docBusy = false;
function dropMsg(text, kind) { const m = $("dropMsg"); m.textContent = text; m.className = "st" + (kind ? " " + kind : ""); }

async function readDocument(file, applyFields) {
  if (docBusy || !file) return;
  if (!/\.(pdf|docx)$/i.test(file.name)) return dropMsg("Bitte eine PDF- oder Word-Datei (.docx) wählen.", "err");
  docBusy = true; $("drop").classList.add("busy");
  dropMsg(`„${file.name}“ wird ausgelesen … das kann einige Minuten dauern.`);
  try {
    const d = await api.dokument(file);
    const n = applyFields(d.felder || {});
    dropMsg(n ? `${n} Felder aus „${file.name}“ vorausgefüllt. Bitte prüfen und dann speichern.` : "Im Dokument wurden keine passenden Angaben gefunden.", n ? "ok" : "err");
  } catch (err) { dropMsg(err.detail || "Das Dokument konnte nicht ausgelesen werden.", "err"); }
  finally { docBusy = false; $("drop").classList.remove("busy"); }
}

export const clearUploadMessage = () => dropMsg("");

/** `applyFields(felder)` trägt die Werte ins Formular ein und gibt ihre Anzahl zurück. */
export function initDokument(applyFields) {
  const drop = $("drop");
  $("docFile").addEventListener("change", e => { readDocument(e.target.files[0], applyFields); e.target.value = ""; });
  ["dragenter", "dragover"].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", e => readDocument(e.dataTransfer.files[0], applyFields));
}
