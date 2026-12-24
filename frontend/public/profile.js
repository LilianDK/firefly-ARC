// Das Profil-Objekt einer Sprachfassung: leer anlegen, aus der Datenbank übernehmen, prüfen, speichern.
import { SECTIONS } from './schema.js';

// Diese persönlichen Angaben (Name, Titel, Foto) gelten für beide Sprachen
const SHARED_PERSONAL = SECTIONS.find((s) => s.id === 'personal').fields.filter((f) => f.shared).map((f) => f.key);

/** Mit einer Projektreferenz aus hornet verknüpfter Projekteintrag? */
export const isLinked = (item) => !!item?.hornet?.id;

export function emptyProfile() {
  const p = {};
  for (const s of SECTIONS) {
    if (s.kind === 'list') p[s.id] = [];
    else {
      p[s.id] = {};
      for (const sub of s.sublists || []) p[s.id][sub.key] = [];
    }
  }
  return p;
}

// Was nicht mehr erfasst wird; beim nächsten Speichern entfernt
const REMOVED_SECTIONS = ['skills', 'drivingLicence', 'awards', 'volunteering', 'references', 'hobbies'];
const REMOVED_PERSONAL = ['gender', 'dateOfBirth', 'placeOfBirth', 'street', 'postalCode', 'city', 'country',
  'email', 'phone', 'website', 'linkedin', 'otherProfiles'];
const REMOVED_WORK = ['department', 'sector', 'website'];
const REMOVED_EDUCATION = ['grade', 'eqfLevel', 'website'];

function without(obj, keys) {
  const copy = { ...obj };
  for (const k of keys) delete copy[k];
  return copy;
}

// Digitale Kompetenzen: früher Schlagwörter + Zusatztext, jetzt ein Freitextfeld
function mergeDigitalSkills(value) {
  if (!value?.skills && !value?.description) return value;
  const { skills, description, ...rest } = value;
  const text = rest.text || [Array.isArray(skills) ? skills.join(', ') : '', description || ''].filter(Boolean).join('\n');
  return text ? { ...rest, text } : rest;
}

// Ein geladenes Profil auf den heutigen Stand bringen: Altes entfernen, fehlende Abschnitte ergänzen
export function normalize(doc) {
  const base = emptyProfile();
  const out = without({ ...base, ...doc }, REMOVED_SECTIONS);
  if (out.personal) out.personal = without(out.personal, REMOVED_PERSONAL);
  if (Array.isArray(out.work)) out.work = out.work.map((it) => without(it, REMOVED_WORK));
  if (Array.isArray(out.education)) out.education = out.education.map((it) => without(it, REMOVED_EDUCATION));
  out.digitalSkills = mergeDigitalSkills(out.digitalSkills);
  for (const s of SECTIONS) {
    if (s.kind === 'list') {
      if (!Array.isArray(out[s.id])) out[s.id] = [];
    } else {
      out[s.id] = { ...base[s.id], ...(out[s.id] || {}) };
      for (const sub of s.sublists || []) {
        if (!Array.isArray(out[s.id][sub.key])) out[s.id][sub.key] = [];
      }
    }
  }
  return out;
}

// Hat eine Sprachfassung eigene Inhalte (über die gemeinsamen Angaben hinaus)?
export function hasOwnContent(profile) {
  const filled = (v) => {
    if (Array.isArray(v)) return v.some(filled);
    if (v && typeof v === 'object') return Object.entries(v).some(([k, x]) => !k.startsWith('__') && filled(x));
    return v !== undefined && v !== null && v !== '' && v !== false;
  };
  return Object.entries(profile).some(([section, value]) => {
    if (section !== 'personal') return filled(value);
    return Object.entries(value).some(([k, x]) => !SHARED_PERSONAL.includes(k) && filled(x));
  });
}

/** Gemeinsame Angaben von einer Fassung in eine andere übertragen, auch wenn sie dort fehlen sollen. */
export function copyShared(from, to) {
  for (const key of SHARED_PERSONAL) {
    if (from.personal[key] === undefined) delete to.personal[key];
    else to.personal[key] = structuredClone(from.personal[key]);
  }
  return to;
}

/** Gemeinsame Angaben ergänzen, die eine der beiden Fassungen noch nicht hat. */
export function fillShared(a, b) {
  for (const key of SHARED_PERSONAL) {
    for (const [from, to] of [[a.personal, b.personal], [b.personal, a.personal]]) {
      if (to[key] === undefined && from[key] !== undefined) to[key] = structuredClone(from[key]);
    }
  }
}

// Zum Speichern: ohne interne Hilfsschlüssel (z. B. __k für Listeneinträge)
export function serialize(obj) {
  return JSON.parse(JSON.stringify(obj, (k, v) => (k.startsWith('__') ? undefined : v)));
}
