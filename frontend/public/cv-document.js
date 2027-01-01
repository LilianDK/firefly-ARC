// Lebenslauf herunterladen: liest die Vorschau (preview.js) aus und lässt den Service daraus eine Datei machen.
// So steht in PDF und ODT genau das, was die Vorschau zeigt. Aufbau der Daten: app/lebenslauf/models.py.
import { download } from './api.js';
import { cvData } from './cv-data.js';
import { saveFile } from './dom.js';
import { getLang, t } from './i18n.js';
import { renderPreview } from './preview.js';

const clean = (text) => text.replace(/\s+/g, ' ');

/** Text eines Elements in Stücke gleicher Auszeichnung zerlegen. */
function runs(root) {
  const found = [];
  const walk = (node, style) => {
    if (node.nodeType === Node.TEXT_NODE) {
      const text = clean(node.data);
      if (text) found.push({ ...style, text });
      return;
    }
    const next = { ...style };
    if (node.matches('b, strong')) next.bold = true;
    if (node.matches('em')) next.italic = true;
    if (node.matches('a')) next.href = node.getAttribute('href');
    if (node.matches('.cv-place, .cv-kv > span')) next.muted = true;
    // In der Vorschau ist der Ort nur farblich abgesetzt, in den Dateien trennt ihn zusätzlich ein Punkt
    if (node.matches('.cv-place') && found.some((run) => run.text.trim())) found.push({ text: '· ', muted: true });
    node.childNodes.forEach((child) => walk(child, next));
  };
  if (root) root.childNodes.forEach((child) => walk(child, {}));
  while (found.length && !found[0].text.trim()) found.shift();
  while (found.length && !found.at(-1).text.trim()) found.pop();
  return found;
}

const text = (node) => (node ? clean(node.textContent).trim() : '');

function table(node) {
  return {
    kind: 'table',
    head: node.tHead?.rows.length || 0,
    rows: [...node.rows].map((row) => [...row.cells].map((cell) => ({
      text: text(cell),
      head: cell.tagName === 'TH',
      note: row.matches('.cv-lang-cert'),
      colspan: cell.colSpan,
      rowspan: cell.rowSpan,
    }))),
  };
}

const labeled = (node) => ({
  kind: 'labeled',
  rows: [...node.querySelectorAll('dt')].map((dt) => ({ label: text(dt), content: blocks(dt.nextElementSibling.children) })),
});

const entry = (node) => ({
  kind: 'entry',
  when: text(node.querySelector('.cv-when')),
  title: runs(node.querySelector('.cv-entry-title')),
  sub: runs(node.querySelector('.cv-entry-sub')),
  meta: runs(node.querySelector('.cv-entry-meta')),
  body: blocks(node.querySelectorAll('.cv-what > :is(p, ul, dl)')),
});

function block(node) {
  if (node.matches('.cv-entry')) return entry(node);
  if (node.matches('table')) return table(node);
  if (node.matches('dl')) return labeled(node);
  if (node.matches('ul')) return { kind: 'list', items: [...node.children].map(runs) };
  return { kind: 'paragraph', runs: runs(node), small: node.matches('.cv-legend') };
}

function blocks(nodes) {
  return [...nodes].map(block);
}

/** Lebenslauf in der aktuellen Sprache, so wie ihn die Vorschau zeigt. */
export function cvDocument(profile) {
  const root = document.createElement('div');
  renderPreview(root, profile);
  return {
    lang: getLang(),
    title: t('Lebenslauf'),
    name: text(root.querySelector('h1:not(:has(.cv-placeholder))')),
    job: text(root.querySelector('.cv-job')),
    facts: [...root.querySelectorAll('.cv-facts > span')].map(runs),
    photo: profile.personal?.photo || '',
    sections: [...root.querySelectorAll('.cv-section')].map((section) => ({
      title: text(section.querySelector('h2')),
      blocks: blocks([...section.children].slice(1)),
    })),
  };
}

/** Für YAML: die Angaben selbst. Titel und Name stehen im Dateinamen. */
function cvYaml(profile) {
  const { title, name } = cvDocument(profile);
  return { title, name, lebenslauf: cvData(profile) };
}

/** @param {'pdf' | 'odt' | 'yaml'} format */
export async function downloadCv(profile, format) {
  const body = format === 'yaml' ? cvYaml(profile) : cvDocument(profile);
  saveFile(await download(`/lebenslauf.${format}`, { method: 'POST', body: JSON.stringify(body) }));
}
