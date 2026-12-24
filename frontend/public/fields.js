// Einzelne Eingabefelder des Formulars, beschrieben in schema.js.
import { CEFR, CEFR_LABELS } from './schema.js';
import { el } from './dom.js';
import { t } from './i18n.js';
import { renderPhoto } from './photo.js';
import { attachProofread } from './proofread.js';
import { renderTags } from './tags.js';

let uid = 0;
const nextId = () => `f${++uid}`;

/**
 * Felder eines Objekts als Raster.
 * @param {object[]} fields  Beschreibung aus schema.js
 * @param {object} obj       Objekt mit den Werten; wird direkt verändert
 * @param {object} ctx       onChange(), onShared(key, value)
 */
export function renderFields(fields, obj, ctx) {
  const inputs = {};   // Feldname -> Eingabeelement
  // „Aktuell“ deaktiviert das „Bis“-Feld
  const updateDisabled = () => {
    for (const f of fields) if (f.disabledBy) inputs[f.key].disabled = !!obj[f.disabledBy];
  };
  const grid = el('div', { class: 'grid' }, fields.map((f) => renderField(f, obj, ctx, inputs, updateDisabled)));
  updateDisabled();
  return grid;
}

// Bausteine je Feldtyp: (id, f, value, set) => Element, evtl. mit dem Eingabeelement darin
const withValue = (node, value) => {
  node.value = value || '';
  return node;
};

const select = (id, options, value, set) => withValue(
  el('select', { id, onchange: (e) => set(e.target.value) },
    options.map(([v, label]) => el('option', { value: v, title: t(CEFR_LABELS[v]) }, t(label)))), value);

const CONTROLS = {
  textarea: (id, f, value, set) => withValue(
    el('textarea', { id, rows: f.rows || 3, placeholder: t(f.placeholder), oninput: (e) => set(e.target.value) }), value),
  select: (id, f, value, set) => select(id, f.options, value, set),
  cefr: (id, f, value, set) => select(id, CEFR.map((c) => [c, c || '–']), value, set),
  combo: (id, f, value, set) => {
    const listId = `${id}-list`;
    return el('span', { class: 'combo' },
      withValue(el('input', {
        id, type: 'text', list: listId, placeholder: t(f.placeholder), autocomplete: 'off',
        oninput: (e) => set(e.target.value.trim() ? e.target.value : ''),
      }), value),
      el('datalist', { id: listId }, f.options.filter(Boolean).map((o) => el('option', { value: o }))));
  },
};
const plainInput = (id, f, value, set) => withValue(
  el('input', { id, type: f.type, placeholder: t(f.placeholder), oninput: (e) => set(e.target.value) }), value);

function renderField(f, obj, ctx, inputs, updateDisabled) {
  const id = nextId();
  const cls = ['field', f.half && 'half', f.fifth && 'fifth', `type-${f.type}`].filter(Boolean).join(' ');
  const set = (v) => {
    if (v === '' || v === false || (Array.isArray(v) && !v.length)) delete obj[f.key];
    else obj[f.key] = v;
    if (f.shared) ctx.onShared?.(f.key, obj[f.key]);
    ctx.onChange();
  };
  if (f.type === 'photo') return renderPhoto(cls, f, obj, set);
  if (f.type === 'checkbox') {
    const onchange = (e) => {
      set(e.target.checked);
      updateDisabled();
    };
    const box = el('input', { id, type: 'checkbox', onchange });
    box.checked = !!obj[f.key];
    return el('div', { class: `${cls} check` }, el('label', { class: 'checkbox' }, box, ' ', t(f.label)));
  }

  // source: Textzugriff für die Korrekturvorschläge, nur bei Tags nötig
  const { box: control, source } = f.type === 'tags'
    ? renderTags(id, f, obj, set)
    : { box: (CONTROLS[f.type] || plainInput)(id, f, obj[f.key], set) };
  const input = control.matches('input,select,textarea') ? control : control.querySelector('input');
  inputs[f.key] = input;

  const label = el('label', { for: id, title: t(f.label) }, t(f.short || f.label), f.required ? el('span', { class: 'req', text: ' *' }) : null);
  const hint = f.hint ? el('small', { class: 'hint', text: t(f.hint) }) : null;
  if (f.type !== 'textarea' && !f.proof) return el('div', { class: cls }, label, control, hint);
  // Live-Korrekturvorschläge: Zustand neben der Beschriftung, Vorschläge unter dem Feld
  const state = el('span', { class: 'proof-state' });
  const list = el('div', { class: 'proof-list', 'aria-live': 'polite', hidden: true });
  attachProofread({ input, source, state, list, owner: obj, key: f.key });
  return el('div', { class: cls }, el('div', { class: 'field-head' }, label, state), control, list, hint);
}
