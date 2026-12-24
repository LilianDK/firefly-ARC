// Mit dem Profil verknüpfte Projektreferenzen (hornet): Stand aktuell halten und anzeigen.
// Im Profil steht je Verknüpfung die hornet-ID mit einer Kopie der Angaben für den
// Lebenslauf (item.hornet, title, from, to, current) und die Eigenleistung (item.star).
import { api } from './api.js';
import { el } from './dom.js';
import { t, formatMonth } from './i18n.js';
import { isLinked } from './profile.js';
import { STAR_FIELDS } from './schema.js';

const live = new Map();       // hornet-ID -> letzter Stand aus hornet
const missing = new Set();    // in hornet nicht mehr vorhanden

/** Projekte, wie sie gerade aus hornet kamen. */
export const remember = (projects) => projects.forEach((p) => live.set(p.id, p));

export const starDone = (item) => STAR_FIELDS.filter((f) => item.star?.[f.key]?.trim()).length;

export function period(p) {
  return [formatMonth(p.from), p.current ? t('heute') : formatMonth(p.to)].filter(Boolean).join(' – ');
}

/** Angaben aus hornet in den Projekteintrag übernehmen. */
function fill(item, p) {
  item.title = p.title;
  item.from = p.from;
  item.to = p.to;
  item.current = p.current;
  item.hornet = {
    id: p.id,
    refnr: p.refnr,
    classification: p.classification,
    confidential: p.confidential,
    // Vertrauliches gar nicht erst ins Profil übernehmen, dann kann es nicht gedruckt werden
    customer: p.confidential ? '' : p.customer,
    summary: p.confidential ? '' : p.summary,
  };
  return item;
}

/** Neuer Projekteintrag für ein Projekt aus hornet. */
export const linkedItem = (p) => fill({ star: {} }, p);

/** Verknüpfte Projekte mit hornet abgleichen. Gibt zurück, ob sich etwas geändert hat. */
export async function refreshLinked(getProfiles) {
  const linked = () => getProfiles().flatMap((profile) => profile.projects.filter(isLinked));
  const ids = [...new Set(linked().map((it) => it.hornet.id))];
  if (!ids.length) return false;
  let res;
  try {
    res = await api('/hornet/projects/lookup', { method: 'POST', body: JSON.stringify({ ids }) });
  } catch {
    return false;   // hornet nicht erreichbar: gespeicherter Stand bleibt
  }
  remember(res.projects);
  res.projects.forEach((p) => missing.delete(p.id));
  res.missing.forEach((id) => missing.add(id));
  for (const item of linked()) {
    const p = live.get(item.hornet.id);
    if (p) fill(item, p);
  }
  return true;
}

// ---------- Angaben aus hornet im verknüpften Eintrag ----------
export function renderHornetInfo(item) {
  const h = item.hornet;
  const p = live.get(h.id);
  const context = p ? [
    ['Ausgangssituation', p.context.situation],
    ['Herausforderungen', p.context.challenges],
    ['Lösung', p.context.solution],
  ].filter(([, text]) => text) : [];
  const summary = p?.summary || h.summary;
  return el('div', { class: 'hornet-info' },
    el('p', { class: 'hornet-meta', text: [h.refnr, p?.customer || h.customer, period(item), h.classification].filter(Boolean).join(' · ') }),
    summary ? el('p', { text: summary }) : null,
    context.length ? el('details', {},
      el('summary', { text: t('Mehr zum Projekt aus hornet') }),
      context.map(([label, text]) => el('p', {}, el('b', { text: `${t(label)}: ` }), text)),
    ) : null,
    h.confidential ? el('p', { class: 'hornet-warn', text: t('In hornet als vertraulich eingestuft: Auftraggeber und Beschreibung erscheinen nicht im Lebenslauf. Bitte auch den Titel und deine eigenen Angaben darauf prüfen.') }) : null,
    missing.has(h.id) ? el('p', { class: 'hornet-warn', text: t('Dieses Projekt gibt es in hornet nicht mehr. Der letzte Stand bleibt im Profil.') }) : null,
  );
}
