// Aufbau des Formulars: Abschnitte und Listeneinträge. Die einzelnen Felder baut fields.js.
import { SECTIONS, STAR_FIELDS } from './schema.js';
import { el } from './dom.js';
import { renderFields } from './fields.js';
import { t, getLang } from './i18n.js';
import { linkedItem, renderHornetInfo, starDone } from './linked-projects.js';
import { isLinked } from './profile.js';
import { renderProjectSearch } from './project-search.js';

// Merkt sich, welche Abschnitte/Einträge aufgeklappt sind, damit ein
// Neuaufbau des Formulars (z. B. nach "Eintrag hinzufügen") nichts zuklappt.
const openState = new Set(SECTIONS.filter((s) => s.open).map((s) => s.id));

// Hilfsschlüssel eines Listeneintrags, wird nicht gespeichert
const newKey = () => Math.random().toString(36).slice(2);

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
  const addItem = (item) => {
    item.__k = newKey();
    arr.push(item);
    openState.add(`${idBase}.${item.__k}`);
  };
  if (def.hornet) {
    wrap.append(renderProjectSearch(arr, (project) => {
      const item = linkedItem(project);
      addItem(item);
      ctx.onLinked?.(project);
      ctx.onChange();
      ctx.rebuild();
      // Jetzt fehlt nur noch die Eigenleistung: gleich ins erste STAR-Feld
      document.querySelector(`[data-item="${item.__k}"] .star-fields textarea`)?.focus();
    }));
  }
  arr.forEach((_, i) => wrap.append(renderItem(def, arr, i, ctx, idBase)));
  wrap.append(el('button', {
    type: 'button', class: 'add',
    onclick: () => {
      addItem({});
      ctx.onChange();
      ctx.rebuild();
    },
  }, `+ ${t(def.itemLabel)} ${t('hinzufügen')}`));
  return wrap;
}

// Ein aufklappbarer Listeneintrag mit Knöpfen zum Verschieben und Entfernen
function renderItem(def, arr, i, ctx, idBase) {
  const item = arr[i];
  const id = `${idBase}.${item.__k ||= newKey()}`;
  const linked = isLinked(item);
  const title = () => def.summary(item) || `${t('Neuer Eintrag')}: ${t(def.itemLabel)}`;
  const summary = el('span', { class: 'item-summary', text: title() });
  const star = linked ? starBadge(item) : null;
  const itemCtx = {
    ...ctx,
    onChange: () => {
      summary.textContent = title();
      star?.draw();
      ctx.onChange();
    },
  };
  // Liste ändern, ohne dass der Klick den Eintrag auf- oder zuklappt
  const change = (action) => (e) => {
    e.preventDefault();
    if (action() === false) return;
    ctx.onChange();
    ctx.rebuild();
  };
  const swap = (j) => { [arr[i], arr[j]] = [arr[j], arr[i]]; };
  const remove = () => {
    if (!confirm(`${t('Eintrag entfernen?')}\n${title()}`)) return false;
    arr.splice(i, 1);
    return true;
  };
  const actions = el('span', { class: 'item-actions' },
    el('button', { type: 'button', class: 'icon', title: t('Nach oben'), disabled: i === 0, onclick: change(() => swap(i - 1)) }, '↑'),
    el('button', { type: 'button', class: 'icon', title: t('Nach unten'), disabled: i === arr.length - 1, onclick: change(() => swap(i + 1)) }, '↓'),
    el('button', { type: 'button', class: 'icon danger', title: t('Eintrag entfernen'), onclick: change(remove) }, '✕'),
  );
  const body = linked ? renderLinked(item, itemCtx) : renderFields(def.fields, item, itemCtx);
  const node = collapsible(id, el('span', { class: 'item-head' }, summary, star?.node, actions), body, 'item');
  node.dataset.item = item.__k;
  return node;
}

// Wie viele der STAR-Felder eines verknüpften Projekts sind ausgefüllt?
function starBadge(item) {
  const node = el('span', { class: 'star-state' });
  const draw = () => {
    const done = starDone(item);
    const complete = done === STAR_FIELDS.length;
    node.textContent = complete ? 'STAR ✓' : `STAR ${done}/${STAR_FIELDS.length}`;
    node.classList.toggle('open', !complete);
    node.title = complete ? t('Eigenleistung vollständig') : t('Eigenleistung noch unvollständig');
  };
  draw();
  return { node, draw };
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
