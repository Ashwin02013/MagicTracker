import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GestureEngine } from '../src/gestures/engine';
import { gestureConfigFrom, type GestureSink } from '../src/gestures/types';

type Call = [string, ...unknown[]];

function setup(cfg = {}) {
  const calls: Call[] = [];
  const sink: GestureSink = {
    move: (dx, dy) => calls.push(['move', dx, dy]),
    scroll: (dx, dy) => calls.push(['scroll', dx, dy]),
    click: (b) => calls.push(['click', b]),
    buttonDown: (b) => calls.push(['down', b]),
    buttonUp: (b) => calls.push(['up', b]),
    gesture: (f, d) => calls.push(['gesture', f, d]),
    feedback: () => {},
  };
  const g = new GestureEngine(sink, cfg);
  let t = 1000;
  const at = (dt: number) => (t += dt);
  const names = () => calls.map((c) => c[0]);
  const sum = (kind: string, idx: 1 | 2) =>
    calls.filter((c) => c[0] === kind).reduce((a, c) => a + (c[idx] as number), 0);
  return { g, calls, at, names, sum };
}

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe('single finger', () => {
  it('moves the cursor by relative deltas without losing the dead-zone distance', () => {
    const { g, at, sum, names } = setup();
    g.down(1, 100, 100, at(0));
    g.move(1, 101, 100, at(8)); // inside dead zone
    expect(names()).toEqual([]);
    g.move(1, 110, 100, at(8));
    g.move(1, 120, 100, at(8));
    expect(sum('move', 1)).toBe(20);
    g.up(1, at(8));
    expect(names().includes('click')).toBe(false); // moved far: not a tap
  });

  it('a quick still tap is a left click', () => {
    const { g, at, names } = setup();
    g.down(1, 50, 50, at(0));
    g.up(1, at(90));
    expect(names()).toEqual(['click']);
  });

  it('a tap with small jitter still clicks, a slow touch does not', () => {
    const a = setup();
    a.g.down(1, 50, 50, a.at(0));
    a.g.move(1, 54, 52, a.at(20));
    a.g.up(1, a.at(60));
    expect(a.names().filter((n) => n === 'click')).toHaveLength(1);

    const b = setup({ dragEnabled: false });
    b.g.down(1, 50, 50, b.at(0));
    b.g.up(1, b.at(700));
    expect(b.names()).toEqual([]);
  });

  it('does not click after a drag-move', () => {
    const { g, at, names } = setup();
    g.down(1, 0, 0, at(0));
    g.move(1, 40, 0, at(20));
    g.up(1, at(40));
    expect(names().includes('click')).toBe(false);
  });

  it('double tap produces two clicks', () => {
    const { g, at, names } = setup();
    g.down(1, 50, 50, at(0));
    g.up(1, at(70));
    g.down(1, 51, 50, at(100));
    g.up(1, at(70));
    expect(names()).toEqual(['click', 'click']);
  });
});

describe('tap-and-hold drag', () => {
  it('holding still presses the button, moving drags, release lifts it', () => {
    const { g, at, calls, names } = setup();
    g.down(1, 10, 10, at(0));
    vi.advanceTimersByTime(400);
    expect(names()).toEqual(['down']);
    g.move(1, 30, 10, at(420));
    g.move(1, 60, 10, at(16));
    g.up(1, at(16));
    expect(names()).toEqual(['down', 'move', 'move', 'up']);
    expect(calls.some((c) => c[0] === 'click')).toBe(false);
  });

  it('moving early cancels the hold', () => {
    const { g, at, names } = setup();
    g.down(1, 10, 10, at(0));
    g.move(1, 40, 10, at(50));
    vi.advanceTimersByTime(600);
    expect(names().includes('down')).toBe(false);
    g.up(1, at(700));
  });

  it('cancel() during a drag releases the button (no stuck buttons)', () => {
    const { g, at, names } = setup();
    g.down(1, 10, 10, at(0));
    vi.advanceTimersByTime(400);
    g.cancel();
    expect(names()).toEqual(['down', 'up']);
    expect(g.isDragging).toBe(false);
  });

  it('a second finger during drag does not release or scroll', () => {
    const { g, at, names } = setup();
    g.down(1, 10, 10, at(0));
    vi.advanceTimersByTime(400);
    g.down(2, 100, 100, at(410));
    g.move(2, 150, 150, at(10));
    g.up(2, at(10));
    expect(names()).toEqual(['down']);
    g.up(1, at(10));
    expect(names()).toEqual(['down', 'up']);
  });
});

describe('two fingers', () => {
  it('vertical drag scrolls vertically only (axis lock) and never moves the cursor', () => {
    const { g, at, calls, names } = setup();
    g.down(1, 100, 100, at(0));
    g.down(2, 140, 100, at(10));
    for (let i = 1; i <= 10; i++) {
      g.move(1, 100 + i * 0.5, 100 + i * 6, at(8)); // slight horizontal wobble
      g.move(2, 140 - i * 0.5, 100 + i * 6, at(1));
    }
    expect(names().includes('move')).toBe(false);
    const sc = calls.filter((c) => c[0] === 'scroll');
    expect(sc.length).toBeGreaterThan(3);
    expect(sc.every((c) => c[1] === 0)).toBe(true);
    expect(sc.reduce((a, c) => a + (c[2] as number), 0)).toBeCloseTo(60, 5);
  });

  it('horizontal drag scrolls horizontally', () => {
    const { g, at, calls } = setup();
    g.down(1, 100, 100, at(0));
    g.down(2, 140, 100, at(5));
    for (let i = 1; i <= 8; i++) {
      g.move(1, 100 + i * 7, 100, at(8));
      g.move(2, 140 + i * 7, 100, at(1));
    }
    const sc = calls.filter((c) => c[0] === 'scroll');
    expect(sc.every((c) => c[2] === 0)).toBe(true);
    expect(sc.reduce((a, c) => a + (c[1] as number), 0)).toBeCloseTo(56, 5);
  });

  it('quick two-finger tap is a right click and the remaining finger lifts silently', () => {
    const { g, at, names } = setup();
    g.down(1, 100, 100, at(0));
    g.down(2, 150, 100, at(15));
    g.up(1, at(80));
    g.up(2, at(10));
    expect(names()).toEqual(['click']);
  });

  it('scrolling then lifting does not right-click or left-click', () => {
    const { g, at, names } = setup();
    g.down(1, 100, 100, at(0));
    g.down(2, 140, 100, at(5));
    g.move(1, 100, 140, at(10));
    g.move(2, 140, 140, at(1));
    g.up(1, at(20));
    g.up(2, at(5));
    expect(names().includes('click')).toBe(false);
  });

  it('lifting one finger mid-scroll does not make the cursor jump', () => {
    const { g, at, names } = setup();
    g.down(1, 100, 100, at(0));
    g.down(2, 140, 100, at(5));
    g.move(1, 100, 130, at(10));
    g.move(2, 140, 130, at(1));
    g.up(2, at(10));
    g.move(1, 100, 200, at(10));
    g.up(1, at(10));
    expect(names().includes('move')).toBe(false);
  });
});

describe('multi-finger swipes', () => {
  const threeFingers = (s: ReturnType<typeof setup>) => {
    s.g.down(1, 100, 200, s.at(0));
    s.g.down(2, 140, 200, s.at(5));
    s.g.down(3, 180, 200, s.at(5));
  };
  const swipe = (s: ReturnType<typeof setup>, ids: number[], dx: number, dy: number) => {
    for (let i = 1; i <= 10; i++) {
      ids.forEach((id, k) => s.g.move(id, 100 + k * 40 + (dx * i) / 10, 200 + (dy * i) / 10, s.at(8)));
    }
  };

  it.each([
    [0, -120, 'up'],
    [0, 120, 'down'],
    [-120, 0, 'left'],
    [120, 0, 'right'],
  ])('three-finger swipe dx=%i dy=%i -> %s fires exactly once', (dx, dy, dir) => {
    const s = setup();
    threeFingers(s);
    swipe(s, [1, 2, 3], dx, dy);
    s.g.up(1, s.at(5));
    s.g.up(2, s.at(5));
    s.g.up(3, s.at(5));
    expect(s.calls.filter((c) => c[0] === 'gesture')).toEqual([['gesture', 3, dir]]);
    expect(s.names().includes('move') || s.names().includes('scroll') || s.names().includes('click')).toBe(false);
  });

  it('four fingers report 4', () => {
    const s = setup();
    threeFingers(s);
    s.g.down(4, 220, 200, s.at(5));
    swipe(s, [1, 2, 3, 4], 0, -120);
    expect(s.calls.filter((c) => c[0] === 'gesture')).toEqual([['gesture', 4, 'up']]);
  });

  it('disabled gestures do nothing but still consume the session', () => {
    const s = setup({ threeFinger: false });
    threeFingers(s);
    swipe(s, [1, 2, 3], 0, -120);
    expect(s.names()).toEqual([]);
  });

  it('lifting three fingers one by one does not trigger a scroll or click', () => {
    const s = setup();
    threeFingers(s);
    s.g.up(1, s.at(30));
    s.g.move(2, 140, 260, s.at(10));
    s.g.move(3, 180, 260, s.at(10));
    s.g.up(2, s.at(10));
    s.g.up(3, s.at(10));
    expect(s.names()).toEqual([]);
  });
});

describe('robustness', () => {
  it('cancel clears all state; the next touch behaves normally', () => {
    const s = setup();
    s.g.down(1, 10, 10, s.at(0));
    s.g.down(2, 50, 10, s.at(5));
    s.g.cancel();
    s.g.down(3, 10, 10, s.at(500));
    s.g.up(3, s.at(60));
    expect(s.names()).toEqual(['click']);
  });

  it('ignores moves/ups for unknown pointers and duplicate downs', () => {
    const s = setup();
    s.g.move(9, 1, 1, 0);
    s.g.up(9, 0);
    s.g.down(1, 0, 0, s.at(0));
    s.g.down(1, 0, 0, s.at(1));
    expect(s.g.activePointers).toBe(1);
  });

  it('settings map to sane thresholds', () => {
    const lo = gestureConfigFrom({ tapSensitivity: 0, doubleClickInterval: 300, threeFinger: true, fourFinger: false });
    const hi = gestureConfigFrom({ tapSensitivity: 1, doubleClickInterval: 300, threeFinger: true, fourFinger: false });
    expect(hi.tapSlop).toBeGreaterThan(lo.tapSlop);
    expect(hi.tapMaxMs).toBeGreaterThan(lo.tapMaxMs);
    expect(lo.fourFinger).toBe(false);
  });
});

describe('tap and drag (select text)', () => {
  const tap = (g: GestureEngine, at: (n: number) => number, x = 100, y = 100) => {
    g.down(1, x, y, at(0));
    g.up(1, at(60));
  };

  it('tap then quick touch-and-move presses, drags and releases', () => {
    const { g, at, names, sum } = setup();
    tap(g, at);
    g.down(1, 102, 100, at(120));
    g.move(1, 110, 100, at(16));
    g.move(1, 130, 100, at(16));
    expect(names()).toEqual(['click', 'down', 'move', 'move']);
    expect(sum('move', 1)).toBe(28); // includes the distance travelled before the press
    g.up(1, at(16));
    expect(names().slice(-1)).toEqual(['up']);
  });

  it('a normal move after a slow pause is not a drag', () => {
    const { g, at, names } = setup();
    tap(g, at);
    g.down(1, 100, 100, at(900)); // far past the double-click window
    g.move(1, 120, 100, at(16));
    g.up(1, at(16));
    expect(names()).toEqual(['click', 'move']);
  });

  it('a touch that starts far from the last tap is just a move', () => {
    const { g, at, names } = setup();
    tap(g, at);
    g.down(1, 300, 300, at(100));
    g.move(1, 320, 300, at(16));
    g.up(1, at(16));
    expect(names()).toEqual(['click', 'move']);
  });

  it('can be switched off', () => {
    const { g, at, names } = setup({ tapDrag: false });
    tap(g, at);
    g.down(1, 100, 100, at(120));
    g.move(1, 140, 100, at(16));
    g.up(1, at(16));
    expect(names()).toEqual(['click', 'move']);
  });

  it('a dragged touch does not count as a tap for the next one', () => {
    const { g, at, names } = setup();
    tap(g, at);
    g.down(1, 100, 100, at(100));
    g.move(1, 140, 100, at(16));
    g.up(1, at(16));
    g.down(1, 140, 100, at(100));
    g.move(1, 170, 100, at(16));
    g.up(1, at(16));
    expect(names()).toEqual(['click', 'down', 'move', 'up', 'move']);
  });

  it('press and hold still drags', () => {
    const { g, at, names } = setup();
    g.down(1, 100, 100, at(0));
    vi.advanceTimersByTime(500);
    g.move(1, 120, 100, at(500));
    g.up(1, at(16));
    expect(names()).toEqual(['down', 'move', 'up']);
  });
});

describe('pinch zoom', () => {
  function rig() {
    const zooms: number[] = [];
    const scrolls: Array<[number, number]> = [];
    const clicks: string[] = [];
    const sink: any = {
      move() {}, scroll: (x: number, y: number) => scrolls.push([x, y]),
      zoom: (d: number) => zooms.push(d),
      click: (b: string) => clicks.push(b), buttonDown() {}, buttonUp() {}, gesture() {}, feedback() {},
    };
    return { e: new GestureEngine(sink), zooms, scrolls, clicks };
  }
  it('spreading two fingers zooms in and does not scroll or right-click', () => {
    const { e, zooms, scrolls, clicks } = rig();
    e.down(1, 100, 200, 0); e.down(2, 140, 200, 5);
    for (let i = 1; i <= 6; i++) { e.move(1, 100 - i * 6, 200, 10 + i * 10); e.move(2, 140 + i * 6, 200, 10 + i * 10); }
    e.up(2, 200); e.up(1, 205);
    expect(zooms.length).toBeGreaterThan(0);
    expect(zooms.reduce((a, b) => a + b, 0)).toBeGreaterThan(40);
    expect(scrolls.length).toBe(0);
    expect(clicks).toEqual([]);
  });
  it('pinching in gives negative zoom', () => {
    const { e, zooms } = rig();
    e.down(1, 40, 200, 0); e.down(2, 200, 200, 5);
    for (let i = 1; i <= 6; i++) { e.move(1, 40 + i * 8, 200, 10 + i * 10); e.move(2, 200 - i * 8, 200, 10 + i * 10); }
    expect(zooms.reduce((a, b) => a + b, 0)).toBeLessThan(-40);
  });
  it('parallel two-finger move still scrolls', () => {
    const { e, zooms, scrolls } = rig();
    e.down(1, 100, 300, 0); e.down(2, 140, 300, 5);
    for (let i = 1; i <= 6; i++) { e.move(1, 100, 300 - i * 10, 10 + i * 10); e.move(2, 140, 300 - i * 10, 10 + i * 10); }
    expect(zooms.length).toBe(0);
    expect(scrolls.length).toBeGreaterThan(0);
  });
});

describe('pinch zoom (realistic)', () => {
  it('thumb fixed, other finger moves diagonally -> still zoom, not scroll', () => {
    const zooms: number[] = []; const scrolls: number[] = [];
    const sink: any = { move() {}, scroll: () => scrolls.push(1), zoom: (d: number) => zooms.push(d),
      click() {}, buttonDown() {}, buttonUp() {}, gesture() {}, feedback() {} };
    const e = new GestureEngine(sink);
    e.down(1, 100, 400, 0); e.down(2, 160, 340, 3);
    for (let i = 1; i <= 8; i++) e.move(2, 160 + i * 5, 340 - i * 4, 10 + i * 8);
    expect(scrolls.length).toBe(0);
    expect(zooms.reduce((a, b) => a + b, 0)).toBeGreaterThan(30);
  });
});


describe('scroll never zooms', () => {
  it('two-finger scroll up with fingers drifting apart stays a scroll', () => {
    const zooms: number[] = []; const scrolls: number[] = [];
    const sink: any = { move() {}, scroll: () => scrolls.push(1), zoom: (d: number) => zooms.push(d),
      click() {}, buttonDown() {}, buttonUp() {}, gesture() {}, feedback() {} };
    const e = new GestureEngine(sink);
    e.down(1, 100, 500, 0); e.down(2, 150, 500, 3);
    // both fingers move up ~12px per step while the gap widens ~2px per step
    for (let i = 1; i <= 10; i++) { e.move(1, 100 - i, 500 - i * 12, 10 + i * 8); e.move(2, 150 + i, 500 - i * 12, 10 + i * 8); }
    expect(zooms.length).toBe(0);
    expect(scrolls.length).toBeGreaterThan(5);
  });
});
