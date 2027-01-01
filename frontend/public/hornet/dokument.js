// PDF oder Word hochladen: Das Sprachmodell liest das Dokument und füllt das Formular vor.
import { $ } from '../dom.js';
import { api } from './api.js';
import { state } from './zustand.js';

let run = null;   // laufendes Auslesen; gehört zu dem Formular, in dem es gestartet wurde

function setMessage(text, kind = '') {
  const node = $('#dropMsg');
  node.textContent = text;
  node.className = kind ? `st ${kind}` : 'st';
}

function setRun(next) {
  run = next;
  $('#drop').classList.toggle('busy', !!next);
}

/** Das Formular zeigt eine andere Referenz oder wird geschlossen: Ein noch laufendes Ergebnis darf dort nicht mehr landen. */
export function resetDokument() {
  setRun(null);
  setMessage('');
}

async function readDocument(file, applyFields) {
  if (run || !file) return;
  if (!/\.(pdf|docx)$/i.test(file.name)) {
    setMessage('Bitte eine PDF- oder Word-Datei (.docx) wählen.', 'err');
    return;
  }
  const current = {};
  setRun(current);
  setMessage(`„${file.name}“ wird ausgelesen … das kann einige Minuten dauern.`);
  try {
    const { felder } = await api.dokument(file, state.formLanguage);
    if (run !== current) return;   // Formular inzwischen gewechselt
    const count = applyFields(felder || {});
    if (count) setMessage(`${count} Felder aus „${file.name}“ vorausgefüllt. Bitte prüfen und dann speichern.`, 'ok');
    else setMessage('Im Dokument wurden keine passenden Angaben gefunden.', 'err');
  } catch (err) {
    if (run !== current) return;
    setMessage(err.detail || 'Das Dokument konnte nicht ausgelesen werden.', 'err');
  } finally {
    if (run === current) setRun(null);
  }
}

/** `applyFields(felder)` trägt die Werte ins Formular ein und gibt ihre Anzahl zurück. */
export function initDokument(applyFields) {
  const drop = $('#drop');
  $('#docFile').addEventListener('change', (e) => {
    readDocument(e.target.files[0], applyFields);
    e.target.value = '';
  });
  const highlight = (events, on) => events.forEach((type) => drop.addEventListener(type, (e) => {
    e.preventDefault();
    drop.classList.toggle('over', on);
  }));
  highlight(['dragenter', 'dragover'], true);
  highlight(['dragleave', 'drop'], false);
  drop.addEventListener('drop', (e) => readDocument(e.dataTransfer.files[0], applyFields));
}
