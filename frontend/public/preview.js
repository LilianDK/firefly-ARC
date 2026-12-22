import { SECTIONS, CEFR_LABELS } from './schema.js';
import { t, getLang, MONTHS } from './i18n.js';

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function fmtMonth(v) {
  if (!v) return '';
  const [y, m] = v.split('-');
  return m ? `${MONTHS[getLang()][Number(m) - 1]} ${y}` : y;
}

function period(it) {
  const from = fmtMonth(it.from);
  const to = it.current ? t('heute') : fmtMonth(it.to);
  if (from && to) return `${from} – ${to}`;
  if (from) return it.current ? `${t('seit')} ${from}` : from;
  if (to) return `${t('bis')} ${to}`;
  return '';
}

function safeUrl(u) {
  if (!u) return '';
  const url = /^[a-z][a-z0-9+.-]*:/i.test(u) ? u : `https://${u}`;
  return /^(https?|mailto|tel):/i.test(url) ? url : '';
}

function link(u, text) {
  const href = safeUrl(u);
  const label = esc(text || u.replace(/^https?:\/\//, '').replace(/\/$/, ''));
  return href ? `<a href="${esc(href)}" target="_blank" rel="noopener">${label}</a>` : label;
}

// Mehrzeiliger Text: ab zwei Zeilen als Aufzählung
function rich(text) {
  if (!text) return '';
  const lines = text.split('\n').map((l) => l.trim()).filter(Boolean);
  if (lines.length > 1) return `<ul>${lines.map((l) => `<li>${esc(l.replace(/^[-•*]\s*/, ''))}</li>`).join('')}</ul>`;
  return `<p>${esc(lines[0] || '')}</p>`;
}

const join = (parts, sep = ', ') => parts.filter(Boolean).join(sep);

function entry({ when, title, sub, meta, body }) {
  return `<div class="cv-entry">
    <div class="cv-when">${esc(when)}</div>
    <div class="cv-what">
      ${title ? `<div class="cv-entry-title">${title}</div>` : ''}
      ${sub ? `<div class="cv-entry-sub">${sub}</div>` : ''}
      ${meta ? `<div class="cv-entry-meta">${meta}</div>` : ''}
      ${body || ''}
    </div>
  </div>`;
}

function section(title, content) {
  if (!content || !content.trim()) return '';
  return `<section class="cv-section"><h2>${esc(t(title))}</h2>${content}</section>`;
}

const hasContent = (obj) => Object.entries(obj || {}).some(([k, v]) => !k.startsWith('__') && (Array.isArray(v) ? v.length : v));

// Eigenleistung in einem mit hornet verknüpften Projekt
function star(s = {}) {
  const rows = [['Situation', s.situation], ['Aufgabe', s.task], ['Vorgehen', s.action], ['Ergebnis', s.result]]
    .filter(([, text]) => text?.trim());
  if (!rows.length) return '';
  return `<dl class="cv-star">${rows.map(([label, text]) => `<dt>${esc(t(label))}</dt><dd>${rich(text)}</dd>`).join('')}</dl>`;
}

const RENDERERS = {
  work: (items) => items.map((it) => entry({
    when: period(it),
    title: esc(it.position),
    sub: esc(it.employer) + (it.city || it.country ? ` <span class="cv-place">${esc(join([it.city, it.country]))}</span>` : ''),
    body: rich(it.description),
  })).join(''),

  education: (items) => items.map((it) => entry({
    when: period(it),
    title: esc(it.qualification),
    sub: esc(it.organisation) + (it.city || it.country ? ` <span class="cv-place">${esc(join([it.city, it.country]))}</span>` : ''),
    meta: it.fieldOfStudy ? `${t('Fachrichtung')}: ${esc(it.fieldOfStudy)}` : '',
    body: (it.thesis ? `<p><em>${t('Abschlussarbeit')}:</em> ${esc(it.thesis)}</p>` : '') + rich(it.description),
  })).join(''),

  languages: (obj) => {
    let html = '';
    if (obj.motherTongues?.length) html += `<p class="cv-kv"><span>${t('Muttersprache(n)')}:</span> <strong>${esc(obj.motherTongues.join(', '))}</strong></p>`;
    const others = (obj.other || []).filter((l) => hasContent(l));
    if (others.length) {
      const cell = (v) => `<td title="${esc(t(CEFR_LABELS[v]) || '')}">${esc(v || '–')}</td>`;
      html += `<p class="cv-kv"><span>${t('Weitere Sprache(n)')}:</span></p>
      <table class="cv-lang">
        <thead>
          <tr><th rowspan="2"></th><th colspan="2">${t('Verstehen')}</th><th colspan="2">${getLang() === 'de' ? 'Sprechen' : 'Speaking'}</th><th>${t('Schreiben')}</th></tr>
          <tr><th>${t('Hören')}</th><th>${t('Lesen')}</th><th>${getLang() === 'de' ? 'Zusammen&shy;hängendes Sprechen' : t('Zusammenhängendes Sprechen')}</th><th>${t('An Gesprächen teilnehmen')}</th><th></th></tr>
        </thead>
        <tbody>
          ${others.map((l) => `<tr><th>${esc(l.language || '–')}</th>${cell(l.listening)}${cell(l.reading)}${cell(l.spokenProduction)}${cell(l.spokenInteraction)}${cell(l.writing)}</tr>
            ${l.certificate ? `<tr class="cv-lang-cert"><td></td><td colspan="5">${esc(l.certificate)}</td></tr>` : ''}`).join('')}
        </tbody>
      </table>
      <p class="cv-legend">${t('Niveaustufen: A1 und A2: Elementare Sprachverwendung – B1 und B2: Selbständige Sprachverwendung – C1 und C2: Kompetente Sprachverwendung (Gemeinsamer Europäischer Referenzrahmen für Sprachen)')}</p>`;
    }
    return html;
  },

  digitalSkills: (obj) => rich(obj.text),

  projects: (items) => items.map((it) => entry({
    when: period(it),
    title: esc(it.cvTitle || it.title),
    sub: join([esc(it.hornet?.customer), esc(it.role), it.link ? link(it.link) : ''], ' · '),
    // Die Beschreibung aus hornet ist deutsch, in der englischen Fassung entfällt sie
    body: (it.hornet && getLang() === 'de' ? rich(it.hornet.summary) : '') + rich(it.description) + star(it.star),
  })).join(''),

  publications: (items) => items.map((it) => entry({
    when: fmtMonth(it.date),
    title: esc(it.title),
    sub: join([esc(t(it.type)), esc(it.authors), esc(it.publisher)], ' · '),
    meta: it.link ? link(it.link) : '',
    body: rich(it.description),
  })).join(''),

  certificates: (items) => items.map((it) => entry({
    when: fmtMonth(it.date),
    title: esc(it.title),
    sub: esc(it.organisation),
    meta: join([it.validUntil ? `${t('gültig bis')} ${fmtMonth(it.validUntil)}` : '', it.link ? link(it.link) : ''], ' · '),
    body: rich(it.description),
  })).join(''),

  conferences: (items) => items.map((it) => entry({
    when: fmtMonth(it.date),
    title: esc(it.title),
    sub: join([esc(t(it.role)), esc(join([it.city, it.country]))], ' · '),
    body: rich(it.description),
  })).join(''),

  memberships: (items) => items.map((it) => entry({
    when: period(it),
    title: esc(it.organisation),
    sub: esc(it.role),
    body: rich(it.description),
  })).join(''),

  misc: (obj) => rich(obj.text),
};

function header(p) {
  const name = join([p.title, p.firstName, p.lastName], ' ');
  const facts = [
    p.nationality?.length && `<span><b>${t('Staatsangehörigkeit')}:</b> ${esc(p.nationality.join(', '))}</span>`,
  ].filter(Boolean);

  return `<header class="cv-header">
    ${p.photo ? `<img class="cv-photo" src="${esc(p.photo)}" alt="">` : ''}
    <div class="cv-id">
      <h1>${esc(name) || `<span class="cv-placeholder">${t('Vorname Nachname')}</span>`}</h1>
      ${p.jobTitle ? `<div class="cv-job">${esc(p.jobTitle)}</div>` : ''}
      ${facts.length ? `<div class="cv-facts">${facts.join('')}</div>` : ''}
    </div>
  </header>
  ${p.about ? `<section class="cv-section cv-about"><h2>${t('Über mich')}</h2>${rich(p.about)}</section>` : ''}`;
}

export function renderPreview(root, state) {
  let html = header(state.personal || {});
  for (const s of SECTIONS) {
    if (s.id === 'personal') continue;
    const data = state[s.id];
    if (s.kind === 'list') {
      const items = (data || []).filter(hasContent);
      if (items.length) html += section(s.title, RENDERERS[s.id](items));
    } else if (hasContent(data)) {
      html += section(s.title, RENDERERS[s.id](data));
    }
  }
  root.innerHTML = `<div class="cv-brand">${t('Lebenslauf')}</div>${html}`;
}
