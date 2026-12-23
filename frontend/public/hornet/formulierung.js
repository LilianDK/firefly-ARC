/* Formulierungsvorschläge: Ein Feld grob ausfüllen, das Sprachmodell formuliert es in mehreren Fassungen aus.
   Der Text im Feld ändert sich erst mit „Übernehmen“. */
import { el, fieldButton } from "../dom.js";
import { inputSource } from "../proofread-text.js";
import { api } from "./api.js";

const resets = [];

/** Knopf und Vorschlagsliste für ein Textfeld. `feld` ist der Name im Backend (app/hornet/formulierung.py). */
export function initFormulierung(feld, input) {
  const label = document.querySelector(`label[for="${input.id}"]`);
  const button = fieldButton("wording-btn", "", () => (running ? reset() : ask()));
  const box = el("div", { class: "wording", "aria-live": "polite", hidden: true });
  const head = el("div", { class: "wording-head" });
  label.replaceWith(head);
  head.append(label, button);
  input.after(box);

  let running = null;   // AbortController der laufenden Anfrage
  let items = [];       // Vorschläge des Sprachmodells
  let asked = "";       // Text, zu dem sie gehören
  let own = null;       // eigener Text vor dem Übernehmen, für „Eigenen Text zurückholen“

  function showButton() {
    button.textContent = running ? "Abbrechen" : "✦ Besser formulieren";
    button.disabled = !running && !input.value.trim();
    button.title = button.disabled ? "Erst ein paar Stichworte eintragen" : "";
    button.setAttribute("aria-label", `${button.textContent.replace("✦ ", "")}: ${label.firstChild.textContent}`);
  }
  function show(...nodes) { box.replaceChildren(...nodes); box.hidden = !nodes.length; }
  const message = (text, cls = "") => show(el("p", { class: `wording-msg ${cls}`, text }));

  function reset() {
    running?.abort();
    running = null; items = []; own = null;
    show(); showButton();
  }

  async function ask() {
    const run = new AbortController();
    running = run; items = []; own = null; asked = input.value;
    showButton();
    message("Das Sprachmodell formuliert … das kann etwas dauern. Sie können solange weiterarbeiten.");
    try {
      const { vorschlaege } = await api.formulierungen(feld, asked, run.signal);
      if (running !== run) return;
      items = vorschlaege;
      running = null;
      render();
    } catch (err) {
      if (running !== run) return;   // abgebrochen
      running = null;
      message(err.detail || "Zurzeit sind keine Vorschläge möglich. Bitte später noch einmal versuchen.", "err");
    }
    showButton();
  }

  const isSuggestion = text => items.some(v => v.text === text);
  function put(text) {
    const source = inputSource(input);
    source.replace(0, input.value.length, text);
    render();
  }
  function accept(text) {
    if (!isSuggestion(input.value)) own = input.value;
    put(text);
  }

  function card(v) {
    const active = input.value === v.text;
    return el("div", { class: "wording-item" + (active ? " active" : "") },
      el("div", { class: "wording-item-head" },
        el("strong", { text: v.fassung }),
        fieldButton("btn", active ? "Übernommen" : "Übernehmen", () => accept(v.text), { disabled: active, "aria-label": `Fassung „${v.fassung}“ übernehmen` })),
      el("p", { text: v.text }),
      v.neueZahlen.length > 0 && el("p", { class: "wording-warn", text: `Bitte prüfen, nicht in Ihrem Text: ${v.neueZahlen.join(", ")}` }));
  }

  let shown = "";       // angezeigter Stand: beim Tippen nichts unnötig neu aufbauen, Screenreader nicht stören
  const isChanged = () => input.value !== asked && !isSuggestion(input.value);
  const signature = () => JSON.stringify([isChanged(), items.findIndex(v => v.text === input.value), own !== null && input.value !== own]);

  function render() {
    shown = signature();
    const changed = isChanged();
    show(
      el("p", { class: "wording-msg", text: changed
        ? "Sie haben den Text seit diesen Vorschlägen geändert. Übernehmen ersetzt das ganze Feld."
        : "Vorschläge des Sprachmodells, bitte inhaltlich prüfen:" }),
      ...items.map(card),
      el("div", { class: "wording-foot" },
        own !== null && input.value !== own && fieldButton("btn ghost", "Eigenen Text zurückholen", () => put(own)),
        fieldButton("btn ghost", "Vorschläge schließen", reset)));
  }

  input.addEventListener("input", () => { showButton(); if (items.length && signature() !== shown) render(); });
  resets.push(reset);
  showButton();
}

/** Das Formular zeigt eine andere Referenz oder wird geschlossen: Vorschläge verwerfen, Anfragen abbrechen. */
export const resetFormulierung = () => resets.forEach(reset => reset());
