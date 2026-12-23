/* Zugriff auf die Projektreferenzen im gemeinsamen Backend. */
import { api as request, download, upload } from "../api.js";

const BASE = "/referenzen";
const send = (method, path, body) => request(path, { method, body: JSON.stringify(body) });

export const api = {
  list: () => request(BASE),
  takeoverPending: async () => (await request("/uebernahme")).offen,
  create: (data) => send("POST", BASE, data),
  update: (id, data) => send("PUT", `${BASE}/${encodeURIComponent(id)}`, data),
  remove: (id) => request(`${BASE}/${encodeURIComponent(id)}`, { method: "DELETE" }),
  word: (id) => download(`${BASE}/${encodeURIComponent(id)}/steckbrief.docx`),
  wordBulk: (ids) => download("/steckbriefe.docx", { method: "POST", body: JSON.stringify({ ids }) }),
  dokument: (file) => upload("/dokument-auslesen", file),
  formulierungen: (feld, text, signal) => request("/formulierungen", { method: "POST", body: JSON.stringify({ feld, text }), signal }),
  status: () => request("/status"),
  abteilungen: () => request("/pflege/abteilungen"),
  umbenennen: (alt, neu) => send("POST", "/pflege/abteilung-umbenennen", { alt, neu }),
};
