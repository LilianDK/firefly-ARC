// Seitenpanels (Formular, Datenpflege): öffnen, schließen und den Hintergrund abdunkeln.
import { $ } from '../dom.js';

const panels = [];   // { node, close }

const drawScrim = () => { $('#scrim').hidden = panels.every((p) => p.node.hidden); };

/**
 * Panel anmelden. Es schließt über die Knöpfe `closeButtons`, mit Esc und mit einem Klick daneben.
 * @returns {{open: () => void, close: () => void, isOpen: () => boolean}}
 */
export function createPanel(selector, closeButtons, onClose = () => {}) {
  const node = $(selector);
  const panel = {
    isOpen: () => !node.hidden,
    open() {
      node.hidden = false;
      drawScrim();
    },
    close() {
      node.hidden = true;
      drawScrim();
      onClose();
    },
  };
  panels.push({ node, close: panel.close });
  closeButtons.forEach((button) => $(button).addEventListener('click', panel.close));
  return panel;
}

/** `isActive()`: Ist die Ansicht gerade zu sehen? Sonst gehört Esc zu einem anderen Fenster. */
export function initPanels(isActive) {
  const closeAll = () => panels.filter((p) => !p.node.hidden).forEach((p) => p.close());
  $('#scrim').addEventListener('click', closeAll);
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && isActive()) closeAll(); });
}
