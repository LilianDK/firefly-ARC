// Formulierungsvorschläge: Ein Feld grob ausfüllen, das Sprachmodell formuliert es in mehreren Fassungen aus.
// Der Text im Feld ändert sich erst mit „Übernehmen“.
import { $, el, fieldButton } from '../dom.js';
import { inputSource } from '../proofread-text.js';
import { api } from './api.js';
import { state } from './zustand.js';

const LABEL = 'Besser formulieren';
const WAITING = 'Das Sprachmodell formuliert … das kann etwas dauern. Sie können solange weiterarbeiten.';
const CHECK = 'Vorschläge des Sprachmodells, bitte inhaltlich prüfen:';
const CHANGED = 'Sie haben den Text seit diesen Vorschlägen geändert. Übernehmen ersetzt das ganze Feld.';
const FAILED = 'Zurzeit sind keine Vorschläge möglich. Bitte später noch einmal versuchen.';

const resets = [];

const message = (text, cls = '') => el('p', { class: `wording-msg ${cls}`.trim(), text });

function card({ fassung, text, neueZahlen }, active, onAccept) {
  const accept = fieldButton('btn', active ? 'Übernommen' : 'Übernehmen', onAccept,
    { disabled: active, 'aria-label': `Fassung „${fassung}“ übernehmen` });
  return el('div', { class: active ? 'wording-item active' : 'wording-item' },
    el('div', { class: 'wording-item-head' }, el('strong', { text: fassung }), accept),
    el('p', { text }),
    neueZahlen.length > 0
      && el('p', { class: 'wording-warn', text: `Bitte prüfen, nicht in Ihrem Text: ${neueZahlen.join(', ')}` }));
}

/** Knopf über und Vorschlagsliste unter einem Textfeld. `feld` ist der Name im Backend (app/hornet/formulierung.py). */
export function initFormulierung(feld, input) {
  const label = $(`label[for="${input.id}"]`);
  const button = fieldButton('wording-btn', '', () => (running ? reset() : ask()));
  const box = el('div', { class: 'wording', 'aria-live': 'polite', hidden: true });
  const head = el('div', { class: 'wording-head' });
  label.replaceWith(head);
  head.append(label, button);
  input.after(box);

  let running = null;   // AbortController der laufenden Anfrage
  let items = [];       // Vorschläge des Sprachmodells
  let asked = '';       // Text, zu dem sie gehören
  let own = null;       // eigener Text vor dem Übernehmen, für „Eigenen Text zurückholen“
  let shown = '';       // angezeigter Stand der Vorschläge

  const isSuggestion = (text) => items.some((item) => item.text === text);
  const isChanged = () => input.value !== asked && !isSuggestion(input.value);
  const canRestore = () => own !== null && input.value !== own;
  const signature = () => JSON.stringify([isChanged(), items.findIndex((item) => item.text === input.value), canRestore()]);

  // ---------- Anzeige ----------
  function drawButton() {
    const empty = !running && !input.value.trim();
    const text = running ? 'Abbrechen' : LABEL;
    button.textContent = running ? text : `✦ ${text}`;
    button.disabled = empty;
    button.title = empty ? 'Erst ein paar Stichworte eintragen' : '';
    button.setAttribute('aria-label', `${text}: ${label.firstChild.textContent}`);
  }

  function show(...nodes) {
    box.replaceChildren(...nodes);
    box.hidden = !nodes.length;
  }

  function drawItems() {
    shown = signature();
    show(
      message(isChanged() ? CHANGED : CHECK),
      ...items.map((item) => card(item, input.value === item.text, () => accept(item.text))),
      el('div', { class: 'wording-foot' },
        canRestore() && fieldButton('btn ghost', 'Eigenen Text zurückholen', () => replaceText(own)),
        fieldButton('btn ghost', 'Vorschläge schließen', reset)));
  }

  // ---------- Ablauf ----------
  function clear() {
    running = null;
    items = [];
    own = null;
  }

  function reset() {
    running?.abort();
    clear();
    show();
    drawButton();
  }

  async function ask() {
    const run = new AbortController();
    clear();
    running = run;
    asked = input.value;
    drawButton();
    show(message(WAITING));
    try {
      const { vorschlaege } = await api.formulierungen(feld, asked, state.formLanguage, run.signal);
      if (running !== run) return;   // abgebrochen
      items = vorschlaege;
      drawItems();
    } catch (err) {
      if (running !== run) return;
      show(message(err.detail || FAILED, 'err'));
    }
    running = null;
    drawButton();
  }

  function replaceText(text) {
    inputSource(input).replace(0, input.value.length, text);
    drawItems();
  }

  function accept(text) {
    if (!isSuggestion(input.value)) own = input.value;
    replaceText(text);
  }

  input.addEventListener('input', () => {
    drawButton();
    // Beim Tippen nichts unnötig neu aufbauen, Screenreader nicht stören
    if (items.length && signature() !== shown) drawItems();
  });
  resets.push(reset);
  drawButton();
}

/** Das Formular zeigt eine andere Referenz oder wird geschlossen: Vorschläge verwerfen, Anfragen abbrechen. */
export const resetFormulierung = () => resets.forEach((reset) => reset());
