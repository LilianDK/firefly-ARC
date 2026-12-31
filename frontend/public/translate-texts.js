// Übersetzung der Texte einer Sprachfassung: Textstellen sammeln, in Portionen an den Service schicken, einsetzen.
import { api } from './api.js';
import { isLinked } from './profile.js';
import { SECTIONS, STAR_FIELDS } from './schema.js';

const BATCH_CHARS = 6000;   // längere Abschnitte auf mehrere Anfragen verteilen
const BATCH_TEXTS = 40;

// ---------- Texte sammeln ----------

const TRANSLATED_TYPES = ['text', 'textarea', 'tags'];

/** Alle zu übersetzenden Textstellen eines Objekts: { name, text, set(text) }. */
function spots(fields, obj) {
  return fields.filter((f) => TRANSLATED_TYPES.includes(f.type) && !f.shared && !f.properName).flatMap((f) => {
    const value = obj[f.key];
    if (Array.isArray(value)) return value.map((text, i) => ({ name: f.key, text, set: (v) => { value[i] = v; } }));
    return [{ name: f.key, text: value, set: (v) => { obj[f.key] = v; } }];
  }).filter((s) => typeof s.text === 'string' && /\p{L}/u.test(s.text));
}

/** Verknüpftes Projekt: Titel und Angaben kommen aus hornet, zu übersetzen sind Titel im Lebenslauf und Eigenleistung. */
function linkedSpots(item, lang) {
  const title = item.cvTitle || item.title;
  // Nur wo es das Feld „Titel im Lebenslauf“ gibt, sonst gilt der Titel aus hornet
  const ownTitle = lang === 'en' || item.hornet.confidential;
  delete item.cvTitle;
  return [
    ...(ownTitle && title ? [{ name: 'title', text: title, set: (v) => { if (v !== item.title) item.cvTitle = v; } }] : []),
    ...spots(STAR_FIELDS, item.star || {}),
  ];
}

/** Je Eintrag eine Gruppe, damit das Modell den Zusammenhang kennt. */
function groups(profile, lang) {
  return SECTIONS.flatMap((s) => {
    const value = profile[s.id];
    if (s.kind === 'list') return value.map((item) => (isLinked(item) ? linkedSpots(item, lang) : spots(s.fields, item)));
    const nested = (s.sublists || []).flatMap((sub) => value[sub.key].flatMap((item) => spots(sub.fields, item)));
    return [[...spots(s.fields, value), ...nested]];
  }).flatMap(split);
}

function split(group) {
  const out = [];
  let size = 0;
  for (const s of group) {
    if (!out.length || size + s.text.length > BATCH_CHARS || out.at(-1).length === BATCH_TEXTS) {
      out.push([]);
      size = 0;
    }
    out.at(-1).push(s);
    size += s.text.length;
  }
  return out;
}

// ---------- Übersetzen ----------

/** Texte eines Eintrags übersetzen und einsetzen. Gibt zurück, wie viele es waren. */
async function translateBatch(batch, lang, signal, origin) {
  const names = batch.map((s, n) => `${s.name}_${n + 1}`);
  const texts = Object.fromEntries(batch.map((s, n) => [names[n], s.text]));
  const translated = (await api('/translate', { method: 'POST', body: JSON.stringify({ lang, texts, ...origin }), signal })).texts;
  let done = 0;
  batch.forEach((s, n) => {
    const text = translated[names[n]];
    if (!text) return;
    s.set(text);
    done++;
  });
  return done;
}

/** Übersetzt die Textstellen in `profile` direkt, aus der Fassung `source`. Gibt zurück, wie viele unverändert blieben. */
export async function translateProfile(profile, lang, source, signal, onProgress) {
  // Der Service hält fest, wann welches Modell übersetzt hat: ein Eintrag je Durchgang, ohne Texte
  const origin = { source, run: `${Date.now()}-${Math.random().toString(36).slice(2)}` };
  const batches = groups(profile, lang);
  let done = 0;
  let unreadable = null;
  for (const [i, batch] of batches.entries()) {
    onProgress(i, batches.length);
    try {
      done += await translateBatch(batch, lang, signal, origin);
    } catch (err) {
      // Unbrauchbare Antwort zu einem Abschnitt: die übrigen trotzdem übersetzen
      if (err.status !== 502) throw err;
      unreadable = err;
    }
  }
  if (!done && unreadable) throw unreadable;
  return batches.flat().length - done;
}
