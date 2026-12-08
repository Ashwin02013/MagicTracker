/** Wire protocol shared with the Windows companion (see docs/PROTOCOL.md). */
export const PROTOCOL_VERSION = 1;

export type MouseButton = 'l' | 'r' | 'm';
export type ButtonAction = 'down' | 'up' | 'click';

export type KeyName =
  | 'backspace' | 'tab' | 'enter' | 'escape' | 'space'
  | 'pageup' | 'pagedown' | 'end' | 'home'
  | 'left' | 'up' | 'right' | 'down' | 'insert' | 'delete'
  | 'ctrl' | 'shift' | 'alt' | 'win'
  | 'minus' | 'equals' | 'comma' | 'period' | 'slash' | 'semicolon' | 'quote'
  | 'lbracket' | 'rbracket' | 'backslash' | 'backtick'
  | 'f1' | 'f2' | 'f3' | 'f4' | 'f5' | 'f6' | 'f7' | 'f8' | 'f9' | 'f10' | 'f11' | 'f12'
  | 'a' | 'b' | 'c' | 'd' | 'e' | 'f' | 'g' | 'h' | 'i' | 'j' | 'k' | 'l' | 'm'
  | 'n' | 'o' | 'p' | 'q' | 'r' | 's' | 't' | 'u' | 'v' | 'w' | 'x' | 'y' | 'z'
  | '0' | '1' | '2' | '3' | '4' | '5' | '6' | '7' | '8' | '9';

export type MediaKey = 'playpause' | 'next' | 'prev' | 'volup' | 'voldown' | 'mute';

export type DisplayOrientation = 'landscape' | 'portrait' | 'landscape-flipped' | 'portrait-flipped';

export type HostOs = 'win' | 'mac' | 'linux';

export interface Battery { pct: number; charging: boolean }
export interface DeviceInfo { id: string; name: string; connected: boolean; self: boolean; role?: 'owner' | 'trusted' | 'guest' }

export type ClientMessage =
  | { t: 'hello'; v: number; token?: string; cred?: string; id: string; name: string }
  | { t: 'ping'; ts: number }
  /** ask to become the one phone that drives the laptop */
  | { t: 'take' }
  /** relative pointer motion in phone CSS px; dt = ms covered by this batch */
  | { t: 'mv'; dx: number; dy: number; dt: number }
  /** scroll amounts in Windows wheel direction: dy>0 up, dx>0 right */
  | { t: 'sc'; dx: number; dy: number }
  /** pinch zoom: Ctrl + wheel; d > 0 zooms in */
  | { t: 'zoom'; d: number; m?: 'screen' | 'app' }
  | { t: 'bt'; b: MouseButton; a: ButtonAction }
  | { t: 'key'; k: KeyName; a?: 'press' | 'down' | 'up' }
  | { t: 'combo'; keys: KeyName[] }
  | { t: 'txt'; s: string }
  | { t: 'media'; k: MediaKey }
  | { t: 'cfg'; sens?: number; accel?: number; smooth?: number; maxSpeed?: number; scroll?: number }
  /** read / change / confirm / undo the computer's display orientation */
  | { t: 'display'; a: 'get' | 'set' | 'keep' | 'revert'; o?: DisplayOrientation }
  | { t: 'kick'; id: string }
  | { t: 'unpair'; id: string }
  | { t: 'bye' };

export type ServerMessage =
  | { t: 'hello_ok'; v: number; app: string; host: string; os?: HostOs; battery: Battery | null; devices: DeviceInfo[]; role?: 'owner' | 'trusted' | 'guest'; cred?: string; control?: boolean }
  | { t: 'pending' }
  | { t: 'control'; you: boolean; by: string | null }
  | { t: 'pong'; ts: number }
  | { t: 'err'; code: 'auth' | 'busy' | string }
  | { t: 'devices'; list: DeviceInfo[] }
  | { t: 'status'; battery: Battery | null }
  | {
      t: 'display'; o: DisplayOrientation | null; supported?: boolean; why?: string; ok?: boolean;
      err?: string; revert?: number; kept?: boolean; reverted?: boolean;
    };

export type ConnectionStatus =
  | 'idle'          // no pairing token yet
  | 'connecting'
  | 'connected'
  | 'reconnecting'
  | 'unauthorized'  // token rejected / unpaired: user must re-scan
  | 'closed';       // user disconnected, or replaced by a newer session

/** WebSocket close codes used by the server. */
export const CLOSE = { AUTH: 4401, REPLACED: 4409, HOST: 4410, SHUTDOWN: 4411, BUSY: 4429 } as const;
