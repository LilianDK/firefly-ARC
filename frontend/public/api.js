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
const POLL_RETRIES = 5;
const pause = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });

// Stand eines Auftrags abfragen. Der Service wartet dabei selbst einige Sekunden auf das Ergebnis.
// Kurze Aussetzer der Verbindung (keine Meldung des Service) beenden den Auftrag nicht.
async function pollJob(id, signal) {
  for (let retry = 0; ; retry += 1) {
    try {
      return await send(`/auftraege/${encodeURIComponent(id)}`, {}, { signal });
    } catch (err) {
      const interrupted = !err.detail && (!err.status || err.status >= 502);
      if (signal?.aborted || !interrupted || retry >= POLL_RETRIES) throw err;
      await pause(2000);
    }
  }
}

// Auf das Ergebnis warten, auch wenn das Sprachmodell Minuten braucht (202 = läuft noch)
async function sendAndWait(path, headers, opts) {
  let res = await send(path, headers, opts);
  while (res.status === 202) res = await pollJob((await res.json()).auftrag, opts.signal);
  return readJson(res);
}

export const api = (path, { headers, ...opts } = {}) => sendAndWait(path, { ...JSON_TYPE, ...headers }, opts);

export function upload(path, file, headers = {}) {
  const form = new FormData();
  form.append('file', file);
  return sendAndWait(path, { ...headers }, { method: 'POST', body: form });
}

/** Datei vom Service holen: { blob, filename }. */
export async function download(path, opts = {}) {
  const res = await send(path, { ...JSON_TYPE }, opts);
  const name = /filename\*=UTF-8''([^;]+)/.exec(res.headers.get('Content-Disposition') || '');
  return { blob: await res.blob(), filename: name ? decodeURIComponent(name[1]) : 'download' };
}
