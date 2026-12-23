// Ganzes Profil übersetzen: Der Knopf über dem Formular füllt die oben rechts gewählte
// Fassung mit einem ersten Vorschlag aus der anderen. Gespeichert wird nichts von selbst.
import { api } from './api.js';
import { $, el } from './dom.js';
import { isLinked } from './hornet.js';
import { getLang, otherLang, t } from './i18n.js';
import { SHARED_PERSONAL, hasOwnContent, normalize, serialize } from './profile.js';
import { SECTIONS, STAR_FIELDS } from './schema.js';

const BATCH_CHARS = 6000;   // längere Abschnitte auf mehrere Anfragen verteilen
const BATCH_TEXTS = 40;

let app;
let run = null;       // laufende Übersetzung: { lang, controller, done, total }
let result = null;    // letzter Vorschlag: { lang, before, missing }
let error = null;     // { lang, message }

export const translating = () => !!run;

// ---------- Texte sammeln ----------

const TRANSLATED_TYPES = ['text', 'textarea', 'tags'];

/** Alle zu übersetzenden Textstellen eines Objekts: { name, text, set(text) }. */
function spots(fields, obj) {
  return fields.filter((f) => TRANSLATED_TYPES.includes(f.type) && !f.shared && !f.properName).flatMap((f) => {
    const value = obj[f.key];
    if (Array.isArray(value)) return value.map((text, i) => ({ name: f.key, text, set: (v) => { value[i] = v; } }));
    return [{ name: f.key, text: value, set: (v) => { obj[f.key] = v; } }];
  }).filter((s) => typeof s.text === 'string' && /\p{L}/u.test(s.text));
}

/** Verknüpftes Projekt: Titel und Angaben kommen aus hornet, zu übersetzen sind Titel im Lebenslauf und Eigenleistung. */
function linkedSpots(item, lang) {
  const title = item.cvTitle || item.title;
  // Nur wo es das Feld „Titel im Lebenslauf“ gibt, sonst gilt der Titel aus hornet
  const ownTitle = lang === 'en' || item.hornet.confidential;
  delete item.cvTitle;
  return [
    ...(ownTitle && title ? [{ name: 'title', text: title, set: (v) => { if (v !== item.title) item.cvTitle = v; } }] : []),
    ...spots(STAR_FIELDS, item.star || {}),
  ];
}

/** Je Eintrag eine Gruppe, damit das Modell den Zusammenhang kennt. */
function groups(profile, lang) {
  return SECTIONS.flatMap((s) => {
    const value = profile[s.id];
    if (s.kind === 'list') return value.map((item) => (isLinked(item) ? linkedSpots(item, lang) : spots(s.fields, item)));
    const nested = (s.sublists || []).flatMap((sub) => value[sub.key].flatMap((item) => spots(sub.fields, item)));
    return [[...spots(s.fields, value), ...nested]];
  }).flatMap(split);
}

function split(group) {
  const out = [];
  let size = 0;
  for (const s of group) {
    if (!out.length || size + s.text.length > BATCH_CHARS || out.at(-1).length === BATCH_TEXTS) {
      out.push([]);
      size = 0;
    }
    out.at(-1).push(s);
    size += s.text.length;
  }
  return out;
}

// ---------- Übersetzen ----------

/** Übersetzt die Textstellen in `profile` direkt. Gibt zurück, wie viele unverändert blieben. */
async function translateProfile(profile, lang, signal, onProgress) {
  const batches = groups(profile, lang);
  let missing = 0;
  let done = 0;
  let unreadable = null;
  for (const [i, batch] of batches.entries()) {
    onProgress(i, batches.length);
    const names = batch.map((s, n) => `${s.name}_${n + 1}`);
    let texts = {};
    try {
      const body = JSON.stringify({ lang, texts: Object.fromEntries(batch.map((s, n) => [names[n], s.text])) });
      ({ texts } = await api('/translate', { method: 'POST', body, signal }));
    } catch (err) {
      // Unbrauchbare Antwort zu einem Abschnitt: die übrigen trotzdem übersetzen
      if (err.status !== 502) throw err;
      unreadable = err;
    }
    batch.forEach((s, n) => {
      if (!texts[names[n]]) {
        missing++;
        return;
      }
      s.set(texts[names[n]]);
      done++;
    });
  }
  if (!done && unreadable) throw unreadable;
  return missing;
}

/** Was in der Zielfassung bleibt: Name, Foto und verknüpfte Projekte, die es nur dort gibt. */
function keepOwn(next, target) {
  for (const key of SHARED_PERSONAL) {
    if (target.personal[key] === undefined) delete next.personal[key];
    else next.personal[key] = target.personal[key];
  }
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
  const { personal } = app.data()[lang];
  for (const key of SHARED_PERSONAL) {
    if (personal[key] === undefined) delete before.personal[key];
    else before.personal[key] = personal[key];
  }
  app.apply(lang, before);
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
