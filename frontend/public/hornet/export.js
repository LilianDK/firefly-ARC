// Menü „Alle exportieren“: alle Referenzen als ODS oder YAML herunterladen, unabhängig von Suche und Filtern.
import { $, $$, closeableMenu, saveFile } from '../dom.js';
import { api } from './api.js';
import { toast } from './meldungen.js';

async function exportAll(button) {
  button.disabled = true;
  try {
    saveFile(await api.exportieren(button.dataset.export));
    toast('Alle Referenzen heruntergeladen');
  } catch {
    toast('Download nicht möglich');
  } finally {
    button.disabled = false;
  }
}

export function initExport() {
  closeableMenu($('#exportMenu'));
  $$('#exportMenu [data-export]').forEach((button) => button.addEventListener('click', () => exportAll(button)));
}
