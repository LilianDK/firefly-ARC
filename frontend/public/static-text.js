// Feste Beschriftungen in index.html: Der deutsche Text steht in data-i18n-Attributen.
import { $$ } from './dom.js';
import { getLang, t } from './i18n.js';

export function translatePage() {
  document.documentElement.lang = getLang();
  $$('[data-i18n]').forEach((n) => { n.textContent = t(n.dataset.i18n); });
  $$('[data-i18n-title]').forEach((n) => { n.title = t(n.dataset.i18nTitle); });
  $$('[data-i18n-alt]').forEach((n) => { n.alt = t(n.dataset.i18nAlt); });
  $$('[data-i18n-aria]').forEach((n) => n.setAttribute('aria-label', t(n.dataset.i18nAria)));
  $$('.lang-switch [data-lang]').forEach((b) => b.setAttribute('aria-checked', String(b.dataset.lang === getLang())));
}
