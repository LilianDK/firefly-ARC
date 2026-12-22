// Übersetzung anbieten, wenn der Text eines Feldes nicht zur Fassung passt: englischer
// Text in der deutschen Fassung und umgekehrt. Ersetzt wird erst nach einem Klick.
import { el } from './dom.js';
import { getLang, t } from './i18n.js';

const MAX_CHARS = 6000;   // wie im Profil-Service

const $ = (s) => document.querySelector(s);

let api;
let enabled = true;
const draws = new WeakMap();   // Zeile unter dem Feld -> ihre draw-Funktion
const states = new WeakMap();  // Profil-Objekt -> { Feldname: Zustand } (überlebt einen Neuaufbau)

// ---------- Sprache erkennen ----------

// Häufige Wörter, die es nur in einer der beiden Sprachen gibt (also nicht „in“, „was“, „die“ …)
const words = (list) => new Set(list.split(' '));
const WORDS = {
  de: words('und oder der das den dem des ein eine einen einem einer eines ich mich mir mein meine meinem meiner wir uns unser unsere '
    + 'mit für von vom zu zum zur auf aus bei beim nach über unter durch als auch nicht nur sowie im am ist sind waren wurde wurden '
    + 'habe haben hatte werden wird kann sehr mehr seit bis zwischen dabei leitung entwicklung verantwortlich erfahrung erstellung '
    + 'einführung betreuung planung durchführung umsetzung beratung zusammenarbeit aufbau abteilung kunden mitarbeiter projekte'),
  en: words('the and or of a to for with from by on at as is are were been have has had my me we our us you your they their this that '
    + 'these those which who it its be not only also using within across between through into during while over i '
    + 'managed developed led built created designed worked working implemented improved supported responsible including '
    + 'managing developing leading building creating designing experience development management years customers projects'),
};
const GERMAN_FORM = /[äöüß]|.{4}(ung|ungen|keit|heit|schaft|entwickler|entwicklerin|leiter|leiterin|berater|beraterin)$/;

/** Ist der Text überwiegend in der anderen Sprache geschrieben? Im Zweifel nein. */
export function isForeign(text, lang) {
  const score = { de: 0, en: 0 };
  for (const word of new Set(text.toLowerCase().match(/\p{L}+/gu))) {
    if (WORDS.en.has(word)) score.en++;
    else if (WORDS.de.has(word)) score.de++;
    // Zusammengesetzte deutsche Wörter stehen oft allein („Softwareentwicklung“)
    else if (GERMAN_FORM.test(word)) score.de += /[äöüß]/.test(word) ? 1 : 2;
  }
  const other = lang === 'de' ? 'en' : 'de';
  // Ab zwei Treffern: „Master of Science“ oder „Head of Marketing“ sind auch im Deutschen üblich
  return score[other] >= 2 && score[other] > 2 * score[lang];
}

export const offersTranslation = (text, lang) => enabled && isForeign(text, lang);

// ---------- Anzeige und Ablauf je Feld ----------

function setText(input, text, keepUndo) {
  if (keepUndo) {
    input.focus();
    input.select();
    // execCommand erhält Strg+Z und löst selbst „input“ aus
    if (document.execCommand('insertText', false, text)) return;
  }
  input.value = text;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

/**
 * Zeile unter dem Feld: anbieten, läuft, übersetzt oder Fehler.
 * @param {object} def  input: Eingabefeld, owner/key: Profil-Objekt und Feldname
 */
export function renderTranslate({ input, owner, key }) {
  const lang = getLang();
  const box = el('div', { class: 'translate', 'aria-live': 'polite', hidden: true });
  const all = states.get(owner) || {};
  states.set(owner, all);
  const state = all[key] ||= {};   // run: laufende Anfrage, done: { original, text }, error: { text, message }

  const button = (text, onclick, cls) => {
    const b = el('button', { type: 'button', class: cls, onclick }, text);
    b.addEventListener('mousedown', (e) => e.preventDefault());   // Fokus im Feld lassen
    return b;
  };

  // Das Feld kann während der Anfrage neu aufgebaut werden: immer das aktuelle ändern
  const replace = (text) => setText(input, text, document.activeElement === input || box.contains(document.activeElement));

  const cancel = () => {
    state.run?.abort();
    state.run = null;
    state.draw();
  };

  const start = async () => {
    const original = input.value;
    state.error = null;
    if (original.length > MAX_CHARS) {
      state.error = { text: original, message: `Der Text ist zum Übersetzen zu lang (höchstens ${MAX_CHARS} Zeichen).` };
      state.draw();
      return;
    }
    const run = new AbortController();
    state.run = run;
    state.draw();
    try {
      const { text } = await api('/translate', { method: 'POST', body: JSON.stringify({ lang, text: original }), signal: run.signal });
      if (state.run !== run) return;
      state.run = null;
      // Fassung gewechselt oder Eintrag entfernt: nichts im Verborgenen ändern
      if (state.connected()) {
        state.done = { original, text: state.fit(text) };
        state.replace(state.done.text);
      }
    } catch (err) {
      if (state.run !== run) return;   // abgebrochen
      state.run = null;
      state.error = { text: original, message: err.detail || 'Das Sprachmodell ist nicht erreichbar.' };
    }
    state.draw();
  };

  const restore = () => {
    const { original } = state.done;
    state.done = null;
    replace(original);
    state.draw();
  };

  const content = () => {
    const value = input.value;
    if (state.run) return [t('KI übersetzt …'), button(t('Abbrechen'), cancel, 'link')];
    if (state.done?.text === value) return [t('Übersetzt, bitte prüfen.'), button(t('Original wiederherstellen'), restore, 'link')];
    if (!offersTranslation(value, lang)) return [];
    return [button(t('Auf Deutsch übersetzen'), start), state.error?.text === value ? t(state.error.message) : null];
  };

  let shown = '';
  const draw = () => {
    const nodes = content().filter(Boolean);
    const signature = nodes.map((n) => n.textContent ?? n).join('\n');
    if (signature === shown) return;   // nichts neu aufbauen, Screenreader nicht stören
    shown = signature;
    const focused = box.contains(document.activeElement);
    box.replaceChildren(...nodes);
    box.hidden = !nodes.length;
    if (focused) (box.querySelector('button') || input).focus();
  };

  Object.assign(state, {
    draw,
    replace,
    connected: () => input.isConnected,
    // so, wie das Eingabefeld den Text wiedergibt
    fit: (text) => (input.tagName === 'TEXTAREA' ? text.replace(/\r\n?/g, '\n') : text.replace(/\s*[\r\n]+\s*/g, ' ')),
  });
  input.addEventListener('input', () => {
    if (state.run) cancel();   // Text geändert: die Übersetzung passt nicht mehr
    else draw();
  });
  draws.set(box, draw);
  draw();
  return box;
}

export function initTranslate(apiFn, store) {
  api = apiFn;
  const toggle = $('#translate-on');
  enabled = store('firefly-translate') !== 'off';
  toggle.checked = enabled;
  toggle.addEventListener('change', () => {
    enabled = toggle.checked;
    store('firefly-translate', enabled ? 'on' : 'off');
    document.querySelectorAll('.translate').forEach((box) => draws.get(box)());
  });
}
