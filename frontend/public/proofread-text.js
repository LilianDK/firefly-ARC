// Textarbeit der Korrekturvorschläge: Eingabefeld lesen und ändern, Text aufteilen, Stellen mitführen.

const MAX_CHARS = 2000;       // wie im Profil-Service
const MIN_SENTENCE = 80;      // kürzere Sätze zusammen prüfen (auch wegen „z. B. …“)

/**
 * Zugriff auf den Text eines normalen Eingabefelds. Felder, deren Text nicht (nur) im
 * Eingabefeld steht, z. B. Tags, liefern ein eigenes Objekt mit denselben Funktionen.
 */
export function inputSource(input) {
  return {
    text: () => input.value,
    caret: () => input.selectionStart,
    onChange: (fn) => input.addEventListener('input', fn),
    replace(start, end, replacement) {
      const delta = replacement.length - (end - start);
      const move = (pos) => (pos >= end ? pos + delta : Math.min(pos, start + replacement.length));
      const [selStart, selEnd] = [move(input.selectionStart), move(input.selectionEnd)];
      input.focus();
      input.setSelectionRange(start, end);
      // execCommand erhält Strg+Z und löst selbst „input“ aus; sonst direkt ersetzen
      if (!document.execCommand('insertText', false, replacement)) {
        input.setRangeText(replacement, start, end, 'end');
        input.dispatchEvent(new Event('input', { bubbles: true }));
      }
      input.setSelectionRange(selStart, selEnd);
    },
  };
}

/** Text in Prüfabschnitte teilen: Zeilen, lange Zeilen zusätzlich an Satzenden. */
export function segments(value) {
  const out = [];
  for (const { 0: line, index } of value.matchAll(/[^\n]+/g)) {
    const push = (from, to) => {
      const raw = line.slice(from, to);
      const text = raw.trim();
      if (text.length <= MAX_CHARS && /\p{L}{3}/u.test(text)) out.push({ start: index + from + raw.indexOf(text), text });
    };
    let from = 0;
    for (const m of line.matchAll(/[.!?]\s+(?=\p{Lu})/gu)) {
      if (m.index + 1 - from < MIN_SENTENCE) continue;
      push(from, m.index + 1);
      from = m.index + 1;
    }
    push(from, line.length);
  }
  return out;
}

/** Vorschläge nach einer Eingabe mitnehmen, soweit ihre Stelle unverändert blieb. */
export function carryOver(items, before, after) {
  const max = Math.min(before.length, after.length);
  let head = 0;
  while (head < max && before[head] === after[head]) head++;
  let tail = 0;
  while (tail < max - head && before[before.length - 1 - tail] === after[after.length - 1 - tail]) tail++;
  const shift = after.length - before.length;
  const isWord = (ch) => ch !== undefined && /\S/.test(ch);
  return items.flatMap((c) => {
    const moved = c.end <= head ? c : c.start >= before.length - tail ? { ...c, start: c.start + shift, end: c.end + shift } : null;
    // am Wort weitergeschrieben: der Vorschlag passt nicht mehr
    return moved && !isWord(after[moved.start - 1]) && !isWord(after[moved.end]) ? [moved] : [];
  });
}
