// Datenmodell ansehen: ER-Diagramm (ein Klick darauf vergrößert) und die YAML-Datei dazu.
// Quelle ist datenmodell.yaml, die Bilder zeichnet docs/er-diagramm.py daraus.
import { getLang, t } from './i18n.js';
import { $, closeable } from './dom.js';

export function initDataModel() {
  const dialog = $('#data-model');
  const view = $('#data-model-view');
  const image = $('#data-model-image');
  const zoom = $('#btn-data-model-zoom');
  const yaml = $('#data-model-yaml');
  let loaded = false;
  const tabs = dialog.querySelectorAll('.data-model-tab');

  // x, y: Stelle im Bild (0 bis 1), die beim Vergrößern in der Mitte stehen soll
  function setLarge(large, x = 0, y = 0) {
    view.classList.toggle('large', large);
    zoom.textContent = t(large ? 'Ganzes Diagramm' : 'Vergrößern');
    view.scrollTo(x * image.offsetWidth - view.clientWidth / 2, y * image.offsetHeight - view.clientHeight / 2);
  }
  const isLarge = () => view.classList.contains('large');

  async function loadYaml() {
    if (loaded) return;
    try {
      const res = await fetch('datenmodell.yaml', { cache: 'no-cache' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      yaml.textContent = await res.text();
      loaded = true;
    } catch (err) {
      yaml.textContent = `${t('Konnte nicht geladen werden')}: ${err.message}`;
    }
  }

  function show(name) {
    const isYaml = name === 'yaml';
    tabs.forEach((tab) => tab.setAttribute('aria-pressed', String(tab.dataset.view === name)));
    view.hidden = zoom.hidden = isYaml;
    yaml.hidden = $('#data-model-download').hidden = !isYaml;
    if (isYaml) loadYaml();
  }

  $('#btn-data-model').addEventListener('click', () => {
    image.src = `img/datenmodell-${getLang()}.svg`;
    dialog.showModal();
    show('diagram');
    setLarge(false);
  });
  tabs.forEach((tab) => tab.addEventListener('click', () => show(tab.dataset.view)));
  zoom.addEventListener('click', () => setLarge(!isLarge()));
  image.addEventListener('click', (e) => setLarge(!isLarge(), e.offsetX / image.offsetWidth, e.offsetY / image.offsetHeight));
  closeable(dialog, $('#btn-data-model-close'));
}
