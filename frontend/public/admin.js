// Admin-Sicht: Liste aller Profile mit letzter Pflege, ein Klick zeigt den Lebenslauf (nur lesen).
// Dazu das Menü „Admin“ in der Kopfzeile. Ob jemand Admin ist, entscheidet der Profil-Service; hier wird nur das Menü ein- oder ausgeblendet.
import { api } from './api.js';
import { normalize } from './profile.js';
import { renderPreview } from './preview.js';
import { t, getLang, locale, otherLang } from './i18n.js';
import { $, closeable, el } from './dom.js';

function formatDate(iso) {
  if (!iso) return '–';
  return new Date(iso).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' });
}

const isEmpty = (cv) => !Object.keys(cv || {}).length || (!cv.personal?.firstName && !cv.personal?.lastName);

export function initAdmin() {
  const dialog = $('#admin');
  const body = $('#admin-body');
  let request = 0; // nur die jüngste Anfrage darf den Inhalt setzen

  async function show(title, detail, load) {
    const mine = ++request;
    $('#admin-title').textContent = title;
    $('#btn-admin-back').hidden = !detail;
    body.replaceChildren(el('p', { class: 'admin-note', text: t('Lade …') }));
    let content;
    try {
      content = await load();
    } catch (err) {
      content = el('p', { class: 'admin-note', role: 'alert', text: `${t('Konnte nicht geladen werden')}: ${err.message}` });
    }
    if (mine === request) body.replaceChildren(content);
  }

  function showProfile(row) {
    return show(row.name || row.ownerId, true, async () => {
      const doc = await api(`/admin/profiles/${encodeURIComponent(row.ownerId)}`);
      const lang = getLang();
      const cv = isEmpty(doc[lang]) ? doc[otherLang(lang)] : doc[lang];
      const sheet = el('article', { class: 'cv' });
      renderPreview(sheet, normalize(cv || {}));
      return el('div', {},
        el('p', { class: 'admin-note' },
          `${t('Zuletzt gepflegt')}: ${formatDate(doc.updatedAt)}`,
          row.versions > 1 && ` · ${t('Neueste von')} ${row.versions} ${t('Versionen')}`),
        sheet);
    });
  }

  function showList() {
    return show(t('Alle Profile'), false, async () => {
      const { profiles } = await api('/admin/profiles');
      if (!profiles.length) return el('p', { class: 'admin-note', text: t('Noch keine Profile gespeichert.') });
      return el('table', { class: 'admin-table' },
        el('thead', {}, el('tr', {}, ['Name', 'Kennung', 'Position', 'Zuletzt gepflegt'].map((h) => el('th', { scope: 'col', text: t(h) })))),
        el('tbody', {}, profiles.map((row) => el('tr', {},
          el('td', {},
            el('button', { type: 'button', class: 'link', text: row.name || row.ownerId, onclick: () => showProfile(row) }),
            row.versions > 1 && el('span', { class: 'admin-versions', title: t('Angezeigt wird die zuletzt gepflegte Version.'), text: `${row.versions} ${t('Versionen')}` })),
          el('td', { text: row.ownerId }),
          el('td', { text: row.jobTitle || '–' }),
          el('td', { text: formatDate(row.updatedAt) })))));
    });
  }

  // Menü schließen: nach der Auswahl, mit einem Klick daneben und mit Esc
  const menu = $('#admin-menu');
  document.addEventListener('click', (e) => { if (!e.target.closest('#admin-menu summary')) menu.open = false; });
  menu.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    menu.open = false;
    menu.querySelector('summary').focus();
  });
  $('#btn-admin').addEventListener('click', () => { dialog.showModal(); showList(); });
  $('#btn-admin-back').addEventListener('click', showList);
  closeable(dialog, $('#btn-admin-close'));
}

// Menü für Admins und Hinweis für nicht Angemeldete. Fehler meldet schon das Laden des Profils.
export async function showSession() {
  const s = await api('/session').catch(() => null);
  if (!s) return;
  $('#admin-menu').hidden = !s.admin;
  $('#login-link').href = s.loginUrl;
  $('#login-hint').hidden = Boolean(s.user) || !s.loginUrl;
}
