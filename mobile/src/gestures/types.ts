export type FeedbackKind = 'tap' | 'double-tap' | 'drag-start' | 'drag-end' | 'gesture' | 'right-click';

/** Everything the gesture engine can ask the outside world to do. */
export interface GestureSink {
  /** Finger deltas in CSS px (cursor motion). */
  move(dx: number, dy: number): void;
  /** Two-finger centroid deltas in CSS px (finger direction; sink maps to wheel). */
  scroll(dx: number, dy: number): void;
  /** Pinch: change in finger gap in CSS px (>0 = fingers spreading = zoom in). */
  zoom?(delta: number): void;
  click(button: 'left' | 'right' | 'middle'): void;
  buttonDown(button: 'left' | 'right' | 'middle'): void;
  buttonUp(button: 'left' | 'right' | 'middle'): void;
  gesture(fingers: 3 | 4, dir: 'up' | 'down' | 'left' | 'right'): void;
  feedback(kind: FeedbackKind): void;
}

export interface GestureConfig {
  /** Cursor starts moving once the finger travelled this far (px). */
  moveSlop: number;
  /** Max travel for a touch to still count as a tap (px). */
  tapSlop: number;
  tapMaxMs: number;
  /** Press-and-hold duration that starts a drag (ms). */
  holdMs: number;
  twoTapMaxMs: number;
  /** Two-finger travel before scrolling starts (px). */
  scrollSlop: number;
  axisLock: boolean;
  /** Multi-finger swipe distance (px). */
  swipeThreshold: number;
  /** Second tap within this window gets extra tolerance (ms). */
  doubleTapMs: number;
  threeFinger: boolean;
  fourFinger: boolean;
  dragEnabled: boolean;
  /** Tap, then touch again and move quickly = press-and-drag (like "tap twice and drag" on a laptop touchpad). */
  tapDrag: boolean;
}

export const DEFAULT_GESTURE_CONFIG: GestureConfig = {
  moveSlop: 2.5,
  tapSlop: 11,
  tapMaxMs: 290,
  holdMs: 380,
  twoTapMaxMs: 320,
  scrollSlop: 7,
  axisLock: true,
  swipeThreshold: 56,
  doubleTapMs: 350,
  threeFinger: true,
  fourFinger: true,
  dragEnabled: true,
  tapDrag: true,
};

/** Map the user-facing settings onto engine thresholds. */
export function gestureConfigFrom(s: {
  tapSensitivity: number;
  doubleClickInterval: number;
  threeFinger: boolean;
  fourFinger: boolean;
  tapDrag?: boolean;
}, base: GestureConfig = DEFAULT_GESTURE_CONFIG): GestureConfig {
  const t = Math.max(0, Math.min(1, s.tapSensitivity));
  return {
    ...base,
    tapSlop: 6 + 10 * t,
    tapMaxMs: 180 + 220 * t,
    twoTapMaxMs: 200 + 240 * t,
    doubleTapMs: s.doubleClickInterval,
    threeFinger: s.threeFinger,
    fourFinger: s.fourFinger,
    tapDrag: s.tapDrag ?? base.tapDrag,
  };
}
