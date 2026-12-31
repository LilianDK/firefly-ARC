// Zugriff auf den Profil-Service. Relative Pfade, damit die App auch unter einem
// Unterpfad wie /firefly/ läuft.
import { store } from './storage.js';

// Solange es keinen Login gibt, kann man zum Testen per ?user=<kennung> einen
// Mitarbeiter wählen. Mit App-Portal zählt nur dessen Anmeldung, der Header wird ignoriert.
const urlUser = new URLSearchParams(location.search).get('user');
if (urlUser) store('firefly-user', urlUser);
export const userId = urlUser || store('firefly-user');

let unauthorized = () => {};
/** Wird aufgerufen, wenn die Sitzung abgelaufen ist. */
export const onUnauthorized = (fn) => { unauthorized = fn; };

// Fehler tragen status und detail (Meldung des Service, falls es eine gibt)
async function send(path, headers, opts) {
  if (userId) headers['X-User-Id'] = userId;
  const res = await fetch(`api${path}`, { headers, ...opts });
  if (res.ok) return res;
  if (res.status === 401) unauthorized();
  const body = await res.json().catch(() => ({}));
  const detail = typeof body.detail === 'string' ? body.detail : '';
  throw Object.assign(new Error(typeof body.detail === 'string' ? detail : `Fehler ${res.status}`), { status: res.status, detail });
}

const JSON_TYPE = { 'Content-Type': 'application/json' };
const readJson = (res) => res.json().catch(() => ({}));

export const api = async (path, { headers, ...opts } = {}) => readJson(await send(path, { ...JSON_TYPE, ...headers }, opts));

export async function upload(path, file, headers = {}) {
  const form = new FormData();
  form.append('file', file);
  return readJson(await send(path, { ...headers }, { method: 'POST', body: form }));
}

/** Datei vom Service holen: { blob, filename }. */
export async function download(path, opts = {}) {
  const res = await send(path, { ...JSON_TYPE }, opts);
  const name = /filename\*=UTF-8''([^;]+)/.exec(res.headers.get('Content-Disposition') || '');
  return { blob: await res.blob(), filename: name ? decodeURIComponent(name[1]) : 'download' };
}
