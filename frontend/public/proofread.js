// Live-Korrekturvorschläge: Nach einer Tipp-Pause prüft das LLM die
// geänderten Zeilen bzw. Sätze. Vorschläge erscheinen unter dem Feld und ändern den
// Text erst nach einem Klick. Fällt das LLM aus, bleibt das Formular normal benutzbar.
import { getLang, t } from './i18n.js';
import { offersTranslation } from './translate.js';

const TYPING_PAUSE = 1200;    // ms ohne Eingabe, bevor geprüft wird
const ERROR_PAUSE = 60_000;   // ms Ruhe nach einem Fehler
const MAX_CHARS = 2000;       // wie im Profil-Service
const MIN_SENTENCE = 80;      // kürzere Sätze zusammen prüfen (auch wegen „z. B. …“)

const $ = (s) => document.querySelector(s);

let api;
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

/**
 * Zugriff auf den Text eines normalen Eingabefelds. Felder, deren Text nicht (nur) im
 * Eingabefeld steht, z. B. Tags, liefern ein eigenes Objekt mit denselben Funktionen.
 */
export function inputSource(input) {
  return {
    text: () => input.value,
    caret: () => input.selectionStart,
    onChange: (fn) => input.addEventListener('input', fn),
    replace(start, end, replacement) {
      const delta = replacement.length - (end - start);
      const move = (pos) => (pos >= end ? pos + delta : Math.min(pos, start + replacement.length));
      const [selStart, selEnd] = [move(input.selectionStart), move(input.selectionEnd)];
      input.focus();
      input.setSelectionRange(start, end);
      // execCommand erhält Strg+Z und löst selbst „input“ aus; sonst direkt ersetzen
      if (!document.execCommand('insertText', false, replacement)) {
        input.setRangeText(replacement, start, end, 'end');
        input.dispatchEvent(new Event('input', { bubbles: true }));
      }
      input.setSelectionRange(selStart, selEnd);
    },
  };
}

/** Text in Prüfabschnitte teilen: Zeilen, lange Zeilen zusätzlich an Satzenden. */
export function segments(value) {
  const out = [];
  for (const { 0: line, index } of value.matchAll(/[^\n]+/g)) {
    const push = (from, to) => {
      const raw = line.slice(from, to);
      const text = raw.trim();
      if (text.length <= MAX_CHARS && /\p{L}{3}/u.test(text)) out.push({ start: index + from + raw.indexOf(text), text });
    };
    let from = 0;
    for (const m of line.matchAll(/[.!?]\s+(?=\p{Lu})/gu)) {
      if (m.index + 1 - from < MIN_SENTENCE) continue;
      push(from, m.index + 1);
      from = m.index + 1;
    }
    push(from, line.length);
  }
  return out;
}

/** Vorschläge nach einer Eingabe mitnehmen, soweit ihre Stelle unverändert blieb. */
export function carryOver(items, before, after) {
  const max = Math.min(before.length, after.length);
  let head = 0;
  while (head < max && before[head] === after[head]) head++;
  let tail = 0;
  while (tail < max - head && before[before.length - 1 - tail] === after[after.length - 1 - tail]) tail++;
  const shift = after.length - before.length;
  const isWord = (ch) => ch !== undefined && /\S/.test(ch);
  return items.flatMap((c) => {
    const moved = c.end <= head ? c : c.start >= before.length - tail ? { ...c, start: c.start + shift, end: c.end + shift } : null;
    // am Wort weitergeschrieben: der Vorschlag passt nicht mehr
    return moved && !isWord(after[moved.start - 1]) && !isWord(after[moved.end]) ? [moved] : [];
  });
}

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
  if (visible.length > 1) nodes.push(button('link', t('Alle übernehmen'), () => apply(field, field.visible)));
  field.list.replaceChildren(...nodes);
}

function button(cls, text, onclick) {
  const b = Object.assign(document.createElement('button'), { type: 'button', className: cls, textContent: text });
  // Fokus im Feld lassen, sonst springt auf dem Handy die Tastatur
  b.addEventListener('mousedown', (e) => e.preventDefault());
  b.addEventListener('click', onclick);
  return b;
}

function suggestion(field, c, i) {
  // Positionen verschieben sich beim Tippen: immer den aktuellen Stand verwenden
  const accept = button('proof-apply', '', () => apply(field, [field.visible[i]]));
  accept.title = t('Übernehmen');
  accept.setAttribute('aria-label', `${t('Vorschlag')}: ${c.original} → ${c.replacement}. ${t('Übernehmen')}`);
  const del = Object.assign(document.createElement('del'), { textContent: c.original });
  const ins = Object.assign(document.createElement('ins'), { textContent: c.replacement });
  accept.append(del, ' → ', ins);
  const reject = button('proof-dismiss', '✕', () => {
    dismissed.add(dismissKey(field, c));
    render(field);
  });
  reject.title = t('Verwerfen');
  reject.setAttribute('aria-label', `${t('Verwerfen')}: ${c.original} → ${c.replacement}`);
  const item = document.createElement('span');
  item.className = 'proof-item';
  item.append(accept, reject);
  return item;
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
  $('#proof-status').textContent = message
    ? `${t(message)} ${t('Zurzeit keine Vorschläge, ein neuer Versuch folgt beim Weiterschreiben.')}` : '';
}

async function pump() {
  fields = fields.filter((f) => f.input.isConnected);
  if (!enabled || Date.now() < pausedUntil) return;
  // Was zum Übersetzen angeboten wird, nicht als Text der falschen Sprache korrigieren
  const queue = waiting().filter((s) => !offersTranslation(s.text, s.field.lang));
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
    setStatus(err.detail || 'Das Sprachmodell ist nicht erreichbar.');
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
 *                      source: Textzugriff, falls der Text nicht nur im Eingabefeld steht
 */
export function attachProofread(def) {
  const source = def.source || inputSource(def.input);
  const field = { ...def, source, lang: getLang(), items: [], visible: [], signature: '[]', value: source.text() };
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
}

export function initProofread(apiFn, store) {
  api = apiFn;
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
