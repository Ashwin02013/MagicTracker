import { getSettings, subscribeSettings } from '../config/settings';
import type { Connection } from '../net/connection';

type Sentinel = { release(): Promise<void>; addEventListener(t: string, l: () => void): void };

/**
 * Keep the phone screen on while connected, so the connection isn't dropped when the phone auto-locks
 * (e.g. while you watch a video on the laptop).
 *
 * 1. Screen Wake Lock API where the browser allows it (needs https, so it is not used for http://192.168.x.x pages).
 * 2. Otherwise a tiny silent looping video, the trick every browser treats as "the user is watching something"
 *    and so keeps the screen on. It works on plain http. Phones only let a video start after a touch, so it
 *    starts on the first touch after connecting.
 */
export function startWakeLock(conn: Connection): void {
  const nav = navigator as unknown as { wakeLock?: { request(t: 'screen'): Promise<Sentinel> } };
  const useApi = !!nav.wakeLock && window.isSecureContext;
  let sentinel: Sentinel | null = null;
  let pending = false;
  let video: HTMLVideoElement | null = null;

  const want = () =>
    getSettings().keepAwake && conn.getState().status === 'connected' && document.visibilityState === 'visible';

  const ensureVideo = (): HTMLVideoElement => {
    if (video) return video;
    const v = document.createElement('video');
    v.setAttribute('playsinline', '');
    v.setAttribute('webkit-playsinline', '');
    v.muted = true;
    v.loop = true;
    v.src = '/nosleep.mp4';
    // Not display:none (some browsers then stop it); a 1px transparent element that ignores touches.
    v.style.cssText = 'position:fixed;left:0;bottom:0;width:1px;height:1px;opacity:0.01;pointer-events:none;';
    document.body.appendChild(v);
    video = v;
    return v;
  };

  const sync = async () => {
    if (want()) {
      if (useApi) {
        if (sentinel || pending) return;
        pending = true;
        try {
          sentinel = await nav.wakeLock!.request('screen');
          sentinel.addEventListener('release', () => { sentinel = null; });
        } catch {
          sentinel = null; // denied (low battery etc.): try again on the next change
        } finally {
          pending = false;
        }
      } else {
        const v = ensureVideo();
        if (v.paused) { try { await v.play(); } catch { /* needs a touch first: retried below */ } }
      }
    } else {
      if (sentinel) {
        const s = sentinel;
        sentinel = null;
        try { await s.release(); } catch { /* already released */ }
      }
      if (video && !video.paused) video.pause();
    }
  };

  conn.subscribe(() => { void sync(); });
  subscribeSettings(() => { void sync(); });
  document.addEventListener('visibilitychange', () => { void sync(); });
  // A video may only start from a touch: retry on every touch while we want the screen on and it isn't playing.
  document.addEventListener('pointerdown', () => { if (!useApi && want() && (!video || video.paused)) void sync(); }, { passive: true });
  void sync();
}
