import { forgetToken, getCred, saveCred, getDeviceId, getSettings, resolveToken, saveToken } from '../config/settings';
import { parsePairingLink } from '../pairing/scan';
import { Connection } from '../net/connection';
import type { DisplayOrientation } from '../types/protocol';
import { InputController } from '../net/controller';
import { startWakeLock } from './wakelock';

/** Singletons: the socket and input controller outlive React renders. */
let token: string | null = resolveToken(window.location.search);

/** Make "Add to Home Screen" carry the pairing token (the Home Screen app has its own storage). */
function syncManifestLink(): void {
  try {
    const link = document.querySelector<HTMLLinkElement>('link[rel="manifest"]');
    if (link) link.href = token ? `/manifest.webmanifest?t=${encodeURIComponent(token)}` : '/manifest.webmanifest';
  } catch {
    /* ignore */
  }
}
syncManifestLink();

export const conn = new Connection({
  url: () => `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}/ws`,
  token: () => token,
  cred: getCred,
  onCred: saveCred,
  deviceId: getDeviceId(),
  deviceName: () => getSettings().deviceName || 'iPhone',
  autoReconnect: () => getSettings().autoReconnect,
});

export const controller = new InputController(conn);

export function startApp(): void {
  conn.start();
  startWakeLock(conn);
}

/** Forget this laptop's pairing token on the phone and go back to the pairing screen. */
export function forgetLaptop(): void {
  conn.stop();
  forgetToken();
  token = null;
  conn.restart();
}

export function hasToken(): boolean {
  return token !== null;
}

/**
 * Pair from a scanned / pasted link. Same laptop address: just store the token and connect.
 * Different address (laptop IP changed): open the new link so the page loads from the right place.
 */
export function pairFromLink(text: string): 'ok' | 'navigating' | 'invalid' {
  const target = parsePairingLink(text);
  if (!target) return 'invalid';
  if (target.host === window.location.host) {
    saveToken(target.token);
    token = target.token;
    syncManifestLink();
    conn.restart();
    return 'ok';
  }
  window.location.href = target.url;
  return 'navigating';
}

/** Computer display orientation (Windows: Settings > System > Display > Display orientation). */
export function displayGet(): void {
  conn.send({ t: 'display', a: 'get' });
}
export function displaySet(o: DisplayOrientation): void {
  conn.markDisplayBusy();
  conn.send({ t: 'display', a: 'set', o });
}
export function displayKeep(): void {
  conn.send({ t: 'display', a: 'keep' });
}
export function displayRevert(): void {
  conn.send({ t: 'display', a: 'revert' });
}
