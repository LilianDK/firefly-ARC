// Gemeinsamer Zustand der Ansicht. Wer ihn ändert, zeichnet danach neu (render in view.js).
export const state = {
  items: [],            // alle Referenzen vom Server
  selectedId: null,     // Referenz im Steckbrief
  confirmDelete: false, // Löschen-Rückfrage sichtbar
  formLanguage: 'de',   // Sprache der Texte im Formular: Umschalten ändert ein offenes Formular nicht
  logOpen: false,       // Übersetzungen im Steckbrief aufgeklappt
};

export const hasItem = (id) => state.items.some((r) => r.id === id);
export const selectedItem = () => state.items.find((r) => r.id === state.selectedId);

export function select(id) {
  state.selectedId = id;
  state.confirmDelete = false;
}
