/* Korrekturvorschläge beim Tippen: dieselbe Prüfung wie im Profil (../proofread.js), hier immer auf Deutsch. */
import { attachProofread } from "../proofread.js";
import { el } from "../dom.js";
import { api } from "./api.js";

const attached = [];

/** Zeigt im Formular einen Hinweis, wenn Text-Extraktor oder Sprachmodell fehlen. */
export async function llmCheck(hintEl) {
  hintEl.hidden = true;
  try {
    const s = await api.status();
    if (s.ok) return;
    const reasons = [!s.extractor && "Der Text-Extraktor ist nicht erreichbar.", !s.llm.ok && s.llm.message].filter(Boolean);
    hintEl.textContent = `Dokument-Auslesen${s.llm.ok ? "" : ", Korrektur- und Formulierungsvorschläge"} zurzeit nicht möglich: ${reasons.join(" ")}`;
    hintEl.hidden = false;
  } catch { /* ohne Auskunft kein Hinweis */ }
}

/** Schaltet die Korrekturvorschläge für die angegebenen Eingabefelder ein. */
export function initKorrektur(inputs) {
  const owner = {};
  for (const input of inputs) {
    input.setAttribute("spellcheck", "false");
    const state = el("span", { class: "proof-state" });
    const list = el("div", { class: "proof-list", hidden: true });
    input.after(list, state);
    attached.push(attachProofread({ input, state, list, owner, key: input.id, lang: "de" }));
  }
}

/** Nach dem Öffnen des Formulars: Vorschläge der vorigen Referenz verwerfen. */
export const resetKorrektur = () => attached.forEach(field => field.reset());
