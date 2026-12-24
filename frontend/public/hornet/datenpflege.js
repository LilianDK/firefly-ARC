// Datenpflege: Abteilungskürzel in allen Referenzen umbenennen.
import { $, $$ } from '../dom.js';
import { esc } from '../html.js';
import { api } from './api.js';
import { plural } from './format.js';
import { createPanel } from './panels.js';

const NO_NAME = 'ohne Kürzel';

const setMessage = (text) => { $('#pflegeMsg').textContent = text; };

const row = ({ kuerzel, anzahl }) => `<tr>
  <td>${kuerzel ? esc(kuerzel) : `<em class="hint">${NO_NAME}</em>`}</td>
  <td>${anzahl}</td>
  <td><input type="text" maxlength="40" data-alt="${esc(kuerzel)}" aria-label="Neues Kürzel für ${esc(kuerzel || NO_NAME)}" placeholder="neues Kürzel"></td>
  <td><button class="btn" type="button" data-rename="${esc(kuerzel)}">Umbenennen</button></td>
</tr>`;

const table = (rows) => `<table class="pt">
  <thead><tr><th>Kürzel</th><th>Referenzen</th><th>Neues Kürzel</th><th></th></tr></thead>
  <tbody>${rows.map(row).join('')}</tbody>
</table>`;

async function loadAbteilungen() {
  const box = $('#abtTable');
  try {
    const rows = await api.abteilungen();
    box.innerHTML = rows.length ? table(rows) : '<p class="hint">Noch keine Referenzen.</p>';
  } catch {
    box.innerHTML = '<p class="hint">Der Dienst ist nicht erreichbar.</p>';
  }
}

async function rename(alt, onRenamed) {
  const input = $$('#abtTable input[data-alt]').find((i) => i.dataset.alt === alt);
  const neu = (input?.value || '').trim();
  if (!neu) {
    setMessage('Bitte ein neues Kürzel eingeben.');
    input?.focus();
    return;
  }
  let changed;
  try {
    changed = (await api.umbenennen(alt, neu)).geaendert;
  } catch {
    setMessage('Umbenennen nicht möglich.');
    return;
  }
  setMessage(`„${alt || NO_NAME}“ → „${neu}“ in ${changed} ${plural(changed, 'Referenz', 'Referenzen')} geändert.`);
  loadAbteilungen();
  onRenamed();
}

/** `onRenamed()` wird nach dem Umbenennen aufgerufen und lädt die Liste neu. */
export function initDatenpflege({ onRenamed }) {
  const panel = createPanel('#pflege', ['#btnPflegeClose', '#btnPflegeDone']);
  $('#btnPflege').addEventListener('click', () => {
    setMessage('');
    panel.open();
    loadAbteilungen();
  });
  $('#abtTable').addEventListener('click', (e) => {
    const button = e.target.closest('[data-rename]');
    if (button) rename(button.dataset.rename, onRenamed);
  });
  $('#abtTable').addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' || !e.target.matches('input[data-alt]')) return;
    e.preventDefault();
    e.target.closest('tr').querySelector('[data-rename]').click();
  });
}
