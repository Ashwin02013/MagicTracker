/** Zero-width sentinel kept at the start of the typing box so Backspace always has something to delete. */
export const SENTINEL = '​';

export interface TextEdit {
  backspaces: number;
  insert: string;
}

/**
 * Turn "the text box changed from prev to next" into keyboard actions for the
 * laptop: some Backspaces, then text. Handles autocorrect, predictive-text
 * replacement, dictation and deletes that iOS does not report as key events.
 */
export function computeEdit(prev: string, next: string): TextEdit {
  const a = Array.from(prev);
  const b = Array.from(next);
  let p = 0;
  const max = Math.min(a.length, b.length);
  while (p < max && a[p] === b[p]) p++;
  let s = 0;
  while (s < max - p && a[a.length - 1 - s] === b[b.length - 1 - s]) s++;
  const removed = a.length - p - s;
  const inserted = b.slice(p, b.length - s).join('');
  // Everything after the edit point must be retyped too if the edit was not at the end.
  const tail = s > 0 ? b.slice(b.length - s).join('') : '';
  const tailBackspaces = s;
  if (s > 0) {
    return { backspaces: removed + tailBackspaces, insert: (inserted + tail).split(SENTINEL).join('') };
  }
  return { backspaces: removed, insert: inserted.split(SENTINEL).join('') };
}
