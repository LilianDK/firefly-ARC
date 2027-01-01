// Admin-Menü „Bezeichnungen und Listen“: Feldnamen und Auswahllisten der Projektreferenzen pflegen.
// Wer das darf, entscheidet der Profil-Service (routes/begriffe.py). Gespeichert wird je Reiter.
import { api } from './api.js';
import { $, el } from './dom.js';
import { locale, t } from './i18n.js';

const MAX_NAME = 80;   // wie MAX_NAME in app/hornet/labels.py
const NAMES = 'bezeichnungen';
const TABS = { [NAMES]: 'Bezeichnungen', klassifizierung: 'Klassifizierung', themen: 'Themen', kritis: 'KRITIS-Sektoren' };
const HINTS = {
  [NAMES]: 'So heißen die Felder in Formular, Tabelle, Steckbrief, Word und CSV. Word und CSV verwenden die deutsche Bezeichnung. Bitte beide Sprachen anpassen. Ein leeres Feld stellt die ursprüngliche Bezeichnung wieder her.',
  klassifizierung: 'Ein neuer Name gilt sofort in allen Referenzen. Bitte beide Sprachen anpassen. Die Reihenfolge ist der Schutzbedarf, aufsteigend. Neue Klassifizierungen sind immer vertraulich: Auftraggeber und Beschreibung erscheinen dann nicht im Lebenslauf.',
  themen: 'Ein neuer Name gilt sofort in allen Referenzen. Bitte beide Sprachen anpassen. Ausgeblendete Themen stehen für neue Referenzen nicht mehr zur Wahl, vorhandene Referenzen behalten sie.',
  kritis: 'Ein neuer Name gilt sofort in allen Referenzen. Bitte beide Sprachen anpassen. Ausgeblendete Sektoren stehen für neue Referenzen nicht mehr zur Wahl, vorhandene Referenzen behalten sie.',
};
// Wo eine Bezeichnung steht, die es in zwei Fassungen gibt oder die nicht für sich spricht
const PLACES = {
  klassifizierung: 'Formular, Word', klassifizierung_kurz: 'Tabelle, Filter, Steckbrief, CSV',
  name: 'Formular, CSV', name_kurz: 'Tabelle',
  zeitraum: 'Steckbrief, Filter, Word', zeitraum_kurz: 'Tabelle',
  kritis: 'Formular, Word, CSV', kritis_kurz: 'Tabelle, Filter',
  themen: 'Formular, Word, CSV', themen_kurz: 'Filter',
  beschreibung: 'Formular', beschreibung_kurz: 'Steckbrief, Word, CSV',
  situation: 'Formular, Steckbrief, Word', situation_kurz: 'CSV',
};
const place = (key) => (key.startsWith('abschnitt_') ? 'Überschrift im Formular' : PLACES[key]);

const copy = (value) => JSON.parse(JSON.stringify(value));

export function initTerms() {
  const dialog = $('#admin-terms');
  const body = $('#terms-body');
  const save = $('#btn-terms-save');
  let tabs = {};         // Reiter -> { saved, draft, revision, updatedAt, updatedBy }
  let current = NAMES;
  let request = 0;       // nur die jüngste Anfrage darf den Inhalt setzen

  const isDirty = (key) => Boolean(tabs[key]) && JSON.stringify(tabs[key].saved) !== JSON.stringify(tabs[key].draft);
  const leave = () => !Object.keys(tabs).some(isDirty) || confirm(t('Nicht gespeicherte Änderungen gehen verloren. Trotzdem schließen?'));

  function setMessage(text, error = false) {
    $('#terms-message').textContent = text;
    $('#terms-message').classList.toggle('error', error);
  }

  function setTab(key, data) {
    const { eintraege, ...state } = key === NAMES ? data.bezeichnungen : data.listen[key];
    tabs[key] = { ...state, saved: eintraege, draft: copy(eintraege) };
  }

  // ---------- Zeichnen ----------
  function drawTabs() {
    $('#terms-tabs').replaceChildren(...Object.entries(TABS).map(([key, label]) => el('button', {
      type: 'button', 'aria-pressed': String(key === current), onclick: () => { current = key; setMessage(''); draw(); },
    }, t(label), isDirty(key) && el('span', { title: t('Nicht gespeichert'), text: ' •' }))));
    save.disabled = !isDirty(current);
  }

  const input = (entry, lang, label, placeholder = '') => el('input', {
    type: 'text', maxlength: MAX_NAME, 'aria-label': `${label}, ${t(lang === 'de' ? 'Deutsch' : 'Englisch')}`, placeholder, value: entry[lang],
    oninput: (e) => { entry[lang] = e.target.value; setMessage(''); drawTabs(); },
  });

  const table = (heads, rows) => el('table', { class: 'admin-table terms-table' },
    el('thead', {}, el('tr', {}, heads.map((head) => el('th', { scope: 'col', text: head && t(head) })))),
    el('tbody', {}, rows));

  const nameRow = ([key, entry]) => el('tr', { class: key.startsWith('abschnitt_') ? 'terms-section' : null },
    el('td', {}, entry.standard.de, place(key) && el('small', { text: t(place(key)) })),
    el('td', {}, input(entry, 'de', entry.standard.de, entry.standard.de)),
    el('td', {}, input(entry, 'en', entry.standard.de, entry.standard.en)));

  function move(index, by) {
    const list = tabs[current].draft;
    list.splice(index + by, 0, ...list.splice(index, 1));
    draw();
    const row = body.querySelectorAll('tbody tr')[index + by];
    (row.querySelector(by < 0 ? '.up:enabled' : '.down:enabled') || row.querySelector('.up:enabled, .down:enabled')).focus();
  }

  function listRow(entry, index, list) {
    const label = entry.de || t('Neuer Eintrag');
    const icon = (cls, text, title, disabled, onclick) => el('button', { type: 'button', class: `icon ${cls}`, title: t(title), 'aria-label': `${t(title)}: ${label}`, disabled, onclick }, text);
    const fixed = entry.ausgeliefert || entry.anzahl > 0;
    return el('tr', {},
      el('td', {}, input(entry, 'de', label)),
      el('td', {}, input(entry, 'en', label, t('wie Deutsch'))),
      current === 'klassifizierung' && el('td', { text: t(entry.imLebenslauf ? 'sichtbar' : 'ausgeblendet') }),
      el('td', { class: 'terms-number', text: entry.anzahl }),
      el('td', {}, el('input', {
        type: 'checkbox', checked: entry.aktiv, disabled: entry.standard, 'aria-label': `${t('Zur Wahl')}: ${label}`,
        title: entry.standard ? t('Gilt, wenn nichts angegeben ist, und lässt sich nicht ausblenden.') : null,
        onchange: (e) => { entry.aktiv = e.target.checked; setMessage(''); drawTabs(); },
      })),
      el('td', { class: 'terms-actions' },
        icon('up', '↑', 'Nach oben', index === 0, () => move(index, -1)),
        icon('down', '↓', 'Nach unten', index === list.length - 1, () => move(index, 1)),
        icon('danger', '✕', fixed ? 'Lässt sich nur ausblenden' : 'Löschen', fixed, () => { list.splice(index, 1); draw(); })));
  }

  function add() {
    tabs[current].draft.push({ id: null, de: '', en: '', aktiv: true, anzahl: 0, ausgeliefert: false, standard: false, imLebenslauf: false });
    draw();
    [...body.querySelectorAll('tbody tr')].at(-1).querySelector('input').focus();
  }

  function draw() {
    drawTabs();
    const { draft, updatedAt, updatedBy } = tabs[current];
    const changed = updatedAt && `${t('Zuletzt geändert')}: ${new Date(updatedAt).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' })}, ${updatedBy}`;
    const content = current === NAMES
      ? [table(['Ursprünglich', 'Deutsch', 'Englisch'], Object.entries(draft).map(nameRow))]
      : [
        table(['Deutsch', 'Englisch', ...(current === 'klassifizierung' ? ['Auftraggeber im Lebenslauf'] : []), 'Referenzen', 'Zur Wahl', ''], draft.map(listRow)),
        el('button', { type: 'button', class: 'add', onclick: add }, t('+ Eintrag hinzufügen')),
      ];
    body.replaceChildren(...[el('p', { class: 'admin-note', text: t(HINTS[current]) }), ...content, changed && el('p', { class: 'admin-note terms-changed', text: changed })].filter(Boolean));
  }

  // ---------- Laden und Speichern ----------
  async function load() {
    const mine = ++request;
    tabs = {};
    save.disabled = true;
    setMessage('');
    $('#terms-tabs').replaceChildren();
    body.replaceChildren(el('p', { class: 'admin-note', text: t('Lade …') }));
    try {
      const data = await api('/admin/begriffe');
      if (mine !== request) return;
      Object.keys(TABS).forEach((key) => setTab(key, data));
      draw();
    } catch (err) {
      if (mine === request) body.replaceChildren(el('p', { class: 'admin-note', role: 'alert', text: `${t('Konnte nicht geladen werden')}: ${err.message}` }));
    }
  }

  function payload({ draft, revision }) {
    const names = ({ de, en }) => ({ de, en });
    const eintraege = current === NAMES
      ? Object.fromEntries(Object.entries(draft).map(([key, entry]) => [key, names(entry)]))
      : draft.map((entry) => ({ id: entry.id, aktiv: entry.aktiv, ...names(entry) }));
    return { revision, eintraege };
  }

  async function store() {
    const key = current;
    save.disabled = true;
    setMessage(t('Speichere …'));
    body.inert = $('#terms-tabs').inert = true;
    try {
      setTab(key, await api(`/admin/begriffe/${key}`, { method: 'PUT', body: JSON.stringify(payload(tabs[key])) }));
      draw();
      setMessage(t('Gespeichert'));
      document.dispatchEvent(new Event('begriffe:change'));   // Fenster „Projektreferenzen“
    } catch (err) {
      drawTabs();
      // Die Meldungen des Dienstes stehen auf Englisch in hornet/lang-en.js
      setMessage(Lang.t(err.detail) || t('Speichern nicht möglich. Semikolon und geschweifte Klammern sind nicht erlaubt, ein Name hat höchstens 80 Zeichen.'), true);
      if (err.status === 409) $('#terms-message').append(' ', el('button', { type: 'button', class: 'link', onclick: load }, t('Neu laden')));
    } finally {
      body.inert = $('#terms-tabs').inert = false;
    }
  }

  const close = () => { if (leave()) dialog.close(); };
  $('#btn-terms').addEventListener('click', () => { dialog.showModal(); load(); });
  $('#btn-terms-close').addEventListener('click', close);
  save.addEventListener('click', store);
  dialog.addEventListener('click', (e) => { if (e.target === dialog) close(); });
  dialog.addEventListener('cancel', (e) => { if (!leave()) e.preventDefault(); });
  dialog.addEventListener('close', () => { request++; tabs = {}; });
}
