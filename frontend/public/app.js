// Einstieg: hält das geöffnete Profil, zeigt Formular und Vorschau, lädt, speichert und importiert.
import { api, onUnauthorized, upload, userId } from './api.js';
import { $ } from './dom.js';
import { store } from './storage.js';
import { LANGS, t, setLang, getLang, otherLang } from './i18n.js';
import { SHARED_PERSONAL, emptyProfile, hasOwnContent, normalize, serialize } from './profile.js';
import { renderForm } from './form.js';
import { renderPreview } from './preview.js';
import { drawTranslate, forgetTranslation, initTranslate, translating } from './translate.js';
import { initVersions, loadVersions, setVersion, versionPath, versionsBusy, drawVersions } from './versions.js';
import { showReadiness } from './status.js';
import { initAdmin, showSession } from './admin.js';
import { initProofread } from './proofread.js';
import { initFirefly } from './firefly.js';
import { initDataModel } from './data-model.js';
import { initReleaseNotes } from './release-notes.js';
import { currentView, drawTitle, initViews } from './views.js';
import { saveReference, showReferences } from './hornet/view.js';
import { isLinked, linkedItem, refreshLinked } from './hornet.js';

const formEl = $('#form');
const previewEl = $('#preview');
const statusEl = $('#status');

// Beide Sprachfassungen des eigenen Profils
const emptyData = () => ({ de: emptyProfile(), en: emptyProfile() });
const normalizeData = (doc) => ({ de: normalize(doc.de || {}), en: normalize(doc.en || {}) });
let data = emptyData();
let saved = false;   // gibt es die geöffnete Version schon in der Datenbank?
let dirty = false;
let saving = false;
let importing = false;

const cv = () => data[getLang()];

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
    drawTranslate();
  });
}

function onChange() {
  dirty = true;
  refreshPreview();
  updateStatus();
}

// Name und Foto gelten für beide Sprachen
function onShared(key, value) {
  const target = data[otherLang()].personal;
  if (value === undefined) delete target[key];
  else target[key] = structuredClone(value);
}

// Ein verknüpftes hornet-Projekt gehört auch in die andere Fassung, sofern sie schon gepflegt wird
// (eine leere Fassung bleibt leer, sie wird später als Ganzes übernommen)
function onLinked(project) {
  const target = data[otherLang()];
  if (hasOwnContent(target) && !target.projects.some((it) => it.hornet?.id === project.id)) target.projects.push(linkedItem(project));
}

const drawForm = () => renderForm(formEl, cv(), onChange, { onShared, onLinked });

// Angaben zu verknüpften Projekten aus hornet auffrischen
async function syncHornet() {
  if (!await refreshLinked(() => LANGS.map((l) => data[l]))) return;
  refreshPreview();
  // Wer schon tippt, behält sein Feld; die Angaben erscheinen beim nächsten Neuaufbau
  if (!formEl.contains(document.activeElement)) drawForm();
}

function updateBanner() {
  $('#import-hint').hidden = importing || anyContent();
  const lang = getLang();
  const show = !hasOwnContent(data[lang]) && hasOwnContent(data[otherLang(lang)]);
  $('#lang-banner').hidden = !show;
  if (!show) return;
  $('#lang-banner-text').textContent = t(lang === 'en' ? 'Die englische Fassung ist noch leer.' : 'Die deutsche Fassung ist noch leer.');
  $('#btn-copy-lang').textContent = t(lang === 'en'
    ? 'Inhalte aus der deutschen Fassung als Vorlage übernehmen'
    : 'Inhalte aus der englischen Fassung als Vorlage übernehmen');
}

const anyContent = () => LANGS.some((l) => hasOwnContent(data[l]));

function translateStatic() {
  document.documentElement.lang = getLang();
  document.querySelectorAll('[data-i18n]').forEach((n) => { n.textContent = t(n.dataset.i18n); });
  document.querySelectorAll('[data-i18n-title]').forEach((n) => { n.title = t(n.dataset.i18nTitle); });
  document.querySelectorAll('[data-i18n-alt]').forEach((n) => { n.alt = t(n.dataset.i18nAlt); });
  document.querySelectorAll('[data-i18n-aria]').forEach((n) => n.setAttribute('aria-label', t(n.dataset.i18nAria)));
  document.querySelectorAll('.lang-switch [data-lang]').forEach((b) => {
    b.setAttribute('aria-checked', String(b.dataset.lang === getLang()));
  });
  drawTitle();
}

function render() {
  translateStatic();
  drawForm();
  renderPreview(previewEl, cv());
  updateBanner();
  updateStatus();
  drawVersions();
  drawTranslate();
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
    data = normalizeData(doc);
    // Gemeinsame Angaben angleichen, falls eine Fassung sie noch nicht hat
    for (const key of SHARED_PERSONAL) {
      for (const lang of LANGS) {
        if (data[lang].personal[key] === undefined && data[otherLang(lang)].personal[key] !== undefined) {
          data[lang].personal[key] = structuredClone(data[otherLang(lang)].personal[key]);
        }
      }
    }
    saved = true;
  } catch (err) {
    // Nur das Standardprofil darf noch fehlen: dann leer beginnen
    if (err.status !== 404 || !versionPath(id).endsWith('/standard')) throw err;
    data = emptyData();
    saved = false;
  }
  dirty = false;
  forgetTranslation();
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
function startImport() {
  if (importing || translating() || versionsBusy()) return;
  if (anyContent() && !confirm(t('Der Import ersetzt die bisherigen Angaben in beiden Sprachen. Mit hornet verknüpfte Projekte bleiben erhalten. Fortfahren?'))) return;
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
    const next = normalizeData(await upload('/me/import', file));
    // Ein vorhandenes Foto bleibt erhalten
    const photo = data.de.personal.photo || data.en.personal.photo;
    if (photo) for (const l of LANGS) next[l].personal.photo = photo;
    // Verknüpfte Projekte samt Eigenleistung auch
    for (const l of LANGS) next[l].projects.unshift(...data[l].projects.filter(isLinked));
    data = next;
    forgetTranslation();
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
  const source = serialize(data[otherLang(lang)]);
  // Gemeinsame Angaben bleiben, alles andere kommt aus der anderen Fassung
  const own = data[lang].personal;
  const shared = Object.fromEntries(SHARED_PERSONAL.filter((k) => own[k] !== undefined).map((k) => [k, own[k]]));
  data[lang] = normalize({ ...source, personal: { ...source.personal, ...shared } });
  dirty = true;
  render();
});

document.addEventListener('keydown', (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
    e.preventDefault();
    if (currentView() === 'referenzen') saveReference();
    else save();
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
  remember: (id) => store(versionKey, id),
  recall: () => store(versionKey),
  state: () => ({ saved, dirty, blocked: saving || importing || translating() }),
  content: () => serialize(data),
  open: openVersion,
  created: () => {
    saved = true;
    dirty = false;
    setStatus(t('Gespeichert ✓'), 'ok');
  },
});
setLang(store('firefly-lang') || (navigator.language?.startsWith('de') ? 'de' : 'en'));
onUnauthorized(showSession);   // Hinweis mit Link zur Anmeldung
initTranslate({
  data: () => data,
  blocked: () => saving || importing || versionsBusy(),
  apply: (lang, profile) => {
    data[lang] = profile;
    dirty = true;
    render();
  },
  changed: () => {
    $('#btn-import').disabled = translating();
    drawVersions();
    drawTranslate();
  },
});
initProofread();
initAdmin();
showSession();
initFirefly();
initDataModel();
initReleaseNotes();
// Nach Änderungen an den Referenzen zeigt das Profil beim Zurückwechseln den neuen Stand
initViews({ profil: syncHornet, referenzen: showReferences });
load();
showReadiness();
