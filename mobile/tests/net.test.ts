import { describe, expect, it } from 'vitest';
import { backoffDelay } from '../src/net/backoff';
import { DeltaBatcher } from '../src/net/batcher';
import { ACTIONS, actionKeys, DEFAULT_GESTURES } from '../src/config/actions';

describe('backoff', () => {
  it('grows exponentially and caps at 10s', () => {
    const mid = () => 0.5;
    const d = [0, 1, 2, 3, 4, 5, 9].map((a) => backoffDelay(a, mid));
    expect(d[0]).toBe(500);
    expect(d[1]).toBe(1000);
    expect(d[2]).toBe(2000);
    expect(d[3]).toBe(4000);
    expect(d[4]).toBe(8000);
    expect(d[5]).toBe(10000);
    expect(d[6]).toBe(10000);
  });
  it('jitter stays within +/-20% and never exceeds the cap', () => {
    expect(backoffDelay(1, () => 0)).toBe(800);
    expect(backoffDelay(1, () => 1)).toBe(1200);
    expect(backoffDelay(8, () => 1)).toBe(10000);
  });
});

describe('DeltaBatcher', () => {
  it('coalesces into one emit per frame and reports dt', () => {
    let frame: (() => void) | null = null;
    let now = 1000;
    const out: number[][] = [];
    const b = new DeltaBatcher(
      (dx, dy, dt) => out.push([dx, dy, dt]),
      (cb) => { frame = cb; return 1; },
      () => { frame = null; },
      () => now,
    );
    b.add(1, 2); b.add(3, 4); b.add(-1, 0);
    expect(out).toEqual([]);
    frame!();
    expect(out).toEqual([[3, 6, 16.7]]);
    now += 17;
    b.add(5, 0);
    frame!();
    expect(out[1]).toEqual([5, 0, 17]);
  });
  it('flush() sends immediately so clicks keep their order', () => {
    const out: number[][] = [];
    const b = new DeltaBatcher((dx, dy) => out.push([dx, dy]), () => 7, () => {}, () => 5);
    b.add(2, 2);
    b.flush();
    expect(out).toEqual([[2, 2]]);
    b.flush();
    expect(out).toHaveLength(1);
  });
  it('drops zero-sum batches', () => {
    const out: number[][] = [];
    const b = new DeltaBatcher((dx, dy) => out.push([dx, dy]), () => 1, () => {}, () => 5);
    b.add(1, 1); b.add(-1, -1);
    b.flush();
    expect(out).toEqual([]);
  });
});

describe('gesture actions', () => {
  it('every default gesture maps to a known action', () => {
    for (const id of Object.values(DEFAULT_GESTURES)) expect(ACTIONS.some((a) => a.id === id)).toBe(true);
  });
  it('spec shortcuts are wired', () => {
    expect(actionKeys(DEFAULT_GESTURES.three_up)).toEqual(['win', 'tab']);
    expect(actionKeys(DEFAULT_GESTURES.three_down)).toEqual(['win', 'd']);
    expect(actionKeys('none')).toBeNull();
  });
});
