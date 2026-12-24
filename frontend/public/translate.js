// Ganzes Profil übersetzen: Der Knopf über dem Formular füllt die oben rechts gewählte
// Fassung mit einem ersten Vorschlag aus der anderen. Gespeichert wird nichts von selbst.
import { $, el } from './dom.js';
import { getLang, otherLang, t } from './i18n.js';
import { copyShared, hasOwnContent, isLinked, normalize, serialize } from './profile.js';
import { translateProfile } from './translate-texts.js';

let app;
let run = null;       // laufende Übersetzung: { lang, controller, done, total }
let result = null;    // letzter Vorschlag: { lang, before, missing }
let error = null;     // { lang, message }

export const translating = () => !!run;

// ---------- Ablauf ----------

/** Was in der Zielfassung bleibt: Name, Foto und verknüpfte Projekte, die es nur dort gibt. */
function keepOwn(next, target) {
  copyShared(target, next);
  const ids = new Set(next.projects.filter(isLinked).map((it) => it.hornet.id));
  next.projects.push(...target.projects.filter((it) => isLinked(it) && !ids.has(it.hornet.id)));
  return next;
}

// Übersetzt wird aus der anderen Fassung. Ist sie leer, stehen die Angaben vermutlich in der falschen
const sourceLang = (lang) => (hasOwnContent(app.data()[otherLang(lang)]) ? otherLang(lang) : lang);

async function start() {
  if (run || app.blocked()) return;
  const lang = getLang();
  const controller = new AbortController();
  const current = { lang, controller, done: 0, total: 0 };
  run = current;
  error = null;
  result = null;
  app.changed();
  try {
    const next = normalize(serialize(app.data()[sourceLang(lang)]));
    const missing = await translateProfile(next, lang, controller.signal, (done, total) => {
      Object.assign(current, { done, total });
      drawTranslate();
    });
    if (run !== current) return;
    const before = app.data()[lang];
    run = null;
    result = { lang, before, missing };
    app.apply(lang, keepOwn(next, before));
  } catch (err) {
    if (run !== current) return;   // abgebrochen
    run = null;
    error = { lang, message: err.detail || 'Das Sprachmodell ist nicht erreichbar.' };
  }
  app.changed();
}

function cancel() {
  run.controller.abort();
  run = null;
  app.changed();
}

function discard() {
  const { lang, before } = result;
  result = null;
  // Name und Foto können inzwischen geändert worden sein
  app.apply(lang, copyShared(app.data()[lang], before));
  app.changed();
}

/** Andere Inhalte geladen (Version gewechselt, Import): der letzte Vorschlag gehört nicht mehr dazu. */
export function forgetTranslation() {
  result = null;
  error = null;
}

// ---------- Anzeige ----------

function content(lang) {
  if (run) {
    const progress = run.total ? ` ${run.done + 1} ${t('von')} ${run.total}` : '';
    return [
      el('span', {}, `${t('KI übersetzt das Profil …')}${progress}`),
      el('button', { type: 'button', class: 'link', onclick: cancel }, t('Abbrechen')),
    ];
  }
  const nodes = [
    el('button', { type: 'button', class: 'primary', onclick: start }, t('Profil auf Deutsch übersetzen')),
    el('span', {}, sourceLang(lang) === lang
      ? t('Übersetzt die Angaben in dieser Fassung. Für eine englische Fassung oben rechts EN wählen.')
      : t('Erstellt einen ersten Vorschlag aus der englischen Fassung.')),
  ];
  if (error?.lang === lang) nodes.push(el('p', { class: 'translate-error', text: t(error.message) }));
  if (result?.lang === lang) {
    nodes.push(el('p', { class: 'translate-done' },
      `${t('Erster Vorschlag eingefügt. Bitte prüfen und dann speichern.')} `,
      result.missing ? `${t('Nicht übersetzte Angaben')}: ${result.missing}. ` : null,
      el('button', { type: 'button', class: 'link', onclick: discard }, t('Vorschlag verwerfen'))));
  }
  return nodes;
}

let shown = '';
export function drawTranslate() {
  const lang = getLang();
  const box = $('#translate');
  // Was gerade ersetzt wird, solange nicht bearbeiten
  $('#form').inert = run?.lang === lang;
  const data = app.data();
  const nodes = run || hasOwnContent(data.de) || hasOwnContent(data.en) ? content(lang) : [];
  const signature = nodes.map((n) => n.outerHTML).join('');
  if (signature === shown) return;   // nichts neu aufbauen, Screenreader nicht stören
  shown = signature;
  const focused = box.contains(document.activeElement);
  box.replaceChildren(...nodes);
  box.hidden = !nodes.length;
  if (focused) box.querySelector('button')?.focus();
}

/**
 * @param {object} hooks
 *   data()                 beide Fassungen {de, en}
 *   blocked()              läuft gerade ein Import, Speichern oder Versionswechsel?
 *   apply(lang, profile)   Fassung ersetzen (ungespeichert) und anzeigen
 *   changed()              Übersetzung hat begonnen oder geendet: Bedienelemente neu zeichnen
 */
export function initTranslate(hooks) {
  app = hooks;
}
