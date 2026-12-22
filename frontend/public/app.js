import { SECTIONS, emptyProfile, normalize } from './schema.js';
import { renderForm } from './form.js';
import { renderPreview } from './preview.js';
import { initTranslate } from './translate.js';
import { initVersions, loadVersions, setVersion, versionPath, versionsBusy, drawVersions } from './versions.js';
import { t, setLang, getLang } from './i18n.js';
import { showReadiness } from './status.js';
import { initAdmin, showSession } from './admin.js';
import { initProofread } from './proofread.js';
import { initFirefly } from './firefly.js';
import { initReleaseNotes } from './release-notes.js';
import { initHornet, isLinked, linkedItem, refreshLinked } from './hornet.js';

const $ = (s) => document.querySelector(s);
const formEl = $('#form');
const previewEl = $('#preview');
const statusEl = $('#status');

const LANGS = ['de', 'en'];
const SHARED_PERSONAL = SECTIONS.find((s) => s.id === 'personal').fields.filter((f) => f.shared).map((f) => f.key);

// Beide Sprachfassungen des eigenen Profils
let data = { de: emptyProfile(), en: emptyProfile() };
let saved = false;   // gibt es die geöffnete Version schon in der Datenbank?
let dirty = false;
let saving = false;

const other = (lang) => (lang === 'de' ? 'en' : 'de');
const cv = () => data[getLang()];

// ---------- Kleine Helfer für die lokale Ablage (darf fehlschlagen) ----------
function store(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(key);
    localStorage.setItem(key, value);
  } catch { /* privates Fenster o. Ä. */ }
  return null;
}

// Solange es keinen Login gibt, kann man zum Testen per ?user=<kennung> einen
// Mitarbeiter wählen. Mit App-Portal zählt nur dessen Anmeldung, der Header wird ignoriert.
const urlUser = new URLSearchParams(location.search).get('user');
if (urlUser) store('firefly-user', urlUser);
const userId = urlUser || store('firefly-user');

// ---------- API ----------
// Relative Pfade, damit die App auch unter einem Unterpfad wie /firefly/ läuft
async function api(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (userId) headers['X-User-Id'] = userId;
  const res = await fetch(`api${path}`, { headers, ...opts });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(typeof body.detail === 'string' ? body.detail : `Fehler ${res.status}`);
    err.status = res.status;
    err.detail = typeof body.detail === 'string' ? body.detail : '';
    if (res.status === 401) showSession(api); // Sitzung abgelaufen: Hinweis mit Link zur Anmeldung
    throw err;
  }
  return body;
}

// Interne Hilfsschlüssel (z. B. __k für Listeneinträge) nicht speichern
function serialize(obj) {
  return JSON.parse(JSON.stringify(obj, (k, v) => (k.startsWith('__') ? undefined : v)));
}

// ---------- Status ----------
let statusTimer;
function setStatus(text, kind = '') {
  statusEl.textContent = text;
  statusEl.className = `status ${kind}`;
  clearTimeout(statusTimer);
  if (kind === 'ok') statusTimer = setTimeout(updateStatus, 2500);
}

function updateStatus() {
  if (dirty) setStatus(t('Ungespeicherte Änderungen'), 'warn');
  else setStatus(saved ? t('Gespeichert') : t('Noch nicht gespeichert'));
}

// ---------- Darstellung ----------
let raf;
function refreshPreview() {
  cancelAnimationFrame(raf);
  raf = requestAnimationFrame(() => {
    renderPreview(previewEl, cv());
    updateBanner();
  });
}

function onChange() {
  dirty = true;
  refreshPreview();
  updateStatus();
}

// Name und Foto gelten für beide Sprachen
function onShared(key, value) {
  const target = data[other(getLang())].personal;
  if (value === undefined) delete target[key];
  else target[key] = structuredClone(value);
}

// Ein verknüpftes hornet-Projekt gehört auch in die andere Fassung, sofern sie schon gepflegt wird
// (eine leere Fassung bleibt leer, sie wird später als Ganzes übernommen)
function onLinked(project) {
  const target = data[other(getLang())];
  if (hasOwnContent(target) && !target.projects.some((it) => it.hornet?.id === project.id)) target.projects.push(linkedItem(project));
}

// Angaben zu verknüpften Projekten aus hornet auffrischen
async function syncHornet() {
  if (!await refreshLinked(() => LANGS.map((l) => data[l]))) return;
  refreshPreview();
  // Wer schon tippt, behält sein Feld; die Angaben erscheinen beim nächsten Neuaufbau
  if (!formEl.contains(document.activeElement)) renderForm(formEl, cv(), onChange, { onShared, onLinked });
}

// Hat eine Sprachfassung eigene Inhalte (über Name/Kontakt hinaus)?
function hasOwnContent(profile) {
  const filled = (v) => {
    if (Array.isArray(v)) return v.some(filled);
    if (v && typeof v === 'object') return Object.entries(v).some(([k, x]) => !k.startsWith('__') && filled(x));
    return v !== undefined && v !== null && v !== '' && v !== false;
  };
  return Object.entries(profile).some(([section, value]) => {
    if (section !== 'personal') return filled(value);
    return Object.entries(value).some(([k, x]) => !SHARED_PERSONAL.includes(k) && filled(x));
  });
}

function updateBanner() {
  $('#import-hint').hidden = importing || LANGS.some((l) => hasOwnContent(data[l]));
  const lang = getLang();
  const show = !hasOwnContent(data[lang]) && hasOwnContent(data[other(lang)]);
  $('#lang-banner').hidden = !show;
  if (!show) return;
  $('#lang-banner-text').textContent = t(lang === 'en' ? 'Die englische Fassung ist noch leer.' : 'Die deutsche Fassung ist noch leer.');
  $('#btn-copy-lang').textContent = t(lang === 'en'
    ? 'Inhalte aus der deutschen Fassung als Vorlage übernehmen'
    : 'Inhalte aus der englischen Fassung als Vorlage übernehmen');
}

function translateStatic() {
  document.documentElement.lang = getLang();
  document.querySelectorAll('[data-i18n]').forEach((n) => { n.textContent = t(n.dataset.i18n); });
  document.querySelectorAll('[data-i18n-title]').forEach((n) => { n.title = t(n.dataset.i18nTitle); });
  document.querySelectorAll('[data-i18n-aria]').forEach((n) => n.setAttribute('aria-label', t(n.dataset.i18nAria)));
  document.querySelectorAll('.lang-switch [data-lang]').forEach((b) => {
    b.setAttribute('aria-checked', String(b.dataset.lang === getLang()));
  });
  document.title = `firefly-ARC · ${t('Mein Profil')}`;
}

function render() {
  translateStatic();
  renderForm(formEl, cv(), onChange, { onShared, onLinked });
  renderPreview(previewEl, cv());
  updateBanner();
  updateStatus();
  drawVersions();
}

function switchLang(lang) {
  if (lang === getLang()) return;
  setLang(lang);
  store('firefly-lang', lang);
  render();
}

// ---------- Laden / Speichern ----------
async function load() {
  setStatus(t('Lade …'));
  try {
    await loadVersions();
    await openVersion();
  } catch (err) {
    render();
    setStatus(`${t('Profil konnte nicht geladen werden')}: ${t(err.message)}`, 'error');
  }
}

// Eine Version (ohne Angabe: die zuletzt geöffnete) laden und anzeigen.
// Schlägt das Laden fehl, bleibt die bisherige samt Eingaben stehen.
async function openVersion(id) {
  try {
    const doc = await api(versionPath(id));
    data = { de: normalize(doc.de || {}), en: normalize(doc.en || {}) };
    // Gemeinsame Angaben angleichen, falls eine Fassung sie noch nicht hat
    for (const key of SHARED_PERSONAL) {
      for (const lang of LANGS) {
        if (data[lang].personal[key] === undefined && data[other(lang)].personal[key] !== undefined) {
          data[lang].personal[key] = structuredClone(data[other(lang)].personal[key]);
        }
      }
    }
    saved = true;
  } catch (err) {
    // Nur das Standardprofil darf noch fehlen: dann leer beginnen
    if (err.status !== 404 || !versionPath(id).endsWith('/standard')) throw err;
    data = { de: emptyProfile(), en: emptyProfile() };
    saved = false;
  }
  dirty = false;
  if (id) setVersion(id);
  render();
  syncHornet();
}

async function save() {
  if (saving || versionsBusy()) return;
  saving = true;   // solange nicht die Version wechseln
  drawVersions();
  setStatus(t('Speichere …'));
  try {
    await api(versionPath(), { method: 'PUT', body: JSON.stringify(serialize(data)) });
    saved = true;
    dirty = false;
    setStatus(t('Gespeichert ✓'), 'ok');
  } catch (err) {
    setStatus(t(err.message), 'error');
  } finally {
    saving = false;
    drawVersions();
  }
}

// ---------- Lebenslauf importieren (Initial Load) ----------
let importing = false;

function startImport() {
  if (importing || versionsBusy()) return;
  const hasData = LANGS.some((l) => hasOwnContent(data[l]));
  if (hasData && !confirm(t('Der Import ersetzt die bisherigen Angaben in beiden Sprachen. Mit hornet verknüpfte Projekte bleiben erhalten. Fortfahren?'))) return;
  $('#import-file').click();
}

async function runImport(file) {
  importing = true;
  drawVersions();
  document.body.classList.add('importing');
  $('#btn-import').disabled = true;
  $('#import-hint').hidden = true;
  setStatus(t('Lebenslauf wird gelesen … das kann einige Minuten dauern'), 'warn');
  try {
    const form = new FormData();
    form.append('file', file);
    const headers = userId ? { 'X-User-Id': userId } : {};
    const res = await fetch('api/me/import', { method: 'POST', body: form, headers });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Fehler ${res.status}`);
    const next = { de: normalize(body.de || {}), en: normalize(body.en || {}) };
    // Ein vorhandenes Foto bleibt erhalten
    const photo = data.de.personal.photo || data.en.personal.photo;
    if (photo) for (const l of LANGS) next[l].personal.photo = photo;
    // Verknüpfte Projekte samt Eigenleistung auch
    for (const l of LANGS) next[l].projects.unshift(...data[l].projects.filter(isLinked));
    data = next;
    dirty = true;
    importing = false;
    render();
    setStatus(t('Import fertig: bitte prüfen und speichern'), 'warn');
  } catch (err) {
    importing = false;
    updateBanner();
    setStatus(`${t('Import fehlgeschlagen')}: ${err.message}`, 'error');
  } finally {
    importing = false;
    document.body.classList.remove('importing');
    $('#btn-import').disabled = false;
    drawVersions();
  }
}

// ---------- Events ----------
$('#btn-import').addEventListener('click', startImport);
$('#import-file').addEventListener('change', (e) => {
  const file = e.target.files[0];
  e.target.value = '';
  if (file) runImport(file);
});
$('#btn-save').addEventListener('click', save);
$('#btn-print').addEventListener('click', () => window.print());
document.querySelectorAll('.lang-switch [data-lang]').forEach((b) => {
  b.addEventListener('click', () => switchLang(b.dataset.lang));
});

$('#btn-copy-lang').addEventListener('click', () => {
  const lang = getLang();
  const source = serialize(data[other(lang)]);
  // Gemeinsame Angaben bleiben, alles andere kommt aus der anderen Fassung
  const personal = { ...source.personal, ...Object.fromEntries(SHARED_PERSONAL.filter((k) => data[lang].personal[k] !== undefined).map((k) => [k, data[lang].personal[k]])) };
  data[lang] = normalize({ ...source, personal });
  dirty = true;
  render();
});

document.addEventListener('keydown', (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
    e.preventDefault();
    save();
  }
});

window.addEventListener('beforeunload', (e) => {
  if (dirty) e.preventDefault();
});

// Umschalten Formular/Vorschau auf schmalen Bildschirmen
document.querySelectorAll('.pane-tabs .tab').forEach((tab) => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.pane-tabs .tab').forEach((x) => x.classList.toggle('active', x === tab));
    document.body.dataset.mobile = tab.dataset.show;
  });
});

// ---------- Start ----------
const versionKey = `firefly-version:${userId || ''}`;
initVersions({
  api,
  remember: (id) => store(versionKey, id),
  recall: () => store(versionKey),
  state: () => ({ saved, dirty, blocked: saving || importing }),
  content: () => serialize(data),
  open: openVersion,
  created: () => {
    saved = true;
    dirty = false;
    setStatus(t('Gespeichert ✓'), 'ok');
  },
});
setLang(store('firefly-lang') || (navigator.language?.startsWith('de') ? 'de' : 'en'));
initTranslate(api, store);
initProofread(api, store);
initHornet(api);
initAdmin(api);
showSession(api);
initFirefly();
initReleaseNotes();
load();
showReadiness(api);
