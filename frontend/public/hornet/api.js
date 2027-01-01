// Zugriff auf die Projektreferenzen im gemeinsamen Backend.
import { api as request, download, upload } from '../api.js';

const BASE = '/referenzen';
const one = (id) => `${BASE}/${encodeURIComponent(id)}`;
// Texte kommen und gehen in der Sprache der Oberfläche oder in der, in der ein Formular geöffnet wurde
const inLanguage = (lang = Lang.current) => ({ headers: { 'X-Language': lang } });
const json = (method, body, options = {}) => ({ method, body: JSON.stringify(body), ...options });

export const api = {
  begriffe: () => request('/begriffe'),
  session: () => request('/session'),
  // Nur für Admins: alle Feldnamen mit ihrem Stand lesen und speichern
  feldnamen: async () => (await request('/admin/begriffe')).bezeichnungen,
  feldnamenSpeichern: (revision, eintraege) => request('/admin/begriffe/bezeichnungen', json('PUT', { revision, eintraege })),
  list: () => request(BASE, inLanguage()),
  create: (data, lang) => request(BASE, json('POST', data, inLanguage(lang))),
  update: (id, data, lang) => request(one(id), json('PUT', data, inLanguage(lang))),
  uebersetzungen: (id) => request(`${one(id)}/uebersetzungen`),
  remove: (id) => request(one(id), { method: 'DELETE' }),
  word: (id) => download(`${one(id)}/steckbrief.docx`),
  wordBulk: (ids) => download('/steckbriefe.docx', json('POST', { ids })),
  exportieren: (format) => download(`/export.${format}`),
  dokument: (file, lang) => upload('/dokument-auslesen', file, inLanguage(lang).headers),
  formulierungen: (feld, text, lang, signal) => request('/formulierungen', json('POST', { feld, text }, { signal, ...inLanguage(lang) })),
  abteilungen: () => request('/pflege/abteilungen'),
  abteilungAnlegen: (kuerzel) => request('/pflege/abteilungen', json('POST', { kuerzel })),
  abteilungLoeschen: (kuerzel) => request(`/pflege/abteilungen?${new URLSearchParams({ kuerzel })}`, { method: 'DELETE' }),
  umbenennen: (alt, neu) => request('/pflege/abteilung-umbenennen', json('POST', { alt, neu })),
  takeoverPending: async () => (await request('/uebernahme')).offen,
  status: () => request('/status'),
};
