import type { KeyName } from '../types/protocol';

export interface ShortcutAction {
  id: string;
  label: string;
  keys: KeyName[] | null;
  /** built-in behaviour that is more than one key combo (see InputController.appSwitch) */
  special?: 'app_next' | 'app_prev';
}

/** Shortcuts that gestures can be mapped to. `keys: null` disables the gesture. */
export const ACTIONS: ShortcutAction[] = [
  { id: 'none', label: 'Disabled', keys: null },
  { id: 'task_view', label: 'Task View (Win+Tab)', keys: ['win', 'tab'] },
  { id: 'show_desktop', label: 'Show desktop (Win+D)', keys: ['win', 'd'] },
  { id: 'desktop_next', label: 'Next virtual desktop', keys: ['ctrl', 'win', 'right'] },
  { id: 'desktop_prev', label: 'Previous virtual desktop', keys: ['ctrl', 'win', 'left'] },
  { id: 'app_next', label: 'Switch app / window: next', keys: null, special: 'app_next' },
  { id: 'app_prev', label: 'Switch app / window: previous', keys: null, special: 'app_prev' },
  { id: 'next_tab', label: 'Next tab (Ctrl+Tab)', keys: ['ctrl', 'tab'] },
  { id: 'prev_tab', label: 'Previous tab (Ctrl+Shift+Tab)', keys: ['ctrl', 'shift', 'tab'] },
  { id: 'alt_tab', label: 'Switch app (Alt+Tab)', keys: ['alt', 'tab'] },
  { id: 'win_up', label: 'Maximize window (Win+Up)', keys: ['win', 'up'] },
  { id: 'win_down', label: 'Restore / minimize (Win+Down)', keys: ['win', 'down'] },
  { id: 'snap_left', label: 'Snap left (Win+Left)', keys: ['win', 'left'] },
  { id: 'snap_right', label: 'Snap right (Win+Right)', keys: ['win', 'right'] },
  { id: 'search', label: 'Search (Win+S)', keys: ['win', 's'] },
  { id: 'quick_settings', label: 'Quick settings (Win+A)', keys: ['win', 'a'] },
  { id: 'notifications', label: 'Notifications (Win+N)', keys: ['win', 'n'] },
  { id: 'file_explorer', label: 'File Explorer (Win+E)', keys: ['win', 'e'] },
  { id: 'start', label: 'Start menu (Win)', keys: ['win'] },
  { id: 'escape', label: 'Escape', keys: ['escape'] },
  { id: 'back', label: 'Browser back (Alt+Left)', keys: ['alt', 'left'] },
  { id: 'forward', label: 'Browser forward (Alt+Right)', keys: ['alt', 'right'] },
];

const byId = new Map(ACTIONS.map((a) => [a.id, a]));
export const actionKeys = (id: string): KeyName[] | null => byId.get(id)?.keys ?? null;
export const actionSpecial = (id: string): ShortcutAction['special'] => byId.get(id)?.special;

export type SwipeDir = 'up' | 'down' | 'left' | 'right';
export type GestureSlot = `three_${SwipeDir}` | `four_${SwipeDir}`;

export const DEFAULT_GESTURES: Record<GestureSlot, string> = {
  three_up: 'task_view',
  three_down: 'show_desktop',
  // fingers move left -> content moves left -> the next app / desktop is to the right
  three_left: 'app_next',
  three_right: 'app_prev',
  four_up: 'win_up',
  four_down: 'win_down',
  four_left: 'desktop_next',
  four_right: 'desktop_prev',
};

/** Shortcut panel presets (keyboard tab). */
export const SHORTCUTS: { label: string; keys: KeyName[] }[] = [
  { label: 'Copy', keys: ['ctrl', 'c'] },
  { label: 'Paste', keys: ['ctrl', 'v'] },
  { label: 'Cut', keys: ['ctrl', 'x'] },
  { label: 'Undo', keys: ['ctrl', 'z'] },
  { label: 'Redo', keys: ['ctrl', 'y'] },
  { label: 'Select all', keys: ['ctrl', 'a'] },
  { label: 'Alt+Tab', keys: ['alt', 'tab'] },
  { label: 'Win+D', keys: ['win', 'd'] },
  { label: 'Save', keys: ['ctrl', 's'] },
  { label: 'Find', keys: ['ctrl', 'f'] },
  { label: 'Task View', keys: ['win', 'tab'] },
  { label: 'Close tab', keys: ['ctrl', 'w'] },
];
