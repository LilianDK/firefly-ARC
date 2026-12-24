// HTML-Bausteine, die als Text zusammengesetzt werden (Lebenslauf und Projektreferenzen).

const ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

/** Text gefahrlos in HTML einsetzen. */
export const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ENTITIES[c]);
