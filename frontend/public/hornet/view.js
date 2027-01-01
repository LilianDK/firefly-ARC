// Fenster „Projektreferenzen“ (hornet): lädt die Referenzen und verbindet die einzelnen Teile der Ansicht.
import { $ } from '../dom.js';
import { api } from './api.js';
import { drawNamen, setBegriffe } from './begriffe.js';
import { MOBILE_QUERY, REFRESH_MS } from './config.js';
import { initDatenpflege } from './datenpflege.js';
import { initExport } from './export.js';
import { fillFilters } from './filter.js';
import { initFormular, openForm, redrawForm, submitForm } from './formular.js';
import { notice } from './meldungen.js';
import { initMerkliste, pruneMarks } from './merkliste.js';
import { initPanels } from './panels.js';
import { initSteckbrief, renderDetail } from './steckbrief.js';
import { initTabelle, renderList } from './tabelle.js';
import { hasItem, select, state } from './zustand.js';

const TAKEOVER_PENDING = 'Die Referenzen aus dem bisherigen, eigenständigen hornet fehlen hier noch, weil es zurzeit nicht erreichbar ist. '
  + 'Sobald es läuft, werden sie automatisch übernommen. Gab es kein eigenständiges hornet, HORNET_URL leer setzen.';
const NOT_SIGNED_IN = 'Sie sind nicht angemeldet. Bitte im App-Portal anmelden und diese Seite danach neu laden.';
const LOAD_FAILED = 'Die Referenzen konnten nicht geladen werden. Läuft der Dienst?';

let started = false;
const isVisible = () => !$('#hornet').hidden;

/** Bezeichnungen und Listen einsetzen: nach einer Änderung durch Admins und nach einem Sprachwechsel. */
function drawBegriffe() {
  drawNamen();
  redrawForm();
}

function render() {
  fillFilters();
  renderList();
  renderDetail();
}

/** Lädt alle Referenzen neu und zeichnet Tabelle und Steckbrief. */
async function refresh() {
  try {
    const [items, pending, begriffe] = await Promise.all([api.list(), api.takeoverPending(), api.begriffe()]);
    if (setBegriffe(begriffe)) drawBegriffe();
    state.items = items;
    notice(pending ? TAKEOVER_PENDING : '');
    // Vor der Übernahme die Merkliste nicht aufräumen, die Referenzen kommen noch
    if (!pending) pruneMarks(hasItem);
    if (!hasItem(state.selectedId)) state.selectedId = null;
    render();
  } catch (err) {
    notice(err.status === 401 ? NOT_SIGNED_IN : LOAD_FAILED, true);
  }
}

const refreshVisible = () => { if (isVisible()) refresh(); };

function openRow(id) {
  select(id);
  render();
  if (window.matchMedia(MOBILE_QUERY).matches) $('#detail').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function start() {
  initTabelle({ onOpen: openRow });
  initSteckbrief({ openForm, render, refresh });
  initMerkliste({ onChange: render });
  initFormular({ onSaved: refresh });
  initExport();
  initDatenpflege({ onRenamed: refresh });
  initPanels(isVisible);
  setInterval(refreshVisible, REFRESH_MS);
  window.addEventListener('focus', refreshVisible);
  document.addEventListener('begriffe:change', refreshVisible);   // gerade gespeichert, siehe admin-terms.js
  document.addEventListener('lang:change', () => { drawBegriffe(); render(); refreshVisible(); });   // Zahlen in der neuen Schreibweise, Texte in der neuen Sprache
}

/** Ansicht wurde geöffnet: beim ersten Mal aufbauen, danach nur neu laden. */
export function showReferences() {
  if (!started) {
    started = true;
    start();
  }
  refresh();
}

/** Strg+S in dieser Ansicht. */
export function saveReference() {
  if (started) submitForm();
}
