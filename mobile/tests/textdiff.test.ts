import { describe, expect, it } from 'vitest';
import { computeEdit, SENTINEL as S } from '../src/gestures/textDiff';

describe('computeEdit', () => {
  it('typing appends', () => expect(computeEdit(S, S + 'a')).toEqual({ backspaces: 0, insert: 'a' }));
  it('backspace on a character', () => expect(computeEdit(S + 'ab', S + 'a')).toEqual({ backspaces: 1, insert: '' }));
  it('backspace over the sentinel still sends one Backspace', () =>
    expect(computeEdit(S, '')).toEqual({ backspaces: 1, insert: '' }));
  it('autocorrect replaces a word', () =>
    expect(computeEdit(S + 'teh', S + 'the')).toEqual({ backspaces: 2, insert: 'he' }));
  it('predictive suggestion replaces the typed prefix', () =>
    expect(computeEdit(S + 'hel', S + 'hello ')).toEqual({ backspaces: 0, insert: 'lo ' }));
  it('pasting / dictation inserts a phrase', () =>
    expect(computeEdit(S, S + 'good morning')).toEqual({ backspaces: 0, insert: 'good morning' }));
  it('newline passes through for Enter', () => expect(computeEdit(S + 'hi', S + 'hi\n')).toEqual({ backspaces: 0, insert: '\n' }));
  it('counts emoji as one Backspace', () =>
    expect(computeEdit(S + 'a\u{1F600}', S + 'a')).toEqual({ backspaces: 1, insert: '' }));
  it('no change is a no-op', () => expect(computeEdit(S + 'x', S + 'x')).toEqual({ backspaces: 0, insert: '' }));
});
