// Korrekturvorschläge beim Tippen: dieselbe Prüfung wie im Profil (../proofread.js), hier in der Sprache des Formulars.
import { $, el } from '../dom.js';
import { attachProofread } from '../proofread.js';
import { api } from './api.js';
import { state as view } from './zustand.js';

const attached = [];

/** Zeigt im Formular einen Hinweis, wenn Text-Extraktor oder Sprachmodell fehlen. */
export async function showLlmHint() {
  const hint = $('#llmHint');
  hint.hidden = true;
  const status = await api.status().catch(() => null);
  if (!status || status.ok) return;   // ohne Auskunft kein Hinweis
  const { extractor, llm } = status;
  const features = llm.ok ? 'Dokument-Auslesen' : 'Dokument-Auslesen, Korrektur- und Formulierungsvorschläge';
  const reasons = [!extractor && 'Der Text-Extraktor ist nicht erreichbar.', !llm.ok && llm.message].filter(Boolean);
  hint.textContent = `${features} zurzeit nicht möglich: ${reasons.join(' ')}`;
  hint.hidden = false;
}

/** Schaltet die Korrekturvorschläge für die angegebenen Eingabefelder ein. */
export function initKorrektur(inputs) {
  const owner = {};
  for (const input of inputs) {
    input.setAttribute('spellcheck', 'false');
    const state = el('span', { class: 'proof-state' });
    const list = el('div', { class: 'proof-list', hidden: true });
    input.after(list, state);
    attached.push(attachProofread({ input, state, list, owner, key: input.id, lang: view.formLanguage }));
  }
}

/** Nach dem Öffnen des Formulars: Vorschläge der vorigen Referenz verwerfen. */
export const resetKorrektur = () => attached.forEach((field) => field.reset(view.formLanguage));
