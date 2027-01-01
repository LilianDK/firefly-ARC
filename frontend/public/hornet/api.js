// Zugriff auf die Projektreferenzen im gemeinsamen Backend.
import { api as request, download, upload } from '../api.js';

const BASE = '/referenzen';
const one = (id) => `${BASE}/${encodeURIComponent(id)}`;
// Texte kommen und gehen in der Sprache der Oberfläche oder in der, in der ein Formular geöffnet wurde
const inLanguage = (lang = Lang.current) => ({ headers: { 'X-Language': lang } });
const json = (method, body, options = {}) => ({ method, body: JSON.stringify(body), ...options });

export const api = {
  begriffe: () => request('/begriffe'),
  list: () => request(BASE, inLanguage()),
  create: (data, lang) => request(BASE, json('POST', data, inLanguage(lang))),
  update: (id, data, lang) => request(one(id), json('PUT', data, inLanguage(lang))),
  uebersetzungen: (id) => request(`${one(id)}/uebersetzungen`),
  remove: (id) => request(one(id), { method: 'DELETE' }),
  word: (id) => download(`${one(id)}/steckbrief.docx`),
  wordBulk: (ids) => download('/steckbriefe.docx', json('POST', { ids })),
  dokument: (file, lang) => upload('/dokument-auslesen', file, inLanguage(lang).headers),
  formulierungen: (feld, text, lang, signal) => request('/formulierungen', json('POST', { feld, text }, { signal, ...inLanguage(lang) })),
  abteilungen: () => request('/pflege/abteilungen'),
  umbenennen: (alt, neu) => request('/pflege/abteilung-umbenennen', json('POST', { alt, neu })),
  takeoverPending: async () => (await request('/uebernahme')).offen,
  status: () => request('/status'),
};
