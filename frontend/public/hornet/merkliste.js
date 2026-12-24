// Merkliste: gemerkte Referenzen, im Browser gespeichert, gesammelt als Word-Datei herunterladbar.
import { $, saveFile } from '../dom.js';
import { storeJson } from '../storage.js';
import { api } from './api.js';
import { STORAGE } from './config.js';
import { plural } from './format.js';
import { toast } from './meldungen.js';

const marks = new Set(storeJson(STORAGE.marks) || []);
let onChange = () => {};

export const isMarked = (id) => marks.has(id);

export function setMarks(ids, on) {
  ids.forEach((id) => (on ? marks.add(id) : marks.delete(id)));
  save();
  onChange();
}

/** Nimmt Referenzen, die es nicht mehr gibt, aus der Merkliste. */
export function pruneMarks(exists) {
  const gone = [...marks].filter((id) => !exists(id));
  gone.forEach((id) => marks.delete(id));
  if (gone.length) save();
  else drawButtons();
}

function save() {
  storeJson(STORAGE.marks, [...marks]);
  drawButtons();
}

function drawButtons() {
  $('#btnBulk').textContent = `★ Gemerkte herunterladen (${marks.size})`;
  $('#btnBulk').hidden = $('#btnMarkClear').hidden = !marks.size;
}

async function downloadMarked() {
  const ids = [...marks];
  if (!ids.length) return;
  const button = $('#btnBulk');
  button.disabled = true;
  try {
    saveFile(await api.wordBulk(ids));
    toast(`${ids.length} ${plural(ids.length, 'Steckbrief', 'Steckbriefe')} heruntergeladen`);
  } catch {
    toast('Download nicht möglich');
  } finally {
    button.disabled = false;
  }
}

/** `onChange()` wird aufgerufen, wenn sich die Merkliste ändert, und zeichnet neu. */
export function initMerkliste(options) {
  onChange = options.onChange;
  $('#btnBulk').addEventListener('click', downloadMarked);
  $('#btnMarkClear').addEventListener('click', () => setMarks([...marks], false));
}
