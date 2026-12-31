// Fenster „Projektreferenzen“ (hornet): lädt die Referenzen und verbindet die einzelnen Teile der Ansicht.
import { $ } from '../dom.js';
import { api } from './api.js';
import { MOBILE_QUERY, REFRESH_MS } from './config.js';
import { initDatenpflege } from './datenpflege.js';
import { fillYears } from './filter.js';
import { initFormular, openForm, submitForm } from './formular.js';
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

function render() {
  renderList();
  renderDetail();
}

/** Lädt alle Referenzen neu und zeichnet Tabelle und Steckbrief. */
async function refresh() {
  try {
    const [items, pending] = await Promise.all([api.list(), api.takeoverPending()]);
    state.items = items;
    notice(pending ? TAKEOVER_PENDING : '');
    // Vor der Übernahme die Merkliste nicht aufräumen, die Referenzen kommen noch
    if (!pending) pruneMarks(hasItem);
    if (!hasItem(state.selectedId)) state.selectedId = null;
    fillYears();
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
  initDatenpflege({ onRenamed: refresh });
  initPanels(isVisible);
  setInterval(refreshVisible, REFRESH_MS);
  window.addEventListener('focus', refreshVisible);
  document.addEventListener('lang:change', () => { render(); refreshVisible(); });   // Zahlen in der neuen Schreibweise, Texte in der neuen Sprache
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
