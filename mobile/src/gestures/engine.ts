import { DEFAULT_GESTURE_CONFIG, type GestureConfig, type GestureSink } from './types';

interface Ptr { x: number; y: number; sx: number; sy: number }

type Axis = 'x' | 'y' | null;

/**
 * Pure (DOM-free) multi-touch gesture recogniser.
 *
 * Feed it pointer down/move/up/cancel with CSS-pixel coordinates and a
 * monotonic millisecond timestamp. It calls the sink; it never touches the DOM
 * so it can be unit-tested and reused by both the trackpad and the mouse pad.
 *
 * Session = from the first finger down until the last finger up. The highest
 * finger count seen in a session decides what the session may do, which is
 * what prevents scroll/swipe/lift transitions from moving the cursor or
 * producing stray clicks.
 */
/** Finger-gap change (px) before a two-finger move counts as a pinch. */
const PINCH_SLOP = 10;
/** A pinch must change the finger gap this many times more than the fingers travel together (scrolls never do). */
const PINCH_RATIO = 1.7;

export class GestureEngine {
  private cfg: GestureConfig;
  private ptrs = new Map<number, Ptr>();
  private primary = -1;
  private maxN = 0;
  private t0 = 0;
  private t2 = 0;                 // when the 2nd finger landed
  private moving = false;
  private maxDisp = 0;
  private consumed = false;       // session already produced a discrete action
  private dragging = false;
  private holdTimer: ReturnType<typeof setTimeout> | null = null;
  private forgiving = false;      // quick second tap: extra tolerance

  private scrolling = false;
  private pinching = false;       // two-finger session decided to be a pinch-zoom
  private lastDist = 0;
  private startDist = 0;
  private axis: Axis = null;
  private startC = { x: 0, y: 0 };
  private lastC = { x: 0, y: 0 };

  private lastTapT = -Infinity;
  private lastTapX = 0;
  private lastTapY = 0;

  constructor(private readonly sink: GestureSink, config: Partial<GestureConfig> = {}) {
    this.cfg = { ...DEFAULT_GESTURE_CONFIG, ...config };
  }

  setConfig(config: Partial<GestureConfig>): void {
    this.cfg = { ...this.cfg, ...config };
  }

  get isDragging(): boolean {
    return this.dragging;
  }
  get activePointers(): number {
    return this.ptrs.size;
  }

  // ------------------------------------------------------------------ down
  down(id: number, x: number, y: number, t: number): void {
    if (this.ptrs.has(id)) return;
    if (this.ptrs.size === 0) this.beginSession(id, x, y, t);
    this.ptrs.set(id, { x, y, sx: x, sy: y });
    this.maxN = Math.max(this.maxN, this.ptrs.size);
    const n = this.ptrs.size;
    if (this.dragging) return; // extra fingers are ignored while dragging

    if (n >= 2) {
      this.clearHold();
      this.rebase();
      this.scrolling = false;
      this.pinching = false;
      this.axis = null;
      if (n === 2) this.t2 = t;
    }
  }

  private beginSession(id: number, x: number, y: number, t: number): void {
    this.primary = id;
    this.maxN = 0;
    this.t0 = t;
    this.moving = false;
    this.maxDisp = 0;
    this.consumed = false;
    this.dragging = false;
    this.scrolling = false;
    this.pinching = false;
    this.axis = null;
    this.forgiving =
      t - this.lastTapT <= this.cfg.doubleTapMs && Math.hypot(x - this.lastTapX, y - this.lastTapY) < 48;
    if (this.cfg.dragEnabled) {
      this.holdTimer = setTimeout(() => this.onHold(), this.cfg.holdMs);
    }
  }

  private onHold(): void {
    this.holdTimer = null;
    if (this.ptrs.size !== 1 || this.consumed || this.dragging) return;
    if (this.maxDisp > this.tapSlop()) return;
    this.dragging = true;
    this.consumed = true;
    this.sink.buttonDown('left');
    this.sink.feedback('drag-start');
  }

  // ------------------------------------------------------------------ move
  move(id: number, x: number, y: number, _t: number): void {
    const p = this.ptrs.get(id);
    if (!p) return;
    const dx = x - p.x;
    const dy = y - p.y;
    p.x = x;
    p.y = y;
    if (dx === 0 && dy === 0) return;

    if (this.dragging) {
      if (id === this.primary) this.sink.move(dx, dy);
      return;
    }
    const n = this.ptrs.size;
    if (n === 1) this.onSingleMove(p, dx, dy);
    else if (n === 2) this.onTwoMove();
    else this.onMultiMove(n);
  }

  private onSingleMove(p: Ptr, dx: number, dy: number): void {
    const disp = Math.hypot(p.x - p.sx, p.y - p.sy);
    if (disp > this.maxDisp) this.maxDisp = disp;
    // Only a session that has only ever had ONE finger may move the cursor.
    if (this.consumed || this.maxN > 1) return;
    if (!this.moving) {
      if (disp <= this.cfg.moveSlop) return;
      if (this.forgiving && this.cfg.tapDrag && this.cfg.dragEnabled) {
        // Quick re-touch right after a tap, then movement: press and drag (select text, move windows).
        this.clearHold();
        this.dragging = true;
        this.consumed = true;
        this.lastTapT = -Infinity; // this touch is a drag, not a tap
        this.sink.buttonDown('left');
        this.sink.feedback('drag-start');
        this.sink.move(p.x - p.sx, p.y - p.sy);
        return;
      }
      this.moving = true;
      this.sink.move(p.x - p.sx, p.y - p.sy); // flush everything accumulated in the dead zone
      return;
    }
    this.sink.move(dx, dy);
  }

  private onTwoMove(): void {
    if (this.consumed || this.maxN > 2) return; // a 3/4-finger session never scrolls when fingers lift
    const c = this.centroid();
    const d = this.dist();
    const tx = c.x - this.startC.x;
    const ty = c.y - this.startC.y;
    if (this.pinching) {
      const dd = d - this.lastDist;
      this.lastDist = d;
      if (dd !== 0 && this.sink.zoom) this.sink.zoom(dd);
      this.lastC = c;
      return;
    }
    if (!this.scrolling) {
      const travel = Math.hypot(tx, ty);
      const spread = Math.abs(d - this.startDist);
      // fingers moving apart / together much more than they travel = pinch
      if (this.sink.zoom && spread > PINCH_SLOP && spread > travel * PINCH_RATIO) {
        this.scrolling = true; // counts as a real gesture (no right-click on lift)
        this.pinching = true;
        this.sink.zoom(d - this.startDist);
        this.lastDist = d;
        this.lastC = c;
        return;
      }
      if (travel <= this.cfg.scrollSlop) return;
      this.scrolling = true;
      this.axis = this.cfg.axisLock ? (Math.abs(tx) > Math.abs(ty) ? 'x' : 'y') : null;
      this.emitScroll(tx, ty);
    } else {
      this.emitScroll(c.x - this.lastC.x, c.y - this.lastC.y);
    }
    this.lastC = c;
  }

  private emitScroll(dx: number, dy: number): void {
    if (this.axis === 'x') dy = 0;
    else if (this.axis === 'y') dx = 0;
    if (dx !== 0 || dy !== 0) this.sink.scroll(dx, dy);
  }

  private onMultiMove(n: number): void {
    if (this.consumed) return;
    const c = this.centroid();
    const tx = c.x - this.startC.x;
    const ty = c.y - this.startC.y;
    if (Math.hypot(tx, ty) < this.cfg.swipeThreshold) return;
    this.consumed = true; // fire exactly once per session
    const fingers = n >= 4 ? 4 : 3;
    const enabled = fingers === 3 ? this.cfg.threeFinger : this.cfg.fourFinger;
    if (!enabled) return;
    const dir = Math.abs(tx) > Math.abs(ty) ? (tx > 0 ? 'right' : 'left') : ty > 0 ? 'down' : 'up';
    this.sink.gesture(fingers, dir);
    this.sink.feedback('gesture');
  }

  // -------------------------------------------------------------------- up
  up(id: number, t: number): void {
    const p = this.ptrs.get(id);
    if (!p) return;
    const n = this.ptrs.size;

    if (this.dragging) {
      if (id === this.primary) {
        this.dragging = false;
        this.sink.buttonUp('left');
        this.sink.feedback('drag-end');
      }
      this.remove(id);
      return;
    }

    if (n === 1 && this.maxN === 1 && !this.consumed) {
      const f = this.forgiving ? 1.5 : 1;
      if (this.maxDisp <= this.tapSlop() * f && t - this.t0 <= this.cfg.tapMaxMs * f) {
        this.sink.click('left');
        this.sink.feedback(this.forgiving ? 'double-tap' : 'tap');
        this.lastTapT = t;
        this.lastTapX = p.sx;
        this.lastTapY = p.sy;
      }
    } else if (n === 2 && this.maxN === 2 && !this.consumed && !this.scrolling) {
      if (t - this.t2 <= this.cfg.twoTapMaxMs) {
        this.sink.click('right');
        this.sink.feedback('right-click');
      }
      this.consumed = true; // whatever happens, the remaining finger must not click
    } else if (n >= 2) {
      this.consumed = true;
    }
    this.remove(id);
  }

  private remove(id: number): void {
    this.ptrs.delete(id);
    if (this.ptrs.size === 0) {
      this.clearHold();
      this.scrolling = false;
      this.pinching = false;
      this.axis = null;
      this.maxN = 0;
      return;
    }
    this.rebase();
  }

  // ---------------------------------------------------------------- cancel
  /** Touch cancelled / page hidden / disconnected: drop everything, release the button. */
  cancel(): void {
    this.clearHold();
    if (this.dragging) {
      this.dragging = false;
      this.sink.buttonUp('left');
      this.sink.feedback('drag-end');
    }
    this.ptrs.clear();
    this.scrolling = false;
    this.pinching = false;
    this.axis = null;
    this.maxN = 0;
    this.consumed = false;
  }

  // --------------------------------------------------------------- helpers
  private tapSlop(): number {
    return this.cfg.tapSlop * (this.forgiving ? 1.5 : 1);
  }

  private centroid(): { x: number; y: number } {
    let x = 0;
    let y = 0;
    this.ptrs.forEach((p) => {
      x += p.x;
      y += p.y;
    });
    const n = this.ptrs.size || 1;
    return { x: x / n, y: y / n };
  }

  /** Reset centroid references whenever the finger count changes (no jumps). */
  private rebase(): void {
    const c = this.centroid();
    this.startC = c;
    this.lastC = c;
    this.startDist = this.dist();
    this.lastDist = this.startDist;
  }

  /** Distance between the first two fingers (0 unless exactly two are down). */
  private dist(): number {
    if (this.ptrs.size !== 2) return 0;
    const [a, b] = Array.from(this.ptrs.values());
    return Math.hypot(a.x - b.x, a.y - b.y);
  }

  private clearHold(): void {
    if (this.holdTimer) clearTimeout(this.holdTimer);
    this.holdTimer = null;
  }
}
