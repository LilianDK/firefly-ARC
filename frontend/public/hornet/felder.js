// Eingabefelder des Formulars: füllen, auslesen, Fehler anzeigen, Abschnitte auf- und zuklappen.
import { $, $$, el } from '../dom.js';
import { esc } from '../html.js';
import { KEIN_KRITIS, KLASSIFIZIERUNGEN, KRITIS, STANDARD_KLASSIFIZIERUNG, THEMEN } from './config.js';

const TEXT_FIELDS = ['name', 'kunde', 'von', 'bis', 'beschreibung', 'situation', 'herausforderungen', 'loesung',
  'sonstiges', 'abteilung', 'sharepoint'];
// Felder mit „Besser formulieren“, wie FELDER in services/profile-service/app/hornet/formulierung.py
export const FORMULIERUNG_FIELDS = ['name', 'beschreibung', 'situation', 'herausforderungen', 'loesung', 'sonstiges'];
export const KORREKTUR_FIELDS = [...FORMULIERUNG_FIELDS, 'kunde'];

// Felder, die auf Deutsch und Englisch gespeichert werden, wie FELDER in services/profile-service/app/hornet/uebersetzung.py
export const TRANSLATED_FIELDS = ['beschreibung', 'situation', 'herausforderungen', 'loesung', 'sonstiges'];

const VOLUME_INPUTS = { volumenPT: '#f_volPT', volumenEUR: '#f_volEUR' };

export const input = (key) => $(`#f_${key}`);

// ---------- Werte ----------
const themaBoxes = () => $$('input[name="thema"]');
const setThemen = (themen) => themaBoxes().forEach((box) => { box.checked = themen.includes(box.value); });

function setLaufend(on) {
  input('laufend').checked = on;
  input('bis').disabled = on;
  if (on) input('bis').value = '';
}

function drawCounter() {
  const { value, maxLength } = input('beschreibung');
  $('#c_beschreibung').textContent = `${value.length} / ${maxLength} Zeichen`;
}

/** Alle Felder auf die Werte einer Referenz setzen, was fehlt, auf den Standard. */
export function fillForm(r) {
  TEXT_FIELDS.forEach((key) => { input(key).value = r[key] || ''; });
  for (const [key, selector] of Object.entries(VOLUME_INPUTS)) $(selector).value = r[key] ?? '';
  setLaufend(!!r.laufend);
  input('klassifizierung').value = r.klassifizierung || STANDARD_KLASSIFIZIERUNG;
  input('kritis').value = r.kritis || KEIN_KRITIS;
  setThemen(r.themen || []);
  drawCounter();
}

/** Nur die vorgeschlagenen Werte eintragen. Gibt zurück, wie viele Felder es waren. */
export function applySuggestion(fields) {
  const texts = TEXT_FIELDS.filter((key) => fields[key]);
  texts.forEach((key) => { input(key).value = fields[key]; });
  const volumes = Object.keys(VOLUME_INPUTS).filter((key) => fields[key] != null);
  volumes.forEach((key) => { $(VOLUME_INPUTS[key]).value = fields[key]; });
  if (fields.kritis) input('kritis').value = fields.kritis;
  const themen = fields.themen || [];
  if (themen.length) setThemen(themen);
  setLaufend(!!fields.laufend);
  drawCounter();
  return texts.length + volumes.length + (fields.kritis ? 1 : 0) + (themen.length ? 1 : 0);
}

function readVolume(selector) {
  const text = $(selector).value.trim();
  return text === '' ? null : Number(text);
}

export function formValues() {
  const texts = Object.fromEntries(TEXT_FIELDS.map((key) => [key, input(key).value.trim()]));
  const laufend = input('laufend').checked;
  return {
    ...texts,
    laufend,
    bis: laufend ? '' : texts.bis,
    volumenPT: readVolume(VOLUME_INPUTS.volumenPT),
    volumenEUR: readVolume(VOLUME_INPUTS.volumenEUR),
    klassifizierung: input('klassifizierung').value || STANDARD_KLASSIFIZIERUNG,
    kritis: input('kritis').value || KEIN_KRITIS,
    themen: themaBoxes().filter((box) => box.checked).map((box) => box.value),
  };
}

// ---------- Abschnitte und Fehler ----------
function setGroup(group, open) {
  group.classList.toggle('collapsed', !open);
  group.querySelector('.gt-toggle').setAttribute('aria-expanded', String(open));
}

export const openAllGroups = () => $$('#refForm .group').forEach((group) => setGroup(group, true));

/** Zeigt genau diese Fehler an: [[Feld (data-f in index.html), Meldung]]. */
export function showErrors(errors) {
  for (const field of $$('.ref-field.invalid')) {
    field.classList.remove('invalid');
    field.querySelector('.err')?.remove();
  }
  for (const [key, message] of errors) {
    const field = $(`.ref-field[data-f="${key}"]`);
    field.classList.add('invalid');
    field.append(el('span', { class: 'err', text: message }));
    setGroup(field.closest('.group'), true);  // ein zugeklappter Abschnitt öffnet sich, wenn dort etwas fehlt
  }
}

// ---------- Aufbau ----------
const options = (values, selected) => values
  .map((value) => `<option${value === selected ? ' selected' : ''}>${esc(value)}</option>`).join('');

export function initFelder() {
  input('kritis').innerHTML = options(KRITIS, KEIN_KRITIS);
  input('klassifizierung').innerHTML = options(KLASSIFIZIERUNGEN, STANDARD_KLASSIFIZIERUNG);
  input('themen').innerHTML = THEMEN.map((thema) => `<label class="ref-check">
    <input type="checkbox" name="thema" value="${esc(thema)}"> ${esc(thema)}</label>`).join('');
  input('laufend').addEventListener('change', (e) => setLaufend(e.target.checked));
  input('beschreibung').addEventListener('input', drawCounter);
  $('#refForm').addEventListener('click', (e) => {
    const group = e.target.closest('.gt-toggle')?.closest('.group');
    if (group) setGroup(group, group.classList.contains('collapsed'));
  });
}
