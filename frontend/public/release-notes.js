// Release Notes hinter dem Info-Symbol in der Kopfzeile.
//
// Neue Version: oben in RELEASES einen Block ergänzen. Der oberste Block
// bestimmt auch die Versionsnummer in der Kopfzeile.
//   { version: '0.2.0', date: '2027-01-15', de: ['…'], en: ['…'] }
// date (JJJJ-MM-TT) ist optional; fehlt en, erscheinen die deutschen Punkte.
import { getLang, locale } from './i18n.js';
import { $, closeable, el } from './dom.js';

const RELEASES = [
  {
    version: '0.2.0',
    date: '2026-12-23',
    de: [
      'hornet ist jetzt Teil von firefly: Projektreferenzen erfassen, filtern, merken und als Word-Steckbrief herunterladen, im eigenen Fenster „Projektreferenzen“',
      'Projektsuche im Profil und Projektreferenzen nutzen denselben Datenbestand, Änderungen sind sofort im Profil zu sehen',
      'Projektreferenzen nur grob ausfüllen und mit „Besser formulieren“ passende Formulierungen für das jeweilige Feld vorschlagen lassen',
      'Vorhandene Referenzen werden einmalig aus dem bisherigen hornet übernommen, Verknüpfungen bleiben erhalten',
    ],
    en: [
      'hornet is now part of firefly: record, filter and bookmark project references and download them as Word fact sheets, in their own “Project references” window (in German)',
      'The project search in your profile and the project references share the same data, changes show up in the profile right away',
      'Fill in project references roughly and let “Besser formulieren” suggest better wording for each field',
      'Existing references are copied once from the previous hornet application, links are kept',
    ],
  },
  {
    version: '0.1.0',
    de: [
      'Eigenes Profil im Europass-Format auf Deutsch und Englisch pflegen, mit Live-Vorschau des Lebenslaufs',
      'Lebenslauf drucken oder als PDF speichern',
      'Mehrere Profilversionen anlegen, z. B. je Angebot oder Zielgruppe',
      'Bisherigen Lebenslauf aus PDF oder Word importieren',
      'Korrekturvorschläge beim Tippen',
      'Ganzes Profil per Knopf auf Deutsch oder Englisch übersetzen, als ersten Vorschlag',
      'Projekte aus hornet verknüpfen und die Eigenleistung nach STAR beschreiben',
      'Datenmodell als ER-Diagramm ansehen und als YAML-Datei herunterladen',
    ],
    en: [
      'Maintain your own profile in the Europass format in German and English, with a live CV preview',
      'Print the CV or save it as PDF',
      'Create several profile versions, e.g. per proposal or target group',
      'Import an existing CV from PDF or Word',
      'Correction suggestions while typing',
      'Translate the whole profile to German or English with one click, as a first draft',
      'Link projects from hornet and describe your own contribution using STAR',
      'View the data model as an ER diagram and download it as a YAML file',
    ],
  },
];

function formatDate(iso) {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(locale(), { day: 'numeric', month: 'long', year: 'numeric' });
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
  closeable(dialog, $('#btn-release-close'));
}
