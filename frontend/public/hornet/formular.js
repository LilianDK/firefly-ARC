// Formular „Neue Referenz“ / „Referenz bearbeiten“: öffnen, speichern, Schreibhilfen anbinden.
import { $ } from '../dom.js';
import { esc } from '../html.js';
import { store } from '../storage.js';
import { api } from './api.js';
import { STORAGE } from './config.js';
import { initDokument, resetDokument } from './dokument.js';
import {
  FORMULIERUNG_FIELDS, KORREKTUR_FIELDS, TRANSLATED_FIELDS, applySuggestion, drawAuswahl, fillForm, formValues, initFelder, input, openAllGroups, showErrors,
} from './felder.js';
import { initFormulierung, resetFormulierung } from './formulierung.js';
import { initKorrektur, resetKorrektur, showLlmHint } from './korrektur.js';
import { SAVE_FAILED, toast } from './meldungen.js';
import { createPanel } from './panels.js';
import { findErrors } from './pruefung.js';
import { state } from './zustand.js';

const LANGUAGE_HINT = {
  de: 'Die Texte dieses Formulars sind deutsch. Was Sie ändern, wird ins Englische übersetzt und ersetzt dort die bisherige Fassung.',
  en: 'Die Texte dieses Formulars sind englisch. Was Sie ändern, wird ins Deutsche übersetzt und ersetzt dort die bisherige Fassung.',
};
const FOCUS_DELAY = 30;   // ms, bis das Panel sichtbar ist

let panel;
let editingId = null;     // Referenz im Formular (null = neu)
let opened = {};          // Werte beim Öffnen
let onSaved = async () => {};

const setMessage = (text) => { $('#formMsg').textContent = text; };

/** Abteilungskürzel als Vorschläge: die verwendeten sofort, die in der Datenpflege angelegten kommen vom Dienst. */
async function fillAbteilungen() {
  const draw = (names) => { $('#abtList').innerHTML = names.map((name) => `<option value="${esc(name)}">`).join(''); };
  draw([...new Set(state.items.map((r) => r.abteilung).filter(Boolean))].sort());
  const rows = await api.abteilungen().catch(() => null);
  if (rows) draw(rows.map((row) => row.kuerzel).filter(Boolean));
}

/** Formular öffnen: mit einer Referenz zum Bearbeiten, ohne für eine neue. */
export function openForm(r) {
  editingId = r?.id ?? null;
  $('#panelTitle').textContent = r ? 'Referenz bearbeiten' : 'Neue Referenz';
  // Neu: die zuletzt verwendete Informationsquelle vorausfüllen
  fillForm(r || { abteilung: store(STORAGE.quelle) });
  opened = formValues();
  state.formLanguage = Lang.current;
  $('#langHint').textContent = LANGUAGE_HINT[state.formLanguage];
  fillAbteilungen();
  showErrors([]);
  setMessage('');
  resetDokument();
  openAllGroups();
  showLlmHint();
  panel.open();
  resetKorrektur();
  resetFormulierung();
  const first = input(!r && !input('abteilung').value ? 'abteilung' : 'name');
  setTimeout(() => first.focus(), FOCUS_DELAY);
}

/** Legt die Referenz an oder ändert sie und gibt ihre Kennung zurück. */
async function send(values) {
  if (!editingId) return (await api.create(values, state.formLanguage)).id;
  const geaendert = TRANSLATED_FIELDS.filter((key) => values[key] !== opened[key]);
  await api.update(editingId, { ...values, geaendert }, state.formLanguage);
  return editingId;
}

async function save(event) {
  event.preventDefault();
  const values = formValues();
  const errors = findErrors(values);
  showErrors(errors);
  if (errors.length) {
    setMessage('Bitte die markierten Felder ausfüllen.');
    $('.ref-field.invalid input, .ref-field.invalid textarea')?.focus();
    return;
  }
  store(STORAGE.quelle, values.abteilung);
  $('#btnSave').disabled = true;
  setMessage('Wird gespeichert …');
  try {
    state.selectedId = await send(values);
    toast(editingId ? 'Änderungen gespeichert' : 'Referenz angelegt');
    panel.close();
    await onSaved();
  } catch (err) {
    setMessage(err.detail || SAVE_FAILED);
  } finally {
    $('#btnSave').disabled = false;
  }
}

/** Listen oder Sprache haben sich geändert: Auswahl im offenen Formular neu aufbauen, Eingaben bleiben. */
export function redrawForm() {
  if (panel.isOpen()) drawAuswahl(formValues());
}

/** Strg+S: das offene Formular speichern. */
export function submitForm() {
  if (panel.isOpen() && !$('#btnSave').disabled) $('#refForm').requestSubmit();
}

/** `onSaved()` wird nach dem Speichern aufgerufen und lädt die Liste neu. */
export function initFormular(callbacks) {
  onSaved = callbacks.onSaved;
  panel = createPanel('#panel', ['#btnClose', '#btnCancel'], () => {
    editingId = null;
    resetDokument();
    resetFormulierung();
  });
  initFelder();
  $('#btnNew').addEventListener('click', () => openForm(null));
  $('#refForm').addEventListener('submit', save);
  initKorrektur(KORREKTUR_FIELDS.map(input));
  FORMULIERUNG_FIELDS.forEach((key) => initFormulierung(key, input(key)));
  initDokument((fields) => {
    const count = applySuggestion(fields);
    resetFormulierung();
    return count;
  });
}
