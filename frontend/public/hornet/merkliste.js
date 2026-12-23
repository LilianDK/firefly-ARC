/* Merkliste: gemerkte Referenzen, im Browser gespeichert, gesammelt als Word-Datei herunterladbar. */
import { api } from "./api.js";
import { STORAGE } from "./config.js";
import { $, saveBlob } from "./dom.js";
import { plural } from "./format.js";
import { toast } from "./meldungen.js";
import { store } from "./speicher.js";

const marks = new Set(store.get(STORAGE.marks, []));
let onChange = () => {};

export const isMarked = id => marks.has(id);

export function setMarks(ids, on) {
  ids.forEach(id => on ? marks.add(id) : marks.delete(id));
  save(); onChange();
}

/** Nimmt Referenzen, die es nicht mehr gibt, aus der Merkliste. */
export function pruneMarks(exists) {
  const gone = [...marks].filter(id => !exists(id));
  gone.forEach(id => marks.delete(id));
  if (gone.length) save(); else updateButtons();
}

function save() { store.set(STORAGE.marks, [...marks]); updateButtons(); }

function updateButtons() {
  const n = marks.size;
  $("btnBulk").textContent = `★ Gemerkte herunterladen (${n})`;
  $("btnBulk").hidden = !n; $("btnMarkClear").hidden = !n;
}

async function downloadMarked() {
  const ids = [...marks]; if (!ids.length) return;
  $("btnBulk").disabled = true;
  try {
    const { blob, filename } = await api.wordBulk(ids);
    saveBlob(blob, filename);
    toast(`${ids.length} ${plural(ids.length, "Steckbrief", "Steckbriefe")} heruntergeladen`);
  } catch { toast("Download nicht möglich"); }
  finally { $("btnBulk").disabled = false; }
}

export function initMerkliste(options) {
  onChange = options.onChange;
  $("btnBulk").addEventListener("click", downloadMarked);
  $("btnMarkClear").addEventListener("click", () => setMarks([...marks], false));
}
