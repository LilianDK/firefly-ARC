// Sprache der Eingabe: steuert Beschriftungen im Formular und im Lebenslauf.
// Die Texte stehen im Code auf Deutsch; hier liegen die englischen Entsprechungen.

let lang = 'de';

export const getLang = () => lang;
export const setLang = (l) => { lang = l === 'en' ? 'en' : 'de'; };

export function t(text) {
  if (lang === 'de' || text == null) return text;
  return EN[text] ?? text;
}

const EN = {
  'firefly-ARC dient dazu, Mitarbeiterprofile im Europass-Format zu pflegen. Hier bearbeiten Sie Ihr eigenes Profil auf Deutsch und Englisch, rechts entsteht der Lebenslauf live zum Drucken oder als PDF. Eine Suche oder Liste über andere Profile gibt es nicht. Beim Import eines bisherigen Lebenslaufs (PDF oder Word) liest ein internes Sprachmodell das Dokument und füllt die Felder vor. Bitte prüfen Sie das Ergebnis vor dem Speichern. firefly-ARC ist ein Prototyp. Funktionen und gespeicherte Daten können sich noch ändern, deshalb ist ein langfristig stabiler Betrieb nicht garantiert. Die Anwendung läuft auf unserer internen Infrastruktur und unterliegt damit denselben Informationssicherheitsfreigaben wie unsere übrigen internen Anwendungen. Eine Anbindung an eine Public Cloud, wie beispielsweise an Copilot, besteht nicht.':
    'firefly-ARC is used to maintain employee profiles in the Europass format. Here you edit your own profile in German and English, while the CV builds live on the right for printing or as a PDF. There is no search or list of other profiles. When you import an existing CV (PDF or Word), an internal language model reads the document and pre-fills the fields. Please check the result before saving. firefly-ARC is a prototype. Features and stored data may still change, so long-term stable operation is not guaranteed. The application runs on our internal infrastructure and is therefore subject to the same information security approvals as our other internal applications. There is no connection to a public cloud, such as Copilot.',
  'Hell/Dunkel umschalten': 'Toggle light/dark mode',
  // Abschnitte
  'Persönliche Informationen': 'Personal information',
  'Berufserfahrung': 'Work experience',
  'Schul- und Berufsbildung': 'Education and training',
  'Sprachkenntnisse': 'Language skills',
  'Weitere Sprachen': 'Other languages',
  'Digitale Kompetenzen': 'Digital skills',
  'Projekte': 'Projects',
  'Veröffentlichungen': 'Publications',
  'Zertifikate und Weiterbildungen': 'Certificates and training courses',
  'Konferenzen und Seminare': 'Conferences and seminars',
  'Mitgliedschaften und Netzwerke': 'Memberships and networks',
  'Über mich': 'About me',

  // Listeneinträge
  'Tätigkeit': 'position',
  'Abschluss': 'qualification',
  'Sprache': 'Language',
  'Projekt': 'project',
  'Veröffentlichung': 'publication',
  'Zertifikat': 'certificate',
  'Veranstaltung': 'Event',
  'Mitgliedschaft': 'membership',

  // Felder
  'Foto': 'Photo',
  'Akademischer Titel': 'Academic title',
  'Position / Berufsbezeichnung': 'Position / job title',
  'Vorname(n)': 'First name(s)',
  'Nachname(n)': 'Last name(s)',
  'Staatsangehörigkeit(en)': 'Nationality(-ies)',
  'E-Mail': 'Email',
  'Telefon': 'Phone',
  'Website': 'Website',
  'LinkedIn': 'LinkedIn',
  'Weitere Profile (z. B. GitHub, Xing)': 'Other profiles (e.g. GitHub, Xing)',
  'Beruf oder Funktion': 'Occupation or position held',
  'Arbeitgeber': 'Employer',
  'Ort': 'City',
  'Land': 'Country',
  'Von': 'From',
  'Bis': 'To',
  'Aktuell': 'Ongoing',
  'Wichtigste Tätigkeiten und Zuständigkeiten': 'Main activities and responsibilities',
  'Bezeichnung der erworbenen Qualifikation': 'Title of qualification awarded',
  'Bildungs- oder Ausbildungseinrichtung': 'Education or training organisation',
  'Studienfach / Fachrichtung': 'Field(s) of study',
  'Titel der Abschlussarbeit': 'Final thesis',
  'Hauptfächer / erworbene Kompetenzen': 'Main subjects / skills acquired',
  'Muttersprache(n)': 'Mother tongue(s)',
  'Hören': 'Listening',
  'Lesen': 'Reading',
  'Zusammenhängendes Sprechen': 'Spoken production',
  'An Gesprächen teilnehmen': 'Spoken interaction',
  'Sprechen': 'Production',
  'Gespräch': 'Interaction',
  'Schreiben': 'Writing',
  'Zertifikat / Diplom': 'Certificate / diploma',
  'Kompetenzen': 'Skills',
  'Projekttitel': 'Project title',
  'Rolle': 'Role',
  'Link': 'Link',
  'Beschreibung': 'Description',
  'Titel': 'Title',
  'Art': 'Type',
  'Datum': 'Date',
  'Verlag / Medium': 'Publisher / medium',
  'Autor(en)': 'Author(s)',
  'Bezeichnung': 'Title',
  'Ausstellende Stelle': 'Issuing organisation',
  'Gültig bis': 'Valid until',
  'Link / Nachweis': 'Link / proof',
  'Beschreibung / Thema': 'Description / topic',
  'Organisation / Netzwerk': 'Organisation / network',
  'Funktion': 'Role',

  // Auswahlwerte
  'Artikel': 'Article',
  'Buch': 'Book',
  'Buchkapitel': 'Book chapter',
  'Konferenzbeitrag': 'Conference paper',
  'Blogbeitrag': 'Blog post',
  'Sonstiges': 'Other',
  'Teilnahme': 'Attendee',
  'Vortrag': 'Speaker',
  'Workshop-Leitung': 'Workshop lead',
  'Organisation': 'Organiser',
  'Moderation': 'Moderator',

  // Platzhalter und Hinweise
  'Eingabe + Enter': 'Type + Enter',
  'URL + Enter': 'URL + Enter',
  'z. B. Deutsch + Enter': 'e.g. German + Enter',
  'z. B. Dr.': 'e.g. Dr.',
  'z. B. Master of Science Informatik': 'e.g. Master of Science in Computer Science',
  'z. B. Python, SQL, Docker, MS Office': 'e.g. Python, SQL, Docker, MS Office',
  'z. B. Senior Data Scientist': 'e.g. Senior Data Scientist',
  'z. B. TOEFL iBT 110, 2022': 'e.g. TOEFL iBT 110, 2022',
  'Jede Zeile wird in der Vorschau zu einem Aufzählungspunkt.': 'Each line becomes a bullet point in the preview.',
  'Mehrere Zeilen werden in der Vorschau zu Aufzählungspunkten.': 'Multiple lines become bullet points in the preview.',

  // Oberfläche
  'Mein Profil': 'My profile',
  'Eingabesprache': 'Input language',
  'Speichern': 'Save',
  'Speichern (Strg+S)': 'Save (Ctrl+S)',
  'Drucken / PDF': 'Print / PDF',
  'Lebenslauf drucken oder als PDF speichern': 'Print the CV or save it as PDF',
  'Formular': 'Form',
  'Vorschau': 'Preview',
  'Gespeichert': 'Saved',
  'Gespeichert ✓': 'Saved ✓',
  'Speichere …': 'Saving …',
  'Ungespeicherte Änderungen': 'Unsaved changes',
  'Noch nicht gespeichert': 'Not saved yet',
  'Lade …': 'Loading …',
  'Profil konnte nicht geladen werden': 'Profile could not be loaded',
  'Die deutsche Fassung ist noch leer.': 'The German version is still empty.',
  'Die englische Fassung ist noch leer.': 'The English version is still empty.',
  'Inhalte aus der englischen Fassung als Vorlage übernehmen': 'Copy content from the English version as a starting point',
  'Inhalte aus der deutschen Fassung als Vorlage übernehmen': 'Copy content from the German version as a starting point',
  'Name und Foto gelten für beide Sprachen.': 'Name and photo apply to both languages.',
  'Lebenslauf importieren': 'Import CV',
  'PDF oder Word-Datei hochladen und das Profil automatisch befüllen': 'Upload a PDF or Word file and fill in the profile automatically',
  'Noch kein Profil?': 'No profile yet?',
  'Lade deinen bisherigen Lebenslauf als PDF oder Word-Datei hoch, die Felder werden automatisch ausgefüllt.': 'Upload your existing CV as a PDF or Word file and the fields will be filled in automatically.',
  'Der Import ersetzt die bisherigen Angaben in beiden Sprachen. Fortfahren?': 'The import replaces the current entries in both languages. Continue?',
  'Lebenslauf wird gelesen … das kann einige Minuten dauern': 'Reading CV … this can take a few minutes',
  'Import fertig: bitte prüfen und speichern': 'Import done: please review and save',
  'Import fehlgeschlagen': 'Import failed',

  // Formular-Bedienung
  'Neuer Eintrag': 'New entry',
  'hinzufügen': 'add',
  'Nach oben': 'Move up',
  'Nach unten': 'Move down',
  'Eintrag entfernen': 'Remove entry',
  'Eintrag entfernen?': 'Remove entry?',
  'Entfernen': 'Remove',
  'Kein Foto': 'No photo',
  'Foto wählen …': 'Choose photo …',
  'Das Bild konnte nicht gelesen werden.': 'The image could not be read.',

  // GER-Stufen
  'A1 – Anfänger': 'A1 – Beginner',
  'A2 – Grundlegende Kenntnisse': 'A2 – Elementary',
  'B1 – Fortgeschrittene Sprachverwendung': 'B1 – Intermediate',
  'B2 – Selbständige Sprachverwendung': 'B2 – Upper intermediate',
  'C1 – Fachkundige Sprachkenntnisse': 'C1 – Advanced',
  'C2 – Annähernd muttersprachliche Kenntnisse': 'C2 – Proficient',

  // Lebenslauf
  'Lebenslauf': 'Curriculum vitae',
  'Vorname Nachname': 'First name Last name',
  'heute': 'present',
  'seit': 'since',
  'bis': 'until',
  'gültig bis': 'valid until',
  'Fachrichtung': 'Field of study',
  'Abschlussarbeit': 'Thesis',
  'Staatsangehörigkeit': 'Nationality',
  'Weitere Sprache(n)': 'Other language(s)',
  'Verstehen': 'Understanding',
  'Niveaustufen: A1 und A2: Elementare Sprachverwendung – B1 und B2: Selbständige Sprachverwendung – C1 und C2: Kompetente Sprachverwendung (Gemeinsamer Europäischer Referenzrahmen für Sprachen)':
    'Levels: A1 and A2: Basic user – B1 and B2: Independent user – C1 and C2: Proficient user (Common European Framework of Reference for Languages)',
};

export const MONTHS = {
  de: ['Jan.', 'Feb.', 'März', 'Apr.', 'Mai', 'Juni', 'Juli', 'Aug.', 'Sep.', 'Okt.', 'Nov.', 'Dez.'],
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
};
