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
    version: '0.9.0',
    date: '2027-01-01',
    de: [
      'Projektreferenzen: Unter „Alle exportieren“ lassen sich alle Referenzen als Tabelle (ODS für LibreOffice und Excel) oder als YAML herunterladen',
      'Mein Profil: Den Lebenslauf gibt es unter „Herunterladen“ jetzt auch als YAML, zum Weiterverarbeiten mit anderen Programmen. Das Foto ist darin nicht enthalten',
    ],
    en: [
      'Project references: under “Export all”, all references can be downloaded as a spreadsheet (ODS for LibreOffice and Excel) or as YAML',
      'My profile: under “Download”, the CV is now also available as YAML for processing in other programs. It does not contain the photo',
    ],
  },
  {
    version: '0.8.2',
    date: '2027-01-01',
    de: ['Admins blenden ihre Funktionen jetzt mit dem Schalter „Admin-Modus“ in der Kopfzeile ein und aus. Zu Beginn ist er aus'],
    en: ['Admins now show and hide their functions with the switch “Admin mode” at the top. It is off at first'],
  },
  {
    version: '0.8.1',
    date: '2027-01-01',
    de: ['Neue Referenz: Das Feld „Informationsquelle“ zeigt jetzt immer alle Kürzel. Bisher fehlten in der Liste alle, die nicht zum vorausgefüllten Kürzel passten. Ein neues Kürzel lässt sich über „Anderes Kürzel …“ eintippen'],
    en: ['New reference: the field “Information source” now always lists all codes. Previously, codes that did not match the pre-filled one were missing from the list. A new code can be typed in via “Other code …”'],
  },
  {
    version: '0.8.0',
    date: '2027-01-01',
    de: [
      'Datenpflege der Projektreferenzen: Weitere Abteilungskürzel lassen sich anlegen, auch wenn noch keine Referenz sie verwendet. Sie stehen dann im Formular zur Wahl. Unbenutzte Kürzel lassen sich löschen',
      'Admins können den Namen des Feldes „Informationsquelle“ jetzt direkt in der Datenpflege ändern, auf Deutsch und Englisch',
    ],
    en: [
      'Data maintenance of the project references: additional department codes can be added even if no reference uses them yet. They are then available in the form. Unused codes can be deleted',
      'Admins can now change the name of the field “Information source” directly in the data maintenance, in German and English',
    ],
  },
  {
    version: '0.7.0',
    date: '2027-01-01',
    de: ['Mein Profil: Der Lebenslauf lässt sich oben rechts unter „Herunterladen“ direkt als PDF oder ODT (LibreOffice, Word) speichern. Auch „Drucken“ steht jetzt dort'],
    en: ['My profile: under “Download” at the top right, the CV can be saved directly as PDF or ODT (LibreOffice, Word). “Print” is now there as well'],
  },
  {
    version: '0.6.2',
    date: '2027-01-01',
    de: ['Korrekturvorschläge, Übersetzung und „Besser formulieren“ brechen nicht mehr ab, wenn das Sprachmodell länger braucht, zum Beispiel weil gerade ein Lebenslauf importiert wird'],
    en: ['Correction suggestions, translation and “Besser formulieren” no longer fail when the language model takes longer, for example because a CV is being imported'],
  },
  {
    version: '0.6.1',
    date: '2027-01-01',
    de: ['Mein Profil: Für die Übersetzung gibt es jetzt zwei Knöpfe, auf Deutsch und auf Englisch, unabhängig von der oben rechts gewählten Sprache. Vorhandene Angaben werden erst nach Rückfrage ersetzt'],
    en: ['My profile: there are now two buttons for the translation, to German and to English, regardless of the language selected at the top right. Existing content is only replaced after you confirm'],
  },
  {
    version: '0.6.0',
    date: '2027-01-01',
    de: ['Mein Profil: Ein Klick auf „Europass-Format“ in der Einleitung erklärt, was Europass ist und welche Vorteile das Format hat'],
    en: ['My profile: clicking “Europass format” in the introduction explains what Europass is and what the benefits of the format are'],
  },
  {
    version: '0.5.0',
    date: '2027-01-01',
    de: [
      'Admins haben in der Kopfzeile ein eigenes Menü „Admin“. Unter „Bezeichnungen und Listen“ pflegen sie die Feldnamen der Projektreferenzen sowie Klassifizierungen, Themen und KRITIS-Sektoren auf Deutsch und Englisch',
      'Wird ein Listeneintrag umbenannt, ändert er sich in allen Referenzen. Einträge lassen sich hinzufügen, sortieren und ausblenden',
      'Projektreferenzen: Den SharePoint-Link gibt es nicht mehr',
    ],
    en: [
      'Admins have their own menu “Admin” in the header. Under “Labels and lists” they maintain the field names of the project references as well as classifications, topics and critical infrastructure sectors in German and English',
      'When a list entry is renamed, it changes in all references. Entries can be added, sorted and hidden',
      'Project references: the SharePoint link no longer exists',
    ],
  },
  {
    version: '0.4.3',
    date: '2027-01-01',
    de: ['Import eines Lebenslaufs: Bricht der Server des Sprachmodells eine lange Anfrage ab, geht es automatisch in kürzeren Abschnitten weiter. Fehlermeldungen nennen jetzt den genauen Grund'],
    en: ['CV import: if the language model server cuts off a long request, the import automatically continues in shorter sections. Error messages now state the exact reason'],
  },
  {
    version: '0.4.2',
    date: '2027-01-01',
    de: ['Projektreferenzen: Wird das Formular während des Auslesens eines Dokuments geschlossen oder gewechselt, landet das Ergebnis nicht mehr in einer anderen Referenz und damit auch nicht in verknüpften Profilen'],
    en: ['Project references: if the form is closed or switched while a document is being read, the result no longer ends up in another reference, and so no longer in linked profiles'],
  },
  {
    version: '0.4.1',
    date: '2027-01-01',
    de: ['Der Import eines Lebenslaufs und das Auslesen von Dokumenten brechen nicht mehr mit „Fehler 504“ ab, wenn das Sprachmodell länger braucht'],
    en: ['Importing a CV and reading documents no longer fail with “Fehler 504” when the language model takes longer'],
  },
  {
    version: '0.4.0',
    date: '2026-12-31',
    de: [
      'Texte der Projektreferenzen gibt es jetzt auf Deutsch und Englisch. Wer einen Text in einer Sprache ändert, überschreibt damit die andere Fassung, das Sprachmodell übersetzt im Hintergrund',
      'Ist kein Modell erreichbar, steht am Text „Übersetzung ausstehend“, und die Übersetzung wird nachgeholt',
      'Der Steckbrief zeigt unter „Übersetzungen“ zu jeder Übersetzung Quelle, Richtung, Zeitpunkt, Modell, Version der Anweisung und Person',
      'Mein Profil: Unter „Bisherige Übersetzungen“ steht, wann welches Modell den Lebenslauf in welche Richtung übersetzt hat. Texte werden dabei nicht gespeichert',
    ],
    en: [
      'Texts of the project references are now available in German and English. Whoever changes a text in one language overwrites the other version, and the language model translates in the background',
      'If no model can be reached, the text is marked “Translation pending”, and the translation is caught up on later',
      'Under “Translations”, the fact sheet shows source, direction, time, model, prompt version and person of every translation',
      'My profile: “Previous translations” shows when which model translated the CV in which direction. No texts are stored for this',
    ],
  },
  {
    version: '0.3.0',
    date: '2026-12-31',
    de: ['Der Sprachknopf DE/EN steht jetzt auch über den Projektreferenzen: Das ganze Fenster gibt es auf Deutsch und Englisch, mit Zahlen und Daten in der passenden Schreibweise'],
    en: ['The DE/EN language button is now also available for the project references: the whole window comes in German and English, with numbers and dates written accordingly'],
  },
  {
    version: '0.2.2',
    date: '2026-12-30',
    de: ['Oben auf jeder Seite steht jetzt der Hinweis, dass firefly-ARC ein Prototyp ist und gerade nutzerzentrierte Tests laufen'],
    en: ['A notice at the top of every page now says that firefly-ARC is a prototype and that user-centred tests are under way'],
  },
  {
    version: '0.2.1',
    date: '2026-12-24',
    de: ['Das Info-Symbol in der Kopfzeile ist jetzt genauso hoch wie die Versionsnummer und steht auf derselben Linie'],
    en: ['The info icon in the header is now as tall as the version number and sits on the same line'],
  },
  {
    version: '0.2.0',
    date: '2026-12-23',
    de: [
      'hornet ist jetzt Teil von firefly: Projektreferenzen erfassen, filtern, merken und als Word-Steckbrief herunterladen, im eigenen Fenster „Projektreferenzen“',
      'Projektsuche im Profil und Projektreferenzen nutzen denselben Datenbestand, Änderungen sind sofort im Profil zu sehen',
      'Projektreferenzen nur grob ausfüllen und mit „Besser formulieren“ passende Formulierungen für das jeweilige Feld vorschlagen lassen',
      'Vorhandene Referenzen werden einmalig aus dem bisherigen hornet übernommen, Verknüpfungen bleiben erhalten',
      'Ganzes Profil per Knopf auf Deutsch oder Englisch übersetzen, als ersten Vorschlag',
      'Datenmodell als ER-Diagramm ansehen und als YAML-Datei herunterladen',
    ],
    en: [
      'hornet is now part of firefly: record, filter and bookmark project references and download them as Word fact sheets, in their own “Project references” window (in German)',
      'The project search in your profile and the project references share the same data, changes show up in the profile right away',
      'Fill in project references roughly and let “Besser formulieren” suggest better wording for each field',
      'Existing references are copied once from the previous hornet application, links are kept',
      'Translate the whole profile to German or English with one click, as a first draft',
      'View the data model as an ER diagram and download it as a YAML file',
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
      'Projekte aus hornet verknüpfen und die Eigenleistung nach STAR beschreiben',
      'Abschnitt „Sonstiges“ für besondere Interessen, Weiterbildungs- und Projektwünsche',
      'Mit Anmeldung über das App-Portal sieht jede Person nur das eigene Profil, Admins können alle Profile lesen',
      'Ein kleines Glühwürmchen fliegt der Maus hinterher',
    ],
    en: [
      'Maintain your own profile in the Europass format in German and English, with a live CV preview',
      'Print the CV or save it as PDF',
      'Create several profile versions, e.g. per proposal or target group',
      'Import an existing CV from PDF or Word',
      'Correction suggestions while typing',
      'Link projects from hornet and describe your own contribution using STAR',
      '“Other” section for special interests, training and project wishes',
      'When signed in via the App Portal, everyone sees only their own profile, admins can read all profiles',
      'A little firefly follows your mouse',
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
