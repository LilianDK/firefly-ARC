// Europass-Lebenslauf: Abschnitte und Felder.
// Diese Beschreibung steuert Formular und Vorschau gleichermaßen.
// proof: true = Live-Korrekturvorschläge auch in diesem einzeiligen Feld oder Tag-Feld
// (mehrzeilige Felder haben sie immer). Nicht für Namen, Firmen, Orte und Links.

export const CEFR = ['', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'];

export const CEFR_LABELS = {
  A1: 'A1 – Anfänger',
  A2: 'A2 – Grundlegende Kenntnisse',
  B1: 'B1 – Fortgeschrittene Sprachverwendung',
  B2: 'B2 – Selbständige Sprachverwendung',
  C1: 'C1 – Fachkundige Sprachkenntnisse',
  C2: 'C2 – Annähernd muttersprachliche Kenntnisse',
};

export const ACADEMIC_TITLES = [
  '', 'Dr.', 'Dr. med.', 'Dr. rer. nat.', 'Dr. phil.', 'Dr. jur.', 'Dr.-Ing.', 'Dr. rer. pol.',
  'Prof.', 'Prof. Dr.', 'PD Dr.', 'Dipl.-Ing.', 'Dipl.-Kfm.', 'Dipl.-Inf.', 'Dipl.-Psych.', 'Mag.',
];

const place = [
  { key: 'city', label: 'Ort', type: 'text', half: true },
  { key: 'country', label: 'Land', type: 'text', half: true },
];

const period = [
  { key: 'from', label: 'Von', type: 'month', half: true },
  { key: 'to', label: 'Bis', type: 'month', half: true, disabledBy: 'current' },
  { key: 'current', label: 'Aktuell', type: 'checkbox' },
];

// Eigenleistung in einem mit hornet verknüpften Projekt (STAR-Prinzip)
export const STAR_FIELDS = [
  { key: 'situation', label: 'Situation', type: 'textarea', rows: 2, placeholder: 'In welcher Ausgangslage bist du dazugekommen?' },
  { key: 'task', label: 'Aufgabe (Task)', type: 'textarea', rows: 2, placeholder: 'Wofür warst du verantwortlich, was war dein Ziel?' },
  { key: 'action', label: 'Vorgehen (Action)', type: 'textarea', rows: 3, placeholder: 'Was hast du konkret selbst getan?' },
  { key: 'result', label: 'Ergebnis (Result)', type: 'textarea', rows: 2, placeholder: 'Was hat dein Beitrag bewirkt, möglichst messbar?' },
];

export const SECTIONS = [
  {
    id: 'personal',
    title: 'Persönliche Informationen',
    kind: 'object',
    open: true,
    fields: [
      { shared: true, key: 'photo', label: 'Foto', type: 'photo' },
      { shared: true, key: 'title', label: 'Akademischer Titel', type: 'combo', options: ACADEMIC_TITLES, half: true, placeholder: 'z. B. Dr.' },
      { key: 'jobTitle', label: 'Position / Berufsbezeichnung', type: 'text', proof: true, half: true, placeholder: 'z. B. Senior Data Scientist' },
      { shared: true, key: 'firstName', label: 'Vorname(n)', type: 'text', half: true, required: true },
      { shared: true, key: 'lastName', label: 'Nachname(n)', type: 'text', half: true, required: true },
      { key: 'nationality', label: 'Staatsangehörigkeit(en)', type: 'tags', proof: true, placeholder: 'Eingabe + Enter' },
      { key: 'about', label: 'Über mich', type: 'textarea', rows: 4 },
    ],
  },
  {
    id: 'work',
    title: 'Berufserfahrung',
    kind: 'list',
    itemLabel: 'Tätigkeit',
    summary: (it) => [it.position, it.employer].filter(Boolean).join(' – '),
    fields: [
      { key: 'position', label: 'Beruf oder Funktion', type: 'text', proof: true },
      { key: 'employer', label: 'Arbeitgeber', type: 'text' },
      ...place,
      ...period,
      { key: 'description', label: 'Wichtigste Tätigkeiten und Zuständigkeiten', type: 'textarea', rows: 4, hint: 'Jede Zeile wird in der Vorschau zu einem Aufzählungspunkt.' },
    ],
  },
  {
    id: 'education',
    title: 'Schul- und Berufsbildung',
    kind: 'list',
    itemLabel: 'Abschluss',
    summary: (it) => [it.qualification, it.organisation].filter(Boolean).join(' – '),
    fields: [
      { key: 'qualification', label: 'Bezeichnung der erworbenen Qualifikation', type: 'text', proof: true, placeholder: 'z. B. Master of Science Informatik' },
      { key: 'organisation', label: 'Bildungs- oder Ausbildungseinrichtung', type: 'text' },
      ...place,
      ...period,
      { key: 'fieldOfStudy', label: 'Studienfach / Fachrichtung', type: 'text', proof: true },
      { key: 'thesis', label: 'Titel der Abschlussarbeit', type: 'text', proof: true },
      { key: 'description', label: 'Hauptfächer / erworbene Kompetenzen', type: 'textarea', rows: 3 },
    ],
  },
  {
    id: 'languages',
    title: 'Sprachkenntnisse',
    kind: 'object',
    fields: [
      { key: 'motherTongues', label: 'Muttersprache(n)', type: 'tags', proof: true, placeholder: 'z. B. Deutsch + Enter' },
    ],
    sublists: [
      {
        key: 'other',
        title: 'Weitere Sprachen',
        itemLabel: 'Sprache',
        summary: (it) => it.language,
        fields: [
          { key: 'language', label: 'Sprache', type: 'text' },
          { key: 'listening', label: 'Hören', type: 'cefr', fifth: true },
          { key: 'reading', label: 'Lesen', type: 'cefr', fifth: true },
          { key: 'spokenProduction', label: 'Zusammenhängendes Sprechen', short: 'Sprechen', type: 'cefr', fifth: true },
          { key: 'spokenInteraction', label: 'An Gesprächen teilnehmen', short: 'Gespräch', type: 'cefr', fifth: true },
          { key: 'writing', label: 'Schreiben', type: 'cefr', fifth: true },
          { key: 'certificate', label: 'Zertifikat / Diplom', type: 'text', placeholder: 'z. B. TOEFL iBT 110, 2022' },
        ],
      },
    ],
  },
  {
    id: 'digitalSkills',
    title: 'Digitale Kompetenzen',
    kind: 'object',
    fields: [
      { key: 'text', label: 'Kompetenzen', type: 'textarea', rows: 4, placeholder: 'z. B. Python, SQL, Docker, MS Office', hint: 'Mehrere Zeilen werden in der Vorschau zu Aufzählungspunkten.' },
    ],
  },
  {
    id: 'projects',
    title: 'Projekte',
    kind: 'list',
    itemLabel: 'Projekt',
    hornet: true,   // Projekte aus hornet-ARC suchen und verknüpfen
    summary: (it) => it.cvTitle || it.title,
    fields: [
      { key: 'title', label: 'Projekttitel', type: 'text', proof: true },
      { key: 'role', label: 'Rolle', type: 'text', proof: true, half: true },
      { key: 'link', label: 'Link', type: 'url', half: true },
      ...period,
      { key: 'description', label: 'Beschreibung', type: 'textarea', rows: 3 },
    ],
  },
  {
    id: 'certificates',
    title: 'Zertifikate und Weiterbildungen',
    kind: 'list',
    itemLabel: 'Zertifikat',
    summary: (it) => it.title,
    fields: [
      { key: 'title', label: 'Bezeichnung', type: 'text' },
      { key: 'organisation', label: 'Ausstellende Stelle', type: 'text', half: true },
      { key: 'date', label: 'Datum', type: 'month', half: true },
      { key: 'validUntil', label: 'Gültig bis', type: 'month', half: true },
      { key: 'link', label: 'Link / Nachweis', type: 'url', half: true },
      { key: 'description', label: 'Beschreibung', type: 'textarea', rows: 2 },
    ],
  },
  {
    id: 'publications',
    title: 'Veröffentlichungen',
    kind: 'list',
    itemLabel: 'Veröffentlichung',
    summary: (it) => it.title,
    fields: [
      { key: 'title', label: 'Titel', type: 'text' },
      { key: 'type', label: 'Art', type: 'select', half: true, options: [['', '–'], ['Artikel', 'Artikel'], ['Buch', 'Buch'], ['Buchkapitel', 'Buchkapitel'], ['Konferenzbeitrag', 'Konferenzbeitrag'], ['Blogbeitrag', 'Blogbeitrag'], ['Sonstiges', 'Sonstiges']] },
      { key: 'date', label: 'Datum', type: 'month', half: true },
      { key: 'publisher', label: 'Verlag / Medium', type: 'text', half: true },
      { key: 'link', label: 'Link', type: 'url', half: true },
      { key: 'authors', label: 'Autor(en)', type: 'text' },
      { key: 'description', label: 'Beschreibung', type: 'textarea', rows: 2 },
    ],
  },
  {
    id: 'conferences',
    title: 'Konferenzen und Seminare',
    kind: 'list',
    itemLabel: 'Veranstaltung',
    summary: (it) => it.title,
    fields: [
      { key: 'title', label: 'Veranstaltung', type: 'text' },
      { key: 'role', label: 'Rolle', type: 'select', half: true, options: [['', '–'], ['Teilnahme', 'Teilnahme'], ['Vortrag', 'Vortrag'], ['Workshop-Leitung', 'Workshop-Leitung'], ['Organisation', 'Organisation'], ['Moderation', 'Moderation']] },
      { key: 'date', label: 'Datum', type: 'month', half: true },
      ...place,
      { key: 'description', label: 'Beschreibung / Thema', type: 'textarea', rows: 2 },
    ],
  },
  {
    id: 'memberships',
    title: 'Mitgliedschaften und Netzwerke',
    kind: 'list',
    itemLabel: 'Mitgliedschaft',
    summary: (it) => it.organisation,
    fields: [
      { key: 'organisation', label: 'Organisation / Netzwerk', type: 'text', half: true },
      { key: 'role', label: 'Funktion', type: 'text', proof: true, half: true },
      ...period,
      { key: 'description', label: 'Beschreibung', type: 'textarea', rows: 2 },
    ],
  },
  {
    id: 'misc',
    title: 'Sonstiges',
    kind: 'object',
    fields: [
      { key: 'text', label: 'Interessen und weitere Angaben', type: 'textarea', rows: 5, placeholder: 'z. B. besondere Interessen, gewünschte Weiterbildungen, Projekte, die dich interessieren', hint: 'Mehrere Zeilen werden in der Vorschau zu Aufzählungspunkten.' },
    ],
  },
];

export function emptyProfile() {
  const p = {};
  for (const s of SECTIONS) {
    if (s.kind === 'list') p[s.id] = [];
    else {
      p[s.id] = {};
      for (const sub of s.sublists || []) p[s.id][sub.key] = [];
    }
  }
  return p;
}

// Felder, die nicht mehr erfasst werden; beim nächsten Speichern entfernt
const REMOVED_PERSONAL = ['gender', 'dateOfBirth', 'placeOfBirth', 'street', 'postalCode', 'city', 'country',
  'email', 'phone', 'website', 'linkedin', 'otherProfiles'];
const REMOVED_WORK = ['department', 'sector', 'website'];
const REMOVED_EDUCATION = ['grade', 'eqfLevel', 'website'];

// Fehlende Abschnitte in einem aus der Datenbank geladenen Profil ergänzen
export function normalize(doc) {
  const base = emptyProfile();
  const out = { ...base, ...doc };
  if (out.personal) {
    out.personal = { ...out.personal };
    for (const k of REMOVED_PERSONAL) delete out.personal[k];
  }
  if (Array.isArray(out.work)) {
    out.work = out.work.map((it) => {
      const copy = { ...it };
      for (const k of REMOVED_WORK) delete copy[k];
      return copy;
    });
  }
  // Entfernte Abschnitte
  for (const k of ['skills', 'drivingLicence', 'awards', 'volunteering', 'references', 'hobbies']) delete out[k];
  // Digitale Kompetenzen: früher Schlagwörter + Zusatztext, jetzt ein Freitextfeld
  if (out.digitalSkills && (out.digitalSkills.skills || out.digitalSkills.description)) {
    const { skills, description, ...rest } = out.digitalSkills;
    const text = rest.text || [Array.isArray(skills) ? skills.join(', ') : '', description || ''].filter(Boolean).join('\n');
    out.digitalSkills = text ? { ...rest, text } : rest;
  }
  if (Array.isArray(out.education)) {
    out.education = out.education.map((it) => {
      const copy = { ...it };
      for (const k of REMOVED_EDUCATION) delete copy[k];
      return copy;
    });
  }
  for (const s of SECTIONS) {
    if (s.kind === 'list') {
      if (!Array.isArray(out[s.id])) out[s.id] = [];
    } else {
      out[s.id] = { ...base[s.id], ...(out[s.id] || {}) };
      for (const sub of s.sublists || []) {
        if (!Array.isArray(out[s.id][sub.key])) out[s.id][sub.key] = [];
      }
    }
  }
  return out;
}
