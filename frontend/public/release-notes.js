// Release Notes hinter dem Info-Symbol in der Kopfzeile.
//
// Neue Version: oben in RELEASES einen Block ergänzen. Der oberste Block
// bestimmt auch die Versionsnummer in der Kopfzeile.
//   { version: '0.2.0', date: '2027-01-15', de: ['…'], en: ['…'] }
// date (JJJJ-MM-TT) ist optional; fehlt en, erscheinen die deutschen Punkte.
import { getLang } from './i18n.js';
import { el } from './dom.js';

const RELEASES = [
  {
    version: '0.1.0',
    de: [
      'Eigenes Profil im Europass-Format auf Deutsch und Englisch pflegen, mit Live-Vorschau des Lebenslaufs',
      'Lebenslauf drucken oder als PDF speichern',
      'Mehrere Profilversionen anlegen, z. B. je Angebot oder Zielgruppe',
      'Bisherigen Lebenslauf aus PDF oder Word importieren',
      'Korrekturvorschläge beim Tippen',
      'Texte zwischen Deutsch und Englisch übersetzen, direkt unter dem Feld',
      'Projekte aus hornet verknüpfen und die Eigenleistung nach STAR beschreiben',
    ],
    en: [
      'Maintain your own profile in the Europass format in German and English, with a live CV preview',
      'Print the CV or save it as PDF',
      'Create several profile versions, e.g. per proposal or target group',
      'Import an existing CV from PDF or Word',
      'Correction suggestions while typing',
      'Translate text between German and English, right below the field',
      'Link projects from hornet and describe your own contribution using STAR',
    ],
  },
];

const $ = (s) => document.querySelector(s);

function formatDate(iso) {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(getLang() === 'en' ? 'en-GB' : 'de-DE', { day: 'numeric', month: 'long', year: 'numeric' });
}

function releaseBlock(r) {
  return el('section', { class: 'release' },
    el('h3', {}, `v${r.version}`, r.date && el('time', { datetime: r.date, text: formatDate(r.date) })),
    el('ul', {}, (r[getLang()] ?? r.de).map((text) => el('li', { text }))));
}

export function initReleaseNotes() {
  const dialog = $('#release-notes');
  $('.app-version').textContent = `v${RELEASES[0].version}`;
  $('#btn-release-notes').addEventListener('click', () => {
    $('#release-list').replaceChildren(...RELEASES.map(releaseBlock));
    dialog.showModal();
  });
  $('#btn-release-close').addEventListener('click', () => dialog.close());
  // Klick neben das Fenster schließt es (der Inhalt füllt den Dialog ganz aus)
  dialog.addEventListener('click', (e) => { if (e.target === dialog) dialog.close(); });
}
