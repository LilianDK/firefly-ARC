// Zugriff auf die Projektreferenzen im gemeinsamen Backend.
import { api as request, download, upload } from '../api.js';

const BASE = '/referenzen';
const one = (id) => `${BASE}/${encodeURIComponent(id)}`;
const json = (method, body, options = {}) => ({ method, body: JSON.stringify(body), ...options });

export const api = {
  list: () => request(BASE),
  create: (data) => request(BASE, json('POST', data)),
  update: (id, data) => request(one(id), json('PUT', data)),
  remove: (id) => request(one(id), { method: 'DELETE' }),
  word: (id) => download(`${one(id)}/steckbrief.docx`),
  wordBulk: (ids) => download('/steckbriefe.docx', json('POST', { ids })),
  dokument: (file) => upload('/dokument-auslesen', file),
  formulierungen: (feld, text, signal) => request('/formulierungen', json('POST', { feld, text }, { signal })),
  abteilungen: () => request('/pflege/abteilungen'),
  umbenennen: (alt, neu) => request('/pflege/abteilung-umbenennen', json('POST', { alt, neu })),
  takeoverPending: async () => (await request('/uebernahme')).offen,
  status: () => request('/status'),
};
