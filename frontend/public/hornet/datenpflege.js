// Datenpflege: Abteilungskürzel anlegen, umbenennen und löschen. Admins ändern hier auch den Namen des Feldes.
import { adminMode } from '../admin-mode.js';
import { $, $$ } from '../dom.js';
import { esc } from '../html.js';
import { api } from './api.js';
import { plural } from './format.js';
import { createPanel } from './panels.js';

const NO_NAME = 'ohne Kürzel';
const FELD = 'abteilung';   // Schlüssel der Bezeichnung in app/hornet/labels.py
const FELD_HINT = 'So heißt das Feld in Formular, Steckbrief, Word und CSV. Bitte beide Sprachen anpassen. Ein leeres Feld stellt die ursprüngliche Bezeichnung wieder her.';

const setMessage = (text) => { $('#pflegeMsg').textContent = text; };

const row = ({ kuerzel, anzahl }) => `<tr>
  <td${kuerzel ? ' translate="no"' : ''}>${kuerzel ? esc(kuerzel) : `<em class="hint">${NO_NAME}</em>`}</td>
  <td>${anzahl}</td>
  <td><input type="text" maxlength="40" data-alt="${esc(kuerzel)}" aria-label="Neues Kürzel für ${esc(kuerzel || NO_NAME)}" placeholder="neues Kürzel"></td>
  <td><button class="btn" type="button" data-rename="${esc(kuerzel)}">Umbenennen</button>${anzahl ? '' : ` <button class="btn" type="button" data-delete="${esc(kuerzel)}">Löschen</button>`}</td>
</tr>`;

const table = (rows) => `<table class="pt">
  <thead><tr><th>Kürzel</th><th>Referenzen</th><th>Neues Kürzel</th><th></th></tr></thead>
  <tbody>${rows.map(row).join('')}</tbody>
</table>`;

const drawAbteilungen = (rows) => { $('#abtTable').innerHTML = rows.length ? table(rows) : '<p class="hint">Noch keine Kürzel.</p>'; };

async function loadAbteilungen() {
  const box = $('#abtTable');
  try {
    drawAbteilungen(await api.abteilungen());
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
  if (!changed) setMessage(`„${alt || NO_NAME}“ → „${neu}“ umbenannt.`);
  else setMessage(`„${alt || NO_NAME}“ → „${neu}“ in ${changed} ${plural(changed, 'Referenz', 'Referenzen')} geändert.`);
  loadAbteilungen();
  onRenamed();
}

async function add(event) {
  event.preventDefault();
  const input = $('#abtNewName');
  const kuerzel = input.value.trim();
  if (!kuerzel) {
    setMessage('Bitte ein neues Kürzel eingeben.');
    input.focus();
    return;
  }
  try {
    drawAbteilungen(await api.abteilungAnlegen(kuerzel));
    input.value = '';
    setMessage(`Kürzel „${kuerzel}“ hinzugefügt.`);
  } catch (err) {
    setMessage(err.detail || 'Hinzufügen nicht möglich.');
  }
  input.focus();
}

async function remove(kuerzel) {
  try {
    drawAbteilungen(await api.abteilungLoeschen(kuerzel));
    setMessage(`Kürzel „${kuerzel}“ gelöscht.`);
  } catch (err) {
    setMessage(err.detail || 'Löschen nicht möglich.');
  }
}

// ---------- Name des Feldes ----------
let feldnamen = null;   // { revision, eintraege }, nur für Admins

function drawFeld(next) {
  feldnamen = next;
  const { de, en, standard } = next.eintraege[FELD];
  Object.assign($('#feldDe'), { value: de, placeholder: standard.de });
  Object.assign($('#feldEn'), { value: en, placeholder: standard.en });
}

async function loadFeld() {
  $('#feldForm').hidden = true;
  $('#feldHint').textContent = '';
  try {
    if (!(await api.session()).admin) {
      $('#feldHint').textContent = 'Den Namen des Feldes können nur Admins ändern.';
      return;
    }
    if (!adminMode()) {
      $('#feldHint').textContent = 'Um den Namen des Feldes zu ändern, schalten Sie oben den „Admin-Modus“ ein.';
      return;
    }
    drawFeld(await api.feldnamen());
    $('#feldHint').textContent = FELD_HINT;
    $('#feldForm').hidden = false;
  } catch {
    $('#feldHint').textContent = 'Der Dienst ist nicht erreichbar.';
  }
}

async function saveFeld(event) {
  event.preventDefault();
  const button = $('#feldForm button');
  const namen = Object.fromEntries(Object.entries(feldnamen.eintraege).map(([key, { de, en }]) => [key, { de, en }]));
  namen[FELD] = { de: $('#feldDe').value, en: $('#feldEn').value };
  button.disabled = true;
  try {
    drawFeld((await api.feldnamenSpeichern(feldnamen.revision, namen)).bezeichnungen);
    setMessage('Name des Feldes gespeichert.');
    document.dispatchEvent(new Event('begriffe:change'));   // view.js setzt den neuen Namen überall ein
  } catch (err) {
    if (err.status === 409) await loadFeld();   // jemand anderes war schneller: dessen Stand zeigen
    setMessage(err.status === 409 ? 'Inzwischen hat jemand anderes gespeichert. Bitte noch einmal ändern.'
      : 'Speichern nicht möglich. Semikolon und geschweifte Klammern sind nicht erlaubt.');
  } finally {
    button.disabled = false;
  }
}

/** `onRenamed()` wird nach dem Umbenennen aufgerufen und lädt die Liste neu. */
export function initDatenpflege({ onRenamed }) {
  const panel = createPanel('#pflege', ['#btnPflegeClose', '#btnPflegeDone']);
  $('#btnPflege').addEventListener('click', () => {
    setMessage('');
    $('#abtNewName').value = '';
    panel.open();
    loadAbteilungen();
    loadFeld();
  });
  $('#abtNew').addEventListener('submit', add);
  $('#feldForm').addEventListener('submit', saveFeld);
  $('#abtTable').addEventListener('click', (e) => {
    const button = e.target.closest('[data-rename]');
    if (button) rename(button.dataset.rename, onRenamed);
    const unused = e.target.closest('[data-delete]');
    if (unused) remove(unused.dataset.delete);
  });
  $('#abtTable').addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' || !e.target.matches('input[data-alt]')) return;
    e.preventDefault();
    e.target.closest('tr').querySelector('[data-rename]').click();
  });
}
