// Sprache der Oberfläche und der Eingabe: steuert Beschriftungen im Formular und im Lebenslauf.
// Die Texte stehen im Code auf Deutsch, die englischen Entsprechungen in en.js.
import { EN } from './en.js';

export const LANGS = ['de', 'en'];

let lang = 'de';

export const getLang = () => lang;
export const setLang = (l) => { lang = l === 'en' ? 'en' : 'de'; };

export const otherLang = (l = lang) => (l === 'de' ? 'en' : 'de');
// Schreibweise von Datum und Uhrzeit
export const locale = () => (lang === 'en' ? 'en-GB' : 'de-DE');

export function t(text) {
  if (lang === 'de' || text == null) return text;
  return EN[text] ?? text;
}

const MONTHS = {
  de: ['Jan.', 'Feb.', 'März', 'Apr.', 'Mai', 'Juni', 'Juli', 'Aug.', 'Sep.', 'Okt.', 'Nov.', 'Dez.'],
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
};

/** „2024-03“ -> „März 2024“; ohne Monat nur das Jahr. */
export function formatMonth(value) {
  if (!value) return '';
  const [year, month] = value.split('-');
  return month ? `${MONTHS[lang][Number(month) - 1]} ${year}` : year;
}
