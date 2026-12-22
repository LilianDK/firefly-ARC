// Einzelne Eingabefelder des Formulars, beschrieben in schema.js.
import { CEFR, CEFR_LABELS } from './schema.js';
import { el } from './dom.js';
import { t } from './i18n.js';
import { renderPhoto } from './photo.js';
import { attachProofread } from './proofread.js';
import { renderTags } from './tags.js';
import { renderTranslate } from './translate.js';

let uid = 0;
const nextId = () => `f${++uid}`;

/**
 * Felder eines Objekts als Raster.
 * @param {object[]} fields  Beschreibung aus schema.js
 * @param {object} obj       Objekt mit den Werten; wird direkt verändert
 * @param {object} ctx       onChange(), onShared(key, value)
 */
export function renderFields(fields, obj, ctx) {
  const grid = el('div', { class: 'grid' });
  const inputsByKey = {};
  for (const f of fields) {
    const node = renderField(f, obj, ctx, inputsByKey);
    grid.append(node);
  }
  // "Aktuell" deaktiviert das "Bis"-Feld
  for (const f of fields) {
    if (f.disabledBy && inputsByKey[f.key]) inputsByKey[f.key].disabled = !!obj[f.disabledBy];
  }
  return grid;
}

function renderField(f, obj, ctx, inputsByKey) {
  const id = nextId();
  const cls = ['field', f.half && 'half', f.fifth && 'fifth', `type-${f.type}`].filter(Boolean).join(' ');
  const set = (v) => {
    if (v === '' || v === false || (Array.isArray(v) && !v.length)) delete obj[f.key];
    else obj[f.key] = v;
    if (f.shared) ctx.onShared?.(f.key, obj[f.key]);
    ctx.onChange();
  };
  const label = el('label', { for: id, title: t(f.label) }, t(f.short || f.label), f.required ? el('span', { class: 'req', text: ' *' }) : null);
  let control;
  let source;   // Textzugriff für die Korrekturvorschläge, nur bei Tags nötig

  switch (f.type) {
    case 'textarea':
      control = el('textarea', { id, rows: f.rows || 3, placeholder: t(f.placeholder), oninput: (e) => set(e.target.value) });
      control.value = obj[f.key] || '';
      break;
    case 'select':
    case 'cefr': {
      const opts = f.type === 'cefr' ? CEFR.map((c) => [c, c || '–']) : f.options;
      control = el('select', { id, onchange: (e) => set(e.target.value) },
        opts.map(([v, l]) => el('option', { value: v, title: t(CEFR_LABELS[v]) }, t(l))));
      control.value = obj[f.key] || '';
      break;
    }
    case 'combo': {
      const listId = `${id}-list`;
      control = el('span', { class: 'combo' },
        el('input', { id, type: 'text', list: listId, placeholder: t(f.placeholder), autocomplete: 'off', oninput: (e) => set(e.target.value.trim() ? e.target.value : '') }),
        el('datalist', { id: listId }, f.options.filter(Boolean).map((o) => el('option', { value: o }))),
      );
      control.querySelector('input').value = obj[f.key] || '';
      break;
    }
    case 'checkbox': {
      const input = el('input', {
        id, type: 'checkbox',
        onchange: (e) => {
          set(e.target.checked);
          for (const inp of Object.values(inputsByKey)) {
            if (inp._def?.disabledBy === f.key) inp.disabled = e.target.checked;
          }
        },
      });
      input.checked = !!obj[f.key];
      return el('div', { class: `${cls} check` }, el('label', { class: 'checkbox' }, input, ' ', t(f.label)));
    }
    case 'tags':
      ({ box: control, source } = renderTags(id, f, obj, set));
      break;
    case 'photo':
      return renderPhoto(cls, f, obj, set);
    default:
      control = el('input', { id, type: f.type, placeholder: t(f.placeholder), oninput: (e) => set(e.target.value) });
      control.value = obj[f.key] || '';
  }
  const input = control.matches?.('input,select,textarea') ? control : control.querySelector?.('input,select,textarea');
  if (input) {
    input._def = f;
    inputsByKey[f.key] = input;
  }
  // Übersetzung wie die Korrekturvorschläge, aber nicht für Schlagwörter: dort steht der Text nicht im Eingabefeld
  const translatable = f.type === 'textarea' || (f.proof && f.type !== 'tags');
  const hint = [
    translatable ? renderTranslate({ input, owner: obj, key: f.key }) : null,
    f.hint ? el('small', { class: 'hint', text: t(f.hint) }) : null,
  ];
  if (f.type === 'textarea' || f.proof) {
    // Live-Korrekturvorschläge: Zustand neben der Beschriftung, Vorschläge unter dem Feld
    const state = el('span', { class: 'proof-state' });
    const list = el('div', { class: 'proof-list', 'aria-live': 'polite', hidden: true });
    attachProofread({ input, source, state, list, owner: obj, key: f.key });
    return el('div', { class: cls }, el('div', { class: 'field-head' }, label, state), control, list, hint);
  }
  return el('div', { class: cls }, label, control, hint);
}
