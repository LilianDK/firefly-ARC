// Lebenslauf als Daten für den YAML-Download: dieselben Angaben wie in der Vorschau (preview.js), mit den Feldnamen
// aus datenmodell.yaml. Leere Felder und das Foto entfallen.
import { getLang } from './i18n.js';
import { SECTIONS } from './schema.js';

const isEmpty = (v) => v === undefined || v === null || v === '' || v === false || (Array.isArray(v) ? !v.length : typeof v === 'object' && !Object.keys(v).length);

/** Ohne leere Angaben und interne Hilfsschlüssel (__k). */
function compact(value) {
  if (Array.isArray(value)) return value.map(compact).filter((v) => !isEmpty(v));
  if (!value || typeof value !== 'object') return typeof value === 'string' ? value.trim() : value;
  return Object.fromEntries(Object.entries(value).filter(([key]) => !key.startsWith('__'))
    .map(([key, v]) => [key, compact(v)]).filter(([, v]) => !isEmpty(v)));
}

/** Verknüpftes Projekt so, wie es im Lebenslauf steht: eigener Titel vor dem aus hornet, ohne interne Angaben wie Nummer und Einstufung. */
function project({ title, cvTitle, hornet, ...rest }) {
  return {
    title: cvTitle || title,
    customer: hornet?.customer,
    summary: getLang() === 'de' ? hornet?.summary : '',   // gibt es nur auf Deutsch
    ...rest,
  };
}

const withoutEnd = (item) => (item.current ? { ...item, to: '' } : item);

function section(id, value) {
  if (id === 'personal') return { ...value, photo: '' };
  if (id === 'projects') return value.map(project).map(withoutEnd);
  return Array.isArray(value) ? value.map(withoutEnd) : value;
}

/** Angaben einer Sprachfassung, in der Reihenfolge des Formulars. */
export function cvData(profile) {
  return compact({ language: getLang(), ...Object.fromEntries(SECTIONS.map(({ id }) => [id, section(id, profile[id])])) });
}
