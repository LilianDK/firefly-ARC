// Admin-Sicht: Liste aller Profile mit letzter Pflege, ein Klick zeigt den Lebenslauf (nur lesen).
// Ob jemand Admin ist, entscheidet der Profil-Service; hier wird nur der Knopf ein- oder ausgeblendet.
import { normalize } from './schema.js';
import { renderPreview } from './preview.js';
import { t, getLang } from './i18n.js';
import { el } from './dom.js';

const $ = (s) => document.querySelector(s);

function formatDate(iso) {
  if (!iso) return '–';
  return new Date(iso).toLocaleString(getLang() === 'en' ? 'en-GB' : 'de-DE', { dateStyle: 'medium', timeStyle: 'short' });
}

const isEmpty = (cv) => !Object.keys(cv || {}).length || (!cv.personal?.firstName && !cv.personal?.lastName);

export function initAdmin(api) {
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
      const cv = isEmpty(doc[lang]) ? doc[lang === 'de' ? 'en' : 'de'] : doc[lang];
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

  $('#btn-admin').addEventListener('click', () => { dialog.showModal(); showList(); });
  $('#btn-admin-back').addEventListener('click', showList);
  $('#btn-admin-close').addEventListener('click', () => dialog.close());
  // Klick neben das Fenster schließt es (der Inhalt füllt den Dialog ganz aus)
  dialog.addEventListener('click', (e) => { if (e.target === dialog) dialog.close(); });
}

// Knopf für Admins und Hinweis für nicht Angemeldete. Fehler meldet schon das Laden des Profils.
export async function showSession(api) {
  const s = await api('/session').catch(() => null);
  if (!s) return;
  $('#btn-admin').hidden = !s.admin;
  $('#login-link').href = s.loginUrl;
  $('#login-hint').hidden = Boolean(s.user) || !s.loginUrl;
}
