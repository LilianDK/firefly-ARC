// Versionen des eigenen Profils: Leiste über dem Formular zum Wechseln, Anlegen,
// Bearbeiten (Name, Unterschied) und Löschen. Den Inhalt lädt und speichert app.js.
import { el } from './dom.js';
import { t } from './i18n.js';

const STANDARD = 'standard';
const MAX_LABEL = 60;   // längere Unterschiede in der Auswahlliste kürzen; unter der Auswahl steht der volle Text

let root;
let app;
let list = [{ id: STANDARD, name: 'Standard', difference: '' }];
let current = STANDARD;
let mode = '';          // '' | 'new' | 'edit'
let busy = false;
let error = '';
let draft = {};

const entry = () => list.find((v) => v.id === current) || list[0];
// Läuft gerade ein Wechsel, Anlegen o. Ä.? Dann nicht zugleich speichern oder importieren
export const versionsBusy = () => busy;
export const versionPath = (id = current) => `/me/versions/${encodeURIComponent(id)}`;

/**
 * @param {object} hooks
 *   api, remember(id), recall()   Zugriff auf Service und lokale Ablage
 *   state()                       {saved, dirty, blocked}
 *   content()                     aktueller Formularinhalt {de, en}
 *   open(id)                      Version laden und anzeigen, true bei Erfolg
 *   created()                     Formularinhalt ist jetzt die neue, gespeicherte Version
 *   status(text, kind)
 */
export function initVersions(hooks) {
  app = hooks;
  root = document.querySelector('#versions');
  current = app.recall() || STANDARD;
}

export function setVersion(id) {
  current = id;
  app.remember(id);
  drawVersions();
}

export async function loadVersions() {
  list = (await app.api('/me/versions')).versions;
  // Zuletzt geöffnete Version inzwischen gelöscht (oder andere Person angemeldet)
  if (!list.some((v) => v.id === current)) setVersion(STANDARD);
}

// Eine Aktion zur Zeit; Fehler erscheinen in der Leiste
async function run(action) {
  if (busy || app.state().blocked) return;
  busy = true;
  error = '';
  drawVersions();
  try {
    await action();
  } catch (err) {
    error = t(err.message);
  }
  busy = false;
  drawVersions();
}

function openForm(next) {
  mode = next;
  error = '';
  draft = next === 'edit' ? { name: entry().name, difference: entry().difference } : { name: '', difference: '' };
  drawVersions();
  root.querySelector('input')?.focus();
}

function closeForm() {
  mode = '';
  error = '';
  drawVersions();
  root.querySelector('select')?.focus();
}

const change = (id) => {
  if (app.state().dirty && !confirm(t('Ungespeicherte Änderungen an dieser Version gehen verloren. Trotzdem wechseln?'))) {
    drawVersions();
    return;
  }
  run(() => app.open(id));
};

const submit = () => run(async () => {
  const details = { name: draft.name, difference: draft.difference };
  if (mode === 'new') {
    const created = await app.api('/me/versions', { method: 'POST', body: JSON.stringify({ ...details, ...app.content() }) });
    mode = '';
    list.push({ id: created.id, name: created.name, difference: created.difference });
    setVersion(created.id);
    app.created();
  } else {
    const changed = await app.api(versionPath(), { method: 'PATCH', body: JSON.stringify(details) });
    mode = '';
    list = list.map((v) => (v.id === changed.id ? changed : v));
    drawVersions();
  }
});

const remove = () => {
  if (!confirm(`${t('Diese Version endgültig löschen?')}\n\n${entry().name}`)) return;
  run(async () => {
    const id = current;
    await app.api(versionPath(id), { method: 'DELETE' });
    list = list.filter((v) => v.id !== id);
    await app.open(STANDARD);
  });
};

function label(v) {
  if (!v.difference) return v.name;
  const short = v.difference.length > MAX_LABEL ? `${v.difference.slice(0, MAX_LABEL).trimEnd()} …` : v.difference;
  return `${v.name} – ${short}`;
}

function field(key, title, placeholder, maxLength, required) {
  const id = `version-${key}`;
  const input = el('input', { id, type: 'text', placeholder: t(placeholder), required, autocomplete: 'off' });
  input.maxLength = maxLength;
  input.value = draft[key];
  input.disabled = busy;
  input.addEventListener('input', () => { draft[key] = input.value; });
  return el('div', { class: 'field' },
    el('label', { for: id }, t(title), required ? el('span', { class: 'req', text: ' *' }) : null), input);
}

function drawForm() {
  const isNew = mode === 'new';
  const form = el('form', { class: 'version-form' },
    isNew ? el('p', { class: 'hint', text: t('Die neue Version startet als Kopie dessen, was gerade im Formular steht. Die bisherige Version bleibt auf ihrem zuletzt gespeicherten Stand.') }) : null,
    field('name', 'Name der Version', 'z. B. Angebot Bank', 80, true),
    field('difference', 'Was ist an dieser Version anders?', 'z. B. Schwerpunkt Data Science, nur Projekte aus dem Bankenumfeld', 300, isNew || current !== STANDARD),
    el('div', { class: 'version-actions' },
      el('button', { type: 'submit', class: 'primary', disabled: busy }, t(isNew ? 'Version anlegen' : 'Übernehmen')),
      el('button', { type: 'button', disabled: busy, onclick: closeForm }, t('Abbrechen'))));
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    submit();
  });
  form.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !busy) closeForm();
    // Strg+S meint hier die neue Version, nicht die bisherige
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
      e.preventDefault();
      e.stopPropagation();
      form.requestSubmit();
    }
  });
  return form;
}

export function drawVersions() {
  if (!root) return;
  const { saved, blocked } = app.state();
  const off = busy || blocked;
  const select = el('select', { id: 'version-select', disabled: off || mode !== '' },
    list.map((v) => {
      const option = el('option', { value: v.id, text: label(v) });
      option.selected = v.id === current;
      return option;
    }));
  select.addEventListener('change', () => change(select.value));
  const v = entry();
  root.replaceChildren(...[
    el('div', { class: 'version-row' },
      el('label', { for: 'version-select', text: t('Profilversion') }),
      select,
      mode ? null : el('div', { class: 'version-actions' },
        el('button', { type: 'button', disabled: off || !saved, title: saved ? '' : t('Bitte zuerst das Profil speichern'), onclick: () => openForm('new') }, t('Neue Version')),
        el('button', { type: 'button', disabled: off || !saved, onclick: () => openForm('edit') }, t('Bearbeiten')),
        current === STANDARD ? null : el('button', { type: 'button', class: 'danger', disabled: off, onclick: remove }, t('Löschen')))),
    !mode && v.difference ? el('p', { class: 'hint', text: `${t('Unterschied')}: ${v.difference}` }) : null,
    mode ? drawForm() : null,
    error ? el('p', { class: 'version-error', role: 'alert', text: error }) : null,
  ].filter(Boolean));
}
