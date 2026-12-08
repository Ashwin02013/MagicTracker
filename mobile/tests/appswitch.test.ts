import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { actionSpecial, DEFAULT_GESTURES } from '../src/config/actions';
import { InputController } from '../src/net/controller';
import type { Connection } from '../src/net/connection';
import type { ClientMessage } from '../src/types/protocol';

function fakeConn(os: 'win' | 'mac' | 'linux') {
  const sent: ClientMessage[] = [];
  const conn = { send: (m: ClientMessage) => (sent.push(m), true), getState: () => ({ hostOs: os }) };
  return { conn: conn as unknown as Connection, sent };
}

describe('3-finger app switching', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal('window', { setTimeout, clearTimeout, setInterval, clearInterval, localStorage: undefined });
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('defaults map 3-finger left/right to app switching', () => {
    expect(actionSpecial(DEFAULT_GESTURES.three_left)).toBe('app_next');
    expect(actionSpecial(DEFAULT_GESTURES.three_right)).toBe('app_prev');
  });

  it('holds Alt across swipes, steps with Tab, and releases Alt afterwards', () => {
    const { conn, sent } = fakeConn('win');
    const c = new InputController(conn);
    c.appSwitch('next');
    c.appSwitch('next');
    c.appSwitch('prev');
    expect(sent).toEqual([
      { t: 'key', k: 'alt', a: 'down' },
      { t: 'key', k: 'tab', a: 'press' },
      { t: 'key', k: 'tab', a: 'press' },
      { t: 'key', k: 'shift', a: 'down' },
      { t: 'key', k: 'tab', a: 'press' },
      { t: 'key', k: 'shift', a: 'up' },
    ]);
    sent.length = 0;
    vi.advanceTimersByTime(1000);
    expect(sent).toEqual([{ t: 'key', k: 'alt', a: 'up' }]);
  });

  it('uses Command (sent as ctrl) on a Mac', () => {
    const { conn, sent } = fakeConn('mac');
    new InputController(conn).appSwitch('next');
    expect(sent[0]).toEqual({ t: 'key', k: 'ctrl', a: 'down' });
  });

  it('releases the modifier when the controller is disposed', () => {
    const { conn, sent } = fakeConn('linux');
    const c = new InputController(conn);
    c.appSwitch('next');
    sent.length = 0;
    c.dispose();
    expect(sent).toEqual([{ t: 'key', k: 'alt', a: 'up' }]);
  });
});
