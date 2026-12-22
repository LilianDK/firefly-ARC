import { SECTIONS, CEFR, CEFR_LABELS, STAR_FIELDS } from './schema.js';
import { el } from './dom.js';
import { renderTranslate } from './translate.js';
import { isLinked, linkedItem, renderHornetInfo, renderHornetSearch, starDone } from './hornet.js';
import { t, getLang } from './i18n.js';
import { attachProofread, inputSource } from './proofread.js';

// Merkt sich, welche Abschnitte/Einträge aufgeklappt sind, damit ein
// Neuaufbau des Formulars (z. B. nach "Eintrag hinzufügen") nichts zuklappt.
const openState = new Set(SECTIONS.filter((s) => s.open).map((s) => s.id));

let uid = 0;
const nextId = () => `f${++uid}`;

/**
 * Baut das komplette Formular.
 * @param {HTMLElement} root
 * @param {object} state  Das Profil-Objekt; wird direkt verändert.
 * @param {() => void} onChange  Wird bei jeder Änderung aufgerufen.
 */
export function renderForm(root, state, onChange, hooks = {}) {
  const rebuild = () => {
    const scroll = root.scrollTop;
    renderForm(root, state, onChange, hooks);
    root.scrollTop = scroll;
  };
  const ctx = { onChange, rebuild, onShared: hooks.onShared, onLinked: hooks.onLinked };
  root.replaceChildren(...SECTIONS.map((s) => renderSection(s, state, ctx)));
}

function collapsible(id, summaryContent, bodyContent, cls) {
  const details = el('details', { class: cls, open: openState.has(id) });
  details.addEventListener('toggle', () => {
    if (details.open) openState.add(id);
    else openState.delete(id);
  });
  details.append(el('summary', {}, summaryContent), el('div', { class: `${cls}-body` }, bodyContent));
  return details;
}

function renderSection(section, state, ctx) {
  const body = [];
  if (section.kind === 'list') {
    body.push(renderList(section, state, section.id, ctx, section.id));
  } else {
    const obj = state[section.id];
    body.push(renderFields(section.fields, obj, ctx));
    for (const sub of section.sublists || []) {
      body.push(el('h4', { class: 'sublist-title', text: t(sub.title) }));
      body.push(renderList(sub, obj, sub.key, ctx, `${section.id}.${sub.key}`));
    }
  }
  const count = section.kind === 'list' ? state[section.id].length : null;
  const head = el('span', { class: 'section-head' },
    el('span', { class: 'section-title', text: t(section.title) }),
    count ? el('span', { class: 'badge', text: count }) : null,
  );
  return collapsible(section.id, head, body, 'section');
}

function renderList(def, parent, key, ctx, idBase) {
  const arr = parent[key];
  const wrap = el('div', { class: 'list' });
  if (def.hornet) {
    wrap.append(renderHornetSearch(arr, (project) => {
      const item = linkedItem(project);
      item.__k = Math.random().toString(36).slice(2);
      arr.push(item);
      openState.add(`${idBase}.${item.__k}`);
      ctx.onLinked?.(project);
      ctx.onChange();
      ctx.rebuild();
      // Jetzt fehlt nur noch die Eigenleistung: gleich ins erste STAR-Feld
      document.querySelector(`[data-item="${item.__k}"] .star-fields textarea`)?.focus();
    }));
  }
  arr.forEach((item, i) => {
    const id = `${idBase}.${item.__k ||= Math.random().toString(36).slice(2)}`;
    const fallback = `${t('Neuer Eintrag')}: ${t(def.itemLabel)}`;
    const summaryText = el('span', { class: 'item-summary', text: def.summary(item) || fallback });
    const linked = isLinked(item);
    const starState = linked ? el('span', { class: 'star-state' }) : null;
    const drawStar = () => {
      if (!linked) return;
      const done = starDone(item);
      starState.textContent = done === STAR_FIELDS.length ? 'STAR ✓' : `STAR ${done}/${STAR_FIELDS.length}`;
      starState.classList.toggle('open', done < STAR_FIELDS.length);
      starState.title = done < STAR_FIELDS.length ? t('Eigenleistung noch unvollständig') : t('Eigenleistung vollständig');
    };
    drawStar();
    const itemCtx = {
      ...ctx,
      onChange: () => {
        summaryText.textContent = def.summary(item) || fallback;
        drawStar();
        ctx.onChange();
      },
    };
    const move = (delta) => (e) => {
      e.preventDefault();
      const j = i + delta;
      if (j < 0 || j >= arr.length) return;
      [arr[i], arr[j]] = [arr[j], arr[i]];
      ctx.onChange();
      ctx.rebuild();
    };
    const actions = el('span', { class: 'item-actions' },
      el('button', { type: 'button', class: 'icon', title: t('Nach oben'), disabled: i === 0, onclick: move(-1) }, '↑'),
      el('button', { type: 'button', class: 'icon', title: t('Nach unten'), disabled: i === arr.length - 1, onclick: move(1) }, '↓'),
      el('button', {
        type: 'button', class: 'icon danger', title: t('Eintrag entfernen'),
        onclick: (e) => {
          e.preventDefault();
          if (!confirm(`${t('Eintrag entfernen?')}\n${def.summary(item) || fallback}`)) return;
          arr.splice(i, 1);
          ctx.onChange();
          ctx.rebuild();
        },
      }, '✕'),
    );
    const body = linked ? renderLinked(item, itemCtx) : renderFields(def.fields, item, itemCtx);
    const node = collapsible(id, el('span', { class: 'item-head' }, summaryText, starState, actions), body, 'item');
    node.dataset.item = item.__k;
    wrap.append(node);
  });
  wrap.append(el('button', {
    type: 'button', class: 'add',
    onclick: () => {
      const item = { __k: Math.random().toString(36).slice(2) };
      arr.push(item);
      openState.add(`${idBase}.${item.__k}`);
      ctx.onChange();
      ctx.rebuild();
    },
  }, `+ ${t(def.itemLabel)} ${t('hinzufügen')}`));
  return wrap;
}

// Mit hornet verknüpftes Projekt: Projektdaten nur lesen, auszufüllen ist die Eigenleistung
function renderLinked(item, ctx) {
  item.star ||= {};
  // Eigener Titel, wo der aus hornet nicht passt: englische Fassung oder vertrauliches Projekt
  const ownTitle = getLang() === 'en' || item.hornet.confidential
    ? renderFields([{ key: 'cvTitle', label: 'Titel im Lebenslauf (leer = Titel aus hornet)', type: 'text', proof: true, placeholder: item.title }], item, ctx)
    : null;
  return [
    renderHornetInfo(item),
    ownTitle,
    el('h4', { class: 'star-title', text: t('Deine Eigenleistung in diesem Projekt') }),
    el('p', { class: 'star-intro', text: t('Beschreibe nach dem STAR-Prinzip, was du selbst beigetragen hast.') }),
    el('div', { class: 'star-fields' }, renderFields(STAR_FIELDS, item.star, ctx)),
  ];
}

function renderFields(fields, obj, ctx) {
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
  const cls = ['field', f.half && 'half', f.third && 'third', f.fifth && 'fifth', `type-${f.type}`].filter(Boolean).join(' ');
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
    case 'multi':
      control = el('div', { class: 'multi' }, f.options.map((o) => {
        const input = el('input', {
          type: 'checkbox', value: o,
          onchange: () => {
            const vals = [...control.querySelectorAll('input:checked')].map((x) => x.value);
            set(vals);
          },
        });
        input.checked = (obj[f.key] || []).includes(o);
        return el('label', { class: 'chip-check' }, input, el('span', { text: o }));
      }));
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

function renderTags(id, f, obj, set) {
  const box = el('div', { class: 'tags' });
  const input = el('input', { id, type: 'text', placeholder: t(f.placeholder) });
  const typed = inputSource(input);
  let changed = () => {};
  const draw = () => {
    box.querySelectorAll('.tag').forEach((node) => node.remove());
    (obj[f.key] || []).forEach((value, i) => {
      box.insertBefore(el('span', { class: 'tag' }, value,
        el('button', {
          type: 'button', title: t('Entfernen'),
          onclick: () => {
            const next = [...obj[f.key]];
            next.splice(i, 1);
            set(next);
            draw();
            changed();
            input.focus();
          },
        }, '×')), input);
    });
  };
  const commit = () => {
    const parts = input.value.split(/[,;]/).map((s) => s.trim()).filter(Boolean);
    if (!parts.length) return;
    const cur = obj[f.key] || [];
    set([...cur, ...parts.filter((p) => !cur.includes(p))]);
    input.value = '';
    draw();
    changed();
  };
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ',' || e.key === ';') {
      e.preventDefault();
      commit();
    } else if (e.key === 'Backspace' && !input.value && obj[f.key]?.length) {
      set(obj[f.key].slice(0, -1));
      draw();
      changed();
    }
  });
  input.addEventListener('blur', commit);
  box.addEventListener('click', (e) => { if (e.target === box) input.focus(); });
  box.append(input);
  draw();

  // Für die Korrekturvorschläge: ein Eintrag je Zeile, der noch nicht bestätigte Text zuletzt.
  // Beim Bestätigen mit Enter bleibt der Text so gleich, Prüfung und Vorschläge laufen weiter.
  const confirmed = () => (obj[f.key] || []).map((v) => `${v.replace(/\n/g, ' ')}\n`).join('');
  const source = {
    text: () => confirmed() + input.value,
    caret: () => confirmed().length + input.selectionStart,
    onChange: (fn) => {
      changed = fn;
      typed.onChange(fn);
    },
    replace(start, end, replacement) {
      const tags = [...(obj[f.key] || [])];
      let from = 0;   // Anfang des Eintrags im Gesamttext
      for (const [i, tag] of tags.entries()) {
        if (start < from + tag.length) {
          const value = tag.slice(0, start - from) + replacement + tag.slice(end - from);
          // Gibt es den korrigierten Eintrag schon, fällt der doppelte weg
          tags.splice(i, 1, ...(tags.includes(value) ? [] : [value]));
          set(tags);
          draw();
          changed();
          input.focus();
          return;
        }
        from += tag.length + 1;
      }
      typed.replace(start - from, end - from, replacement);
    },
  };
  return { box, source };
}

function renderPhoto(cls, f, obj, set) {
  const img = el('img', { class: 'photo-thumb', alt: t('Foto') });
  const placeholder = el('div', { class: 'photo-thumb empty', text: t('Kein Foto') });
  const file = el('input', { type: 'file', accept: 'image/*', hidden: true });
  const remove = el('button', { type: 'button', class: 'link danger', text: t('Entfernen') });
  const draw = () => {
    const has = !!obj[f.key];
    img.hidden = !has;
    placeholder.hidden = has;
    remove.hidden = !has;
    if (has) img.src = obj[f.key];
  };
  file.addEventListener('change', async () => {
    const f0 = file.files[0];
    if (!f0) return;
    try {
      set(await resizeImage(f0, 400));
      draw();
    } catch {
      alert(t('Das Bild konnte nicht gelesen werden.'));
    }
    file.value = '';
  });
  remove.addEventListener('click', () => { set(''); draw(); });
  draw();
  return el('div', { class: `${cls} photo` },
    img, placeholder,
    el('div', { class: 'photo-actions' },
      el('span', { class: 'photo-label', text: t(f.label) }),
      el('button', { type: 'button', onclick: () => file.click(), text: t('Foto wählen …') }),
      remove, file,
    ));
}

// Foto verkleinern, damit Profile in MongoDB klein bleiben
function resizeImage(file, max) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      const scale = Math.min(1, max / Math.max(image.width, image.height));
      const canvas = document.createElement('canvas');
      canvas.width = Math.round(image.width * scale);
      canvas.height = Math.round(image.height * scale);
      canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL('image/jpeg', 0.85));
    };
    image.onerror = () => { URL.revokeObjectURL(url); reject(new Error('Bild ungültig')); };
    image.src = url;
  });
}
