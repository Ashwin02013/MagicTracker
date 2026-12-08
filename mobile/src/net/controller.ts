import { actionKeys, actionSpecial, type GestureSlot } from '../config/actions';
import { getSettings } from '../config/settings';
import type { GestureSink } from '../gestures/types';
import type { KeyName, MediaKey, MouseButton } from '../types/protocol';
import { DeltaBatcher } from './batcher';
import type { Connection } from './connection';
import { haptic } from '../haptics';

/** How long Alt/Command stays held after a 3-finger app-switch swipe (more swipes within it keep stepping). */
const APP_SWITCH_HOLD_MS = 900;

const BTN: Record<'left' | 'right' | 'middle', MouseButton> = { left: 'l', right: 'r', middle: 'm' };

/**
 * Bridges gestures / buttons to protocol messages. Motion and scroll are
 * batched per animation frame; everything else flushes pending motion first so
 * message order always matches finger order.
 */
export class InputController implements GestureSink {
  private moves: DeltaBatcher;
  private scrolls: DeltaBatcher;
  onFeedback: (kind: string) => void = () => {};
  private switchHeld: KeyName | null = null;
  private switchTimer = 0;

  constructor(private readonly conn: Connection) {
    this.moves = new DeltaBatcher((dx, dy, dt) => this.conn.send({ t: 'mv', dx, dy, dt }));
    this.scrolls = new DeltaBatcher((dx, dy) => this.conn.send({ t: 'sc', dx, dy }));
  }

  /** Push current pointer/scroll settings to the laptop. */
  syncConfig(): void {
    const s = getSettings();
    this.conn.send({
      t: 'cfg', sens: s.sensitivity, accel: s.acceleration, smooth: s.smoothing,
      maxSpeed: s.maxSpeed, scroll: s.scrollSensitivity,
    });
  }

  private flush(): void {
    this.moves.flush();
    this.scrolls.flush();
  }

  // ---- GestureSink ---------------------------------------------------------
  move(dx: number, dy: number): void {
    this.moves.add(dx, dy);
  }

  scroll(fx: number, fy: number): void {
    // fx/fy are finger deltas. Windows wheel: dy>0 = up, dx>0 = right.
    const natural = getSettings().naturalScroll;
    this.scrolls.add(natural ? -fx : fx, natural ? fy : -fy);
  }

  zoom(delta: number): void {
    this.scrolls.flush();
    this.conn.send({ t: 'zoom', d: delta, m: getSettings().pinchMode });
  }

  click(button: 'left' | 'right' | 'middle'): void {
    this.flush();
    this.conn.send({ t: 'bt', b: BTN[button], a: 'click' });
  }

  buttonDown(button: 'left' | 'right' | 'middle'): void {
    this.flush();
    this.conn.send({ t: 'bt', b: BTN[button], a: 'down' });
  }

  buttonUp(button: 'left' | 'right' | 'middle'): void {
    this.flush();
    this.conn.send({ t: 'bt', b: BTN[button], a: 'up' });
  }

  gesture(fingers: 3 | 4, dir: 'up' | 'down' | 'left' | 'right'): void {
    const s = getSettings();
    const slot = `${fingers === 3 ? 'three' : 'four'}_${dir}` as GestureSlot;
    const id = s.gestures[slot];
    const special = actionSpecial(id);
    if (special) {
      this.appSwitch(special === 'app_next' ? 'next' : 'prev');
      return;
    }
    const keys = actionKeys(id);
    if (keys) this.combo(keys);
  }

  /**
   * Switch between open apps/windows like a laptop touchpad: the modifier (Alt on Windows/Linux,
   * Command on a Mac) stays held for a moment so repeated swipes keep stepping through the
   * switcher; it is released shortly after the last swipe, which opens the chosen window.
   */
  appSwitch(dir: 'next' | 'prev'): void {
    const mod: KeyName = this.conn.getState().hostOs === 'mac' ? 'ctrl' : 'alt';
    this.flush();
    if (!this.switchHeld) {
      this.conn.send({ t: 'key', k: mod, a: 'down' });
      this.switchHeld = mod;
    }
    if (dir === 'prev') this.conn.send({ t: 'key', k: 'shift', a: 'down' });
    this.conn.send({ t: 'key', k: 'tab', a: 'press' });
    if (dir === 'prev') this.conn.send({ t: 'key', k: 'shift', a: 'up' });
    window.clearTimeout(this.switchTimer);
    this.switchTimer = window.setTimeout(() => this.endAppSwitch(), APP_SWITCH_HOLD_MS);
  }

  endAppSwitch(): void {
    window.clearTimeout(this.switchTimer);
    if (this.switchHeld) {
      this.conn.send({ t: 'key', k: this.switchHeld, a: 'up' });
      this.switchHeld = null;
    }
  }

  feedback(kind: 'tap' | 'double-tap' | 'drag-start' | 'drag-end' | 'gesture' | 'right-click'): void {
    if (getSettings().haptics) haptic(kind === 'double-tap' ? 'double' : 'light');
    this.onFeedback(kind);
  }

  // ---- direct actions ------------------------------------------------------
  combo(keys: KeyName[]): void {
    this.flush();
    this.conn.send({ t: 'combo', keys });
  }
  key(k: KeyName): void {
    this.flush();
    this.conn.send({ t: 'key', k });
  }
  text(s: string): void {
    for (let i = 0; i < s.length; i += 200) this.conn.send({ t: 'txt', s: s.slice(i, i + 200) });
  }
  media(k: MediaKey): void {
    this.conn.send({ t: 'media', k });
  }
  wheel(dyUp: number): void {
    this.conn.send({ t: 'sc', dx: 0, dy: dyUp });
  }
  /** Make sure nothing stays pressed on the laptop. */
  releaseAll(): void {
    this.flush();
    (['l', 'r', 'm'] as MouseButton[]).forEach((b) => this.conn.send({ t: 'bt', b, a: 'up' }));
  }
  dispose(): void {
    this.endAppSwitch();
    this.moves.clear();
    this.scrolls.clear();
  }
}
