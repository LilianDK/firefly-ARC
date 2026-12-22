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
async function request(path, headers, opts) {
  if (userId) headers['X-User-Id'] = userId;
  const res = await fetch(`api${path}`, { headers, ...opts });
  const body = await res.json().catch(() => ({}));
  if (res.ok) return body;
  const detail = typeof body.detail === 'string' ? body.detail : '';
  throw Object.assign(new Error(typeof body.detail === 'string' ? detail : `Fehler ${res.status}`), { status: res.status, detail });
}

export async function api(path, opts = {}) {
  try {
    return await request(path, { 'Content-Type': 'application/json' }, opts);
  } catch (err) {
    if (err.status === 401) unauthorized();
    throw err;
  }
}

export function upload(path, file) {
  const form = new FormData();
  form.append('file', file);
  return request(path, {}, { method: 'POST', body: form });
}
