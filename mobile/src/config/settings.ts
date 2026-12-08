import { useSyncExternalStore } from 'react';
import { DEFAULT_GESTURES, type GestureSlot } from './actions';

export type ThemeName = 'charcoal' | 'midnight' | 'light';

export interface Settings {
  sensitivity: number;       // base pointer gain
  acceleration: number;      // 0..1
  smoothing: number;         // 0..0.8, 0 = off
  maxSpeed: number;          // px/s cap
  scrollSensitivity: number;
  naturalScroll: boolean;    // content follows fingers
  pinchMode: 'screen' | 'app'; // pinch magnifies the whole screen, or zooms the app under the cursor
  keepAwake: boolean;        // keep the phone screen on while connected (Screen Wake Lock)
  tapDrag: boolean;          // tap then touch-and-move = drag / select
  tapSensitivity: number;    // 0..1, higher = more forgiving taps
  doubleClickInterval: number; // ms
  haptics: boolean;
  leftHanded: boolean;
  theme: ThemeName;
  autoReconnect: boolean;
  threeFinger: boolean;
  fourFinger: boolean;
  gestures: Record<GestureSlot, string>;
  deviceName: string;
}

export const DEFAULTS: Settings = {
  sensitivity: 1.2,
  acceleration: 0.5,
  smoothing: 0,
  maxSpeed: 6000,
  scrollSensitivity: 1,
  naturalScroll: true,
  pinchMode: 'app',
  keepAwake: true,
  tapDrag: true,
  tapSensitivity: 0.5,
  doubleClickInterval: 350,
  haptics: true,
  leftHanded: false,
  theme: 'charcoal',
  autoReconnect: true,
  threeFinger: true,
  fourFinger: true,
  gestures: { ...DEFAULT_GESTURES },
  deviceName: 'iPhone',
};

const KEY = 'airtrack.settings.v1';

function load(): Settings {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return { ...DEFAULTS, gestures: { ...DEFAULTS.gestures } };
    const parsed = JSON.parse(raw) as Partial<Settings>;
    // One-time: 3-finger left/right now switch tabs and 4-finger switches desktops (only if still on the old defaults).
    if (localStorage.getItem('airtrack.gesturefix.v1') !== '1') {
      const g = parsed.gestures;
      if (g && g.three_left === 'desktop_next' && g.three_right === 'desktop_prev') {
        parsed.gestures = { ...g, three_left: 'next_tab', three_right: 'prev_tab' };
        if (g.four_left === 'alt_tab' && g.four_right === 'search') {
          parsed.gestures.four_left = 'desktop_next';
          parsed.gestures.four_right = 'desktop_prev';
        }
      }
      localStorage.setItem('airtrack.gesturefix.v1', '1');
    }
    // One-time: 3-finger left/right switch between open apps/windows (like a laptop touchpad), if still on an older default.
    if (localStorage.getItem('airtrack.gesturefix.v2') !== '1') {
      const g = parsed.gestures;
      const oldL = ['desktop_next', 'next_tab'];
      const oldR = ['desktop_prev', 'prev_tab'];
      if (g && oldL.includes(g.three_left) && oldR.includes(g.three_right)) {
        parsed.gestures = { ...g, three_left: 'app_next', three_right: 'app_prev' };
      }
      localStorage.setItem('airtrack.gesturefix.v2', '1');
    }
    // One-time: earlier builds defaulted to the opposite scroll direction; match laptop touchpad (natural) now.
    if (localStorage.getItem('airtrack.scrollfix.v1') !== '1') {
      parsed.naturalScroll = true;
      localStorage.setItem('airtrack.scrollfix.v1', '1');
    }
    // One-time: pinch zooms the app under the cursor like a laptop touchpad (Ctrl + wheel); whole-screen stays optional.
    if (localStorage.getItem('airtrack.pinchfix.v1') !== '1') {
      parsed.pinchMode = 'app';
      localStorage.setItem('airtrack.pinchfix.v1', '1');
    }
    return { ...DEFAULTS, ...parsed, gestures: { ...DEFAULTS.gestures, ...(parsed.gestures ?? {}) } };
  } catch {
    return { ...DEFAULTS, gestures: { ...DEFAULTS.gestures } };
  }
}

let current: Settings = load();
const listeners = new Set<() => void>();

export const getSettings = (): Settings => current;

export function updateSettings(patch: Partial<Settings>): void {
  current = { ...current, ...patch };
  try {
    localStorage.setItem(KEY, JSON.stringify(current));
  } catch {
    /* private mode / storage full: keep working in memory */
  }
  listeners.forEach((l) => l());
}

export function resetSettings(): void {
  updateSettings({ ...DEFAULTS, gestures: { ...DEFAULT_GESTURES }, deviceName: current.deviceName });
}

export function subscribeSettings(l: () => void): () => void {
  listeners.add(l);
  return () => listeners.delete(l);
}

export function useSettings(): Settings {
  return useSyncExternalStore(subscribeSettings, getSettings);
}

// ---- pairing credentials (kept separate from settings) ----------------------
const TOKEN_KEY = 'airtrack.token';
const ID_KEY = 'airtrack.deviceId';

export function getDeviceId(): string {
  try {
    let id = localStorage.getItem(ID_KEY);
    if (!id) {
      const bytes = new Uint8Array(12);
      crypto.getRandomValues(bytes);
      id = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
      localStorage.setItem(ID_KEY, id);
    }
    return id;
  } catch {
    return 'volatile' + Math.random().toString(16).slice(2, 14);
  }
}

/** Token from the pairing URL (?t=...) wins and is remembered. */
export function resolveToken(search: string): string | null {
  const fromUrl = new URLSearchParams(search).get('t');
  try {
    if (fromUrl) {
      localStorage.setItem(TOKEN_KEY, fromUrl);
      return fromUrl;
    }
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return fromUrl;
  }
}

export function saveToken(token: string): void {
  try {
    localStorage.setItem(TOKEN_KEY, token);
  } catch {
    /* ignore */
  }
}

const CRED_KEY = 'airtrack.cred';

/** Per-device secret issued by the laptop after pairing; replaces the shared pairing token. */
export function getCred(): string | null {
  try { return localStorage.getItem(CRED_KEY); } catch { return null; }
}

export function saveCred(cred: string): void {
  try { localStorage.setItem(CRED_KEY, cred); } catch { /* ignore */ }
}

export function forgetToken(): void {
  try {
    localStorage.removeItem(CRED_KEY);
    localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* ignore */
  }
}
