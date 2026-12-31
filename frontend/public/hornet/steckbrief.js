// Steckbrief einer Referenz (rechts neben der Tabelle).
import { $, saveFile } from '../dom.js';
import { esc } from '../html.js';
import { api } from './api.js';
import { fmtDuration, fmtRange, fmtVol, newBadge } from './format.js';
import { SAVE_FAILED, notice, toast } from './meldungen.js';
import { isMarked, setMarks } from './merkliste.js';
import { klasseOf, kritisOf, select, selectedItem, state } from './zustand.js';

const SECTIONS = {
  beschreibung: 'Projektbeschreibung',
  situation: 'Ausgangssituation des Kunden',
  herausforderungen: 'Herausforderungen',
  loesung: 'Lösung',
  sonstiges: 'Sonstiges',
};

// ---------- Darstellung ----------
const button = (action, label, cls = '', attrs = '') => `<button class="btn${cls && ` ${cls}`}" type="button" data-act="${action}"${attrs && ` ${attrs}`}>${label}</button>`;

const placeholder = (title, text, action = '') => `<div class="placeholder">
  <strong>${title}</strong>
  <span>${text}</span>
  ${action}
</div>`;

const nothingSelected = () => (state.items.length
  ? placeholder('Referenz auswählen', 'Wählen Sie links eine Referenz, um den Steckbrief zu sehen.')
  : placeholder('Noch keine Referenz ausgewählt',
    'Hier erscheint der Steckbrief einer Referenz mit Zeitraum, Volumen, Ausgangssituation, Herausforderungen und Lösung. Legen Sie mit „Neue Referenz“ den ersten Eintrag an.',
    button('new', '+ Neue Referenz', 'primary')));

const labels = (r) => `<span class="labels">
  <span class="lab kritis" title="KRITIS-Sektor">${esc(kritisOf(r))}</span>
  ${(r.themen || []).map((thema) => `<span class="lab">${esc(thema)}</span>`).join('')}
</span>`;

function head(r) {
  const marked = isMarked(r.id);
  return `<div class="head">
    <div>
      <span class="rid">${esc(r.refnr)}</span>
      <h2><span translate="no">${esc(r.name)}</span>${newBadge(r)}</h2>
      <div class="client" translate="no">${esc(r.kunde)}</div>
      ${labels(r)}
    </div>
    <div class="actions">
      ${button('mark', marked ? '★ Gemerkt' : '☆ Merken', '', `aria-pressed="${marked}"`)}
      ${button('word', 'Als Word herunterladen')}
      ${button('edit', 'Bearbeiten')}
      ${button('del', 'Löschen', 'danger')}
    </div>
  </div>`;
}

const confirmDelete = (r) => `<div class="confirm">
  <span>„${esc(r.name)}“ endgültig löschen?</span>
  ${button('del-yes', 'Ja, löschen', 'danger solid')}
  ${button('del-no', 'Abbrechen')}
</div>`;

const fact = (label, html) => `<div class="fact"><span class="k">${label}</span><span class="v">${html}</span></div>`;

function facts(r) {
  const klasse = esc(klasseOf(r));
  return `<div class="facts">
    ${fact('Zeitraum', esc(fmtRange(r)))}
    ${fact('Dauer', esc(fmtDuration(r)))}
    ${fact('Volumen', esc(fmtVol(r)))}
    ${fact('Klassifizierung', `<span class="cls" data-cls="${klasse}">${klasse}</span>`)}
  </div>`;
}

/** Hinweis an einem Text, der nicht in der gezeigten Sprache geschrieben wurde oder dessen andere Fassung noch fehlt. */
function translationState(t) {
  if (t?.state === 'pending') return ' <span class="tr pending">Übersetzung ausstehend</span>';
  return t?.state === 'translated' && t.source !== Lang.current ? ' <span class="tr">KI-übersetzt</span>' : '';
}

function section(title, text, translation) {
  const given = text?.trim();
  return `<div class="sec${given ? '' : ' na'}"><h3>${title}${given ? translationState(translation) : ''}</h3><p${given ? ' translate="no"' : ''}>${given ? esc(text) : 'Keine Angabe'}</p></div>`;
}

const sharepoint = (url) => (/^https?:\/\//i.test(url || '')
  ? `<div class="splink"><a href="${esc(url)}" target="_blank" rel="noopener noreferrer">↗ Im SharePoint öffnen</a></div>` : '');

function meta(r) {
  const source = r.abteilung ? `<strong translate="no">${esc(r.abteilung)}</strong>` : 'nicht angegeben';
  const updated = r.updatedAt && new Date(r.updatedAt).toLocaleString(Lang.locale, { dateStyle: 'medium', timeStyle: 'short' });
  return `<div class="meta">Informationsquelle: ${source}${updated ? ` · Zuletzt geändert am ${esc(updated)}` : ''}</div>`;
}

export function renderDetail() {
  const r = selectedItem();
  $('#detail').innerHTML = !r ? nothingSelected() : [
    button('close', '✕', 'ghost closer', 'aria-label="Steckbrief schließen" title="Schließen"'),
    head(r),
    state.confirmDelete ? confirmDelete(r) : '',
    facts(r),
    ...Object.entries(SECTIONS).map(([key, title]) => section(title, r[key], r.uebersetzung?.[key])),
    sharepoint(r.sharepoint),
    meta(r),
    translationLog(r),
  ].join('');
  if (r && state.logOpen) loadLog(r.id);
}

const translationLog = (r) => (Object.keys(r.uebersetzung || {}).length
  ? `<details class="trlog"${state.logOpen ? ' open' : ''}><summary>Übersetzungen</summary><div id="trLog">Wird geladen …</div></details>` : '');

function logEntry(e) {
  const [from, to] = e.source === 'de' ? ['de', 'en'] : ['en', 'de'];
  const at = new Date(e.at).toLocaleString(Lang.locale, { dateStyle: 'medium', timeStyle: 'short' });
  const user = e.user ? ` · <span>Eingegeben von</span> <span translate="no">${esc(e.user)}</span>` : '';
  return `<details>
    <summary><span>${SECTIONS[e.feld] || esc(e.feld)}</span> <span translate="no">${from.toUpperCase()} → ${to.toUpperCase()} · ${esc(at)}</span></summary>
    <p class="meta"><span>Modell</span> <span translate="no">${esc(e.model)}</span> · <span>Anweisung Version</span> <span translate="no">${esc(e.prompt_version)}</span>${user}</p>
    <div class="pair"><p lang="${from}" translate="no">${esc(e[from])}</p><p lang="${to}" translate="no">${esc(e[to])}</p></div>
  </details>`;
}

/** Herkunft der Übersetzungen: wann, welcher Text, in welche Richtung, mit welchem Modell, dazu Quelle und Übersetzung. */
async function loadLog(id) {
  let html;
  try {
    html = (await api.uebersetzungen(id)).map(logEntry).join('') || 'Noch nichts übersetzt.';
  } catch {
    html = 'Die Übersetzungen konnten nicht geladen werden.';
  }
  if (state.selectedId === id && $('#trLog')) $('#trLog').innerHTML = html;
}

// ---------- Aktionen ----------
function askDelete(on) {
  state.confirmDelete = on;
  renderDetail();
}

async function deleteItem(r, refresh) {
  try {
    await api.remove(r.id);
    select(null);
    toast('Referenz gelöscht');
    await refresh();
  } catch {
    notice(SAVE_FAILED, true);
  }
}

async function downloadWord(r) {
  try {
    saveFile(await api.word(r.id));
  } catch {
    toast('Download nicht möglich');
  }
}

/** `openForm(r)`: Formular öffnen (null = neu), `render()`: alles neu zeichnen, `refresh()`: neu laden. */
export function initSteckbrief({ openForm, render, refresh }) {
  // data-act des Knopfs -> Aktion. Bis auf „new“ gibt es sie nur, wenn eine Referenz gewählt ist
  const actions = {
    new: () => openForm(null),
    close: () => { select(null); render(); },
    edit: openForm,
    mark: (r) => setMarks([r.id], !isMarked(r.id)),
    word: downloadWord,
    del: () => askDelete(true),
    'del-no': () => askDelete(false),
    'del-yes': (r) => deleteItem(r, refresh),
  };
  $('#detail').addEventListener('click', (e) => {
    const action = e.target.closest('[data-act]')?.dataset.act;
    if (action) actions[action](selectedItem());
  });
  // „toggle“ steigt nicht auf, deshalb in der Fangphase
  $('#detail').addEventListener('toggle', (e) => {
    if (!e.target.matches('.trlog') || e.target.open === state.logOpen) return;
    state.logOpen = e.target.open;
    if (state.logOpen) loadLog(state.selectedId);
  }, true);
}
