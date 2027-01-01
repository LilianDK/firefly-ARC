// Live-Korrekturvorschläge: Nach einer Tipp-Pause prüft das LLM die
// geänderten Zeilen bzw. Sätze. Vorschläge erscheinen unter dem Feld und ändern den
// Text erst nach einem Klick. Fällt das LLM aus, bleibt das Formular normal benutzbar.
import { api } from './api.js';
import { $, $$, el, fieldButton } from './dom.js';
import { getLang, t } from './i18n.js';
import { carryOver, inputSource, segments } from './proofread-text.js';
import { store } from './storage.js';

const TYPING_PAUSE = 1200;    // ms ohne Eingabe, bevor geprüft wird
const ERROR_PAUSE = 60_000;   // ms Ruhe nach einem Fehler

let enabled = true;
let pausedUntil = 0;
let timer;
let running = null;           // { key, controller }: es läuft immer nur eine Prüfung
let fields = [];              // Felder des aktuellen Formulars
const checked = new Map();    // Sprache + Text -> offene Vorschläge (Positionen im Text)
const dismissed = new Set();  // verworfene Vorschläge, bis die Seite neu geladen wird
const edited = new WeakMap(); // Profil-Objekt -> { Feldname: Zeitpunkt der letzten Eingabe }

const keyOf = (field, text) => `${field.lang}\n${text}`;
const editedAt = (field) => edited.get(field.owner)?.[field.key] || 0;

/** Offene Vorschläge eines Feldes: geprüfte Abschnitte aus dem Ergebnis, sonst mitgenommene. */
function openItems(field) {
  return segments(field.source.text()).flatMap((s) => {
    const known = checked.get(keyOf(field, s.text));
    if (known) return known.map((c) => ({ ...c, start: c.start + s.start, end: c.end + s.start }));
    return field.items.filter((c) => c.start >= s.start && c.end <= s.start + s.text.length);
  });
}

const dismissKey = (field, c) => `${field.lang}\n${c.original}\n${c.replacement}`;

/** Wort am Schreibende, das der Vorschlag nur vervollständigt: noch nicht anzeigen. */
function stillTyping(field, c) {
  const { input, source } = field;
  if (document.activeElement !== input || source.caret() !== c.end || c.end !== source.text().length) return false;
  return c.replacement.split(/\s+/).pop().startsWith(c.original.split(/\s+/).pop());
}

function render(field) {
  field.items = enabled ? openItems(field) : [];
  const visible = field.items.filter((c) => !dismissed.has(dismissKey(field, c)) && !stillTyping(field, c));
  field.visible = visible;
  const signature = JSON.stringify(visible.map((c) => [c.original, c.replacement]));
  if (signature === field.signature) return;   // nichts neu aufbauen, Screenreader nicht stören
  field.signature = signature;
  field.list.hidden = !visible.length;
  const nodes = visible.map((c, i) => suggestion(field, c, i));
  if (visible.length > 1) nodes.push(fieldButton('link', t('Alle übernehmen'), () => apply(field, field.visible)));
  field.list.replaceChildren(...nodes);
}

function suggestion(field, c, i) {
  // Positionen verschieben sich beim Tippen: immer den aktuellen Stand verwenden
  const accept = fieldButton('proof-apply', [el('del', { text: c.original }), ' → ', el('ins', { text: c.replacement })],
    () => apply(field, [field.visible[i]]),
    { title: t('Übernehmen'), 'aria-label': `${t('Vorschlag')}: ${c.original} → ${c.replacement}. ${t('Übernehmen')}` });
  const reject = fieldButton('proof-dismiss', '✕', () => {
    dismissed.add(dismissKey(field, c));
    render(field);
  }, { title: t('Verwerfen'), 'aria-label': `${t('Verwerfen')}: ${c.original} → ${c.replacement}` });
  return el('span', { class: 'proof-item' }, accept, reject);
}

function apply(field, items) {
  // von hinten nach vorn, damit die Positionen davor gültig bleiben
  for (const c of [...items].reverse()) replace(field, c);
}

function replace(field, c) {
  const before = field.source.text();
  if (before.slice(c.start, c.end) !== c.original) return;
  const delta = c.replacement.length - c.original.length;
  // Der korrigierte Abschnitt gilt als geprüft, seine übrigen Vorschläge bleiben stehen
  const s = segments(before).find((x) => c.start >= x.start && c.end <= x.start + x.text.length);
  const known = s && checked.get(keyOf(field, s.text));
  if (known) {
    const from = c.start - s.start;
    const to = c.end - s.start;
    const text = s.text.slice(0, from) + c.replacement + s.text.slice(to);
    checked.set(keyOf(field, text), known.filter((x) => x.end <= from || x.start >= to)
      .map((x) => (x.start >= to ? { ...x, start: x.start + delta, end: x.end + delta } : x)));
  }
  field.source.replace(c.start, c.end, c.replacement);
}

// ---------- Prüfen ----------

function schedule() {
  clearTimeout(timer);
  timer = setTimeout(pump, TYPING_PAUSE);
}

/** Noch ungeprüfte Abschnitte, zuletzt bearbeitetes Feld und Abschnitt am Cursor zuerst. */
function waiting() {
  return fields.filter(editedAt).sort((a, b) => editedAt(b) - editedAt(a)).flatMap((field) => {
    const caret = field.source.caret();
    const atCaret = (s) => caret >= s.start && caret <= s.start + s.text.length + 1;
    return segments(field.source.text())
      .map((s) => ({ field, text: s.text, key: keyOf(field, s.text), first: atCaret(s) }))
      .filter((s) => !checked.has(s.key))
      .sort((a, b) => b.first - a.first);
  });
}

function showRunning() {
  for (const field of fields) {
    const busy = running && editedAt(field) && segments(field.source.text()).some((s) => keyOf(field, s.text) === running.key);
    field.state.textContent = busy ? t('KI prüft …') : '';
  }
}

function setStatus(message) {
  const text = message
    ? `${t(message)} ${t('Zurzeit keine Vorschläge, ein neuer Versuch folgt beim Weiterschreiben.')}` : '';
  $$('.proof-status').forEach((n) => { n.textContent = text; });
}

async function pump() {
  fields = fields.filter((f) => f.input.isConnected);
  if (!enabled || Date.now() < pausedUntil) return;
  const queue = waiting();
  if (running) {
    if (queue.some((s) => s.key === running.key)) return;
    running.controller.abort();   // Text wurde inzwischen geändert
  }
  const next = queue[0];
  if (!next) {
    running = null;
    showRunning();
    return;
  }
  const run = { key: next.key, controller: new AbortController() };
  running = run;
  showRunning();
  try {
    const { corrections } = await api('/proofread', {
      method: 'POST',
      body: JSON.stringify({ lang: next.field.lang, text: next.text }),
      signal: run.controller.signal,
    });
    checked.set(run.key, corrections);
    if (running === run) setStatus('');
  } catch (err) {
    if (running !== run) return;  // abgebrochen, die nächste Prüfung läuft schon
    pausedUntil = Date.now() + ERROR_PAUSE;
    // ohne detail kam die Antwort nicht von firefly, sondern von der Route davor oder gar nicht
    setStatus(err.detail || 'firefly ist gerade nicht erreichbar.');
  }
  if (running !== run) return;
  running = null;
  showRunning();
  fields.forEach(render);
  pump();
}

// ---------- Anbindung ans Formular ----------

/**
 * @param {object} def  input: Eingabefeld, state/list: Anzeige-Elemente,
 *                      owner/key: Profil-Objekt und Feldname (überleben einen Neuaufbau),
 *                      source: Textzugriff, falls der Text nicht nur im Eingabefeld steht,
 *                      lang: Sprache des Textes, sonst die gewählte Eingabesprache
 * @returns {{reset: (lang?: string) => void}}  reset: Das Feld zeigt jetzt einen anderen Text, auf Wunsch in anderer Sprache, bisherige Vorschläge gelten nicht mehr
 */
export function attachProofread(def) {
  const source = def.source || inputSource(def.input);
  const field = { ...def, source, lang: def.lang || getLang(), items: [], visible: [], signature: '[]', value: source.text() };
  fields.push(field);
  source.onChange(() => {
    const value = source.text();
    field.items = carryOver(field.items, field.value, value);
    field.value = value;
    edited.set(field.owner, { ...edited.get(field.owner), [field.key]: Date.now() });
    render(field);
    showRunning();
    schedule();
  });
  field.input.addEventListener('blur', () => render(field));
  if (editedAt(field)) {   // Formular wurde neu aufgebaut
    render(field);
    schedule();
  }
  return {
    reset(lang = field.lang) {
      field.lang = lang;
      field.items = [];
      field.value = source.text();
      edited.set(field.owner, { ...edited.get(field.owner), [field.key]: 0 });
      render(field);
      showRunning();
    },
  };
}

export function initProofread() {
  const toggle = $('#proof-on');
  enabled = store('firefly-proofread') !== 'off';
  toggle.checked = enabled;
  toggle.addEventListener('change', () => {
    enabled = toggle.checked;
    store('firefly-proofread', enabled ? 'on' : 'off');
    pausedUntil = 0;
    setStatus('');
    if (!enabled) {
      const run = running;
      running = null;
      run?.controller.abort();
      showRunning();
    }
    fields.forEach(render);
    pump();
  });
}
