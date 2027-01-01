// Auswahl des Abteilungskürzels im Formular: immer alle Kürzel, dazu „Anderes Kürzel …“ für ein neues.
// Der Wert steht im Textfeld #f_abteilung, es ist nur bei einem neuen Kürzel zu sehen.
import { $ } from '../dom.js';
import { esc } from '../html.js';

const field = () => $('#f_abteilung');
const choice = () => $('#abtWahl');
let kuerzel = [];

const isNew = () => !field().hidden;

/** Auswahl an das Textfeld anpassen. `neu`: das Textfeld zum Eintippen zeigen. */
export function drawAbteilung(neu = false) {
  const { value } = field();
  const names = value && !neu ? [...new Set([...kuerzel, value])].sort((a, b) => a.localeCompare(b, 'de')) : kuerzel;
  choice().innerHTML = `${value || neu ? '' : '<option value="">Bitte wählen</option>'}
    ${names.map((name) => `<option value="${esc(name)}" translate="no">${esc(name)}</option>`).join('')}
    <option value="" data-neu>Anderes Kürzel …</option>`;
  if (neu) choice().selectedIndex = choice().options.length - 1;
  else choice().value = value;
  field().hidden = !neu;
}

/** Kürzel, die zur Wahl stehen. Eine begonnene Eingabe bleibt. */
export function setKuerzel(names) {
  kuerzel = names;
  drawAbteilung(isNew());
}

export function initAbteilung() {
  choice().addEventListener('change', () => {
    const neu = 'neu' in choice().selectedOptions[0].dataset;
    field().value = neu ? '' : choice().value;
    drawAbteilung(neu);
    if (neu) field().focus();
  });
}
