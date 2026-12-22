// Schlagwort-Feld: Einträge mit Enter oder Komma bestätigen.
import { el } from './dom.js';
import { t } from './i18n.js';
import { inputSource } from './proofread-text.js';

export function renderTags(id, f, obj, set) {
  const box = el('div', { class: 'tags' });
  const input = el('input', { id, type: 'text', placeholder: t(f.placeholder) });
  const typed = inputSource(input);
  let changed = () => {};
  const draw = () => {
    box.querySelectorAll('.tag').forEach((node) => node.remove());
    (obj[f.key] || []).forEach((value, i) => {
      box.insertBefore(el('span', { class: 'tag' }, value,
        el('button', {
          type: 'button', title: t('Entfernen'),
          onclick: () => {
            const next = [...obj[f.key]];
            next.splice(i, 1);
            set(next);
            draw();
            changed();
            input.focus();
          },
        }, '×')), input);
    });
  };
  const commit = () => {
    const parts = input.value.split(/[,;]/).map((s) => s.trim()).filter(Boolean);
    if (!parts.length) return;
    const cur = obj[f.key] || [];
    set([...cur, ...parts.filter((p) => !cur.includes(p))]);
    input.value = '';
    draw();
    changed();
  };
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ',' || e.key === ';') {
      e.preventDefault();
      commit();
    } else if (e.key === 'Backspace' && !input.value && obj[f.key]?.length) {
      set(obj[f.key].slice(0, -1));
      draw();
      changed();
    }
  });
  input.addEventListener('blur', commit);
  box.addEventListener('click', (e) => { if (e.target === box) input.focus(); });
  box.append(input);
  draw();

  // Für die Korrekturvorschläge: ein Eintrag je Zeile, der noch nicht bestätigte Text zuletzt.
  // Beim Bestätigen mit Enter bleibt der Text so gleich, Prüfung und Vorschläge laufen weiter.
  const confirmed = () => (obj[f.key] || []).map((v) => `${v.replace(/\n/g, ' ')}\n`).join('');
  const source = {
    text: () => confirmed() + input.value,
    caret: () => confirmed().length + input.selectionStart,
    onChange: (fn) => {
      changed = fn;
      typed.onChange(fn);
    },
    replace(start, end, replacement) {
      const tags = [...(obj[f.key] || [])];
      let from = 0;   // Anfang des Eintrags im Gesamttext
      for (const [i, tag] of tags.entries()) {
        if (start < from + tag.length) {
          const value = tag.slice(0, start - from) + replacement + tag.slice(end - from);
          // Gibt es den korrigierten Eintrag schon, fällt der doppelte weg
          tags.splice(i, 1, ...(tags.includes(value) ? [] : [value]));
          set(tags);
          draw();
          changed();
          input.focus();
          return;
        }
        from += tag.length + 1;
      }
      typed.replace(start - from, end - from, replacement);
    },
  };
  return { box, source };
}
