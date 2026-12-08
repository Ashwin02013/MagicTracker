import { useEffect, useRef } from 'react';
import { gestureConfigFrom } from '../gestures/types';
import { GestureEngine } from '../gestures/engine';
import { useSettings } from '../config/settings';
import { controller } from '../state/app';

interface Props { connected: boolean; compact?: boolean }

/**
 * The touch surface. All pointer handling is imperative (no React state in the
 * hot path) so a touch never triggers a re-render.
 */
export function Trackpad({ connected, compact }: Props) {
  const padRef = useRef<HTMLDivElement>(null);
  const dotsRef = useRef<HTMLDivElement>(null);
  const hintRef = useRef<HTMLDivElement>(null);
  const engineRef = useRef<GestureEngine | null>(null);
  const settings = useSettings();

  // Engine lives for the lifetime of the pad; thresholds follow settings.
  useEffect(() => {
    const engine = new GestureEngine(controller, gestureConfigFrom(settings));
    engineRef.current = engine;
    const pad = padRef.current!;
    const dots = dotsRef.current!;
    const dotEls = new Map<number, HTMLElement>();
    let rect = pad.getBoundingClientRect();
    let flashTimer = 0;

    const place = (el: HTMLElement, x: number, y: number) => {
      el.style.transform = `translate3d(${x - rect.left}px, ${y - rect.top}px, 0) translate(-50%, -50%)`;
    };

    controller.onFeedback = (kind) => {
      pad.dataset.flash = kind;
      window.clearTimeout(flashTimer);
      flashTimer = window.setTimeout(() => delete pad.dataset.flash, 140);
    };

    const down = (e: PointerEvent) => {
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      e.preventDefault();
      rect = pad.getBoundingClientRect();
      try { pad.setPointerCapture(e.pointerId); } catch { /* already gone */ }
      const el = document.createElement('i');
      el.className = 'touch-dot';
      place(el, e.clientX, e.clientY);
      dots.appendChild(el);
      dotEls.set(e.pointerId, el);
      hintRef.current?.classList.add('gone');
      engine.down(e.pointerId, e.clientX, e.clientY, e.timeStamp);
    };
    const move = (e: PointerEvent) => {
      if (!dotEls.has(e.pointerId)) return;
      e.preventDefault();
      const events = typeof e.getCoalescedEvents === 'function' ? e.getCoalescedEvents() : [];
      const list = events.length ? events : [e];
      for (const ev of list) engine.move(e.pointerId, ev.clientX, ev.clientY, ev.timeStamp);
      place(dotEls.get(e.pointerId)!, e.clientX, e.clientY);
    };
    const end = (e: PointerEvent) => {
      if (!dotEls.has(e.pointerId)) return;
      e.preventDefault();
      engine.up(e.pointerId, e.timeStamp);
      const el = dotEls.get(e.pointerId)!;
      dotEls.delete(e.pointerId);
      el.classList.add('out');
      window.setTimeout(() => el.remove(), 220);
    };
    const cancel = () => {
      engine.cancel();
      dotEls.forEach((el) => el.remove());
      dotEls.clear();
    };
    const onHide = () => { if (document.visibilityState !== 'visible') cancel(); };
    const stopTouch = (e: TouchEvent) => e.preventDefault(); // no page scroll / zoom / rubber-band

    pad.addEventListener('pointerdown', down);
    pad.addEventListener('pointermove', move);
    pad.addEventListener('pointerup', end);
    pad.addEventListener('pointercancel', cancel);
    pad.addEventListener('touchstart', stopTouch, { passive: false });
    pad.addEventListener('touchmove', stopTouch, { passive: false });
    window.addEventListener('blur', cancel);
    document.addEventListener('visibilitychange', onHide);
    return () => {
      pad.removeEventListener('pointerdown', down);
      pad.removeEventListener('pointermove', move);
      pad.removeEventListener('pointerup', end);
      pad.removeEventListener('pointercancel', cancel);
      pad.removeEventListener('touchstart', stopTouch);
      pad.removeEventListener('touchmove', stopTouch);
      window.removeEventListener('blur', cancel);
      document.removeEventListener('visibilitychange', onHide);
      window.clearTimeout(flashTimer);
      cancel(); // releases a held drag button
      controller.onFeedback = () => {};
      engineRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    engineRef.current?.setConfig(gestureConfigFrom(settings));
  }, [settings.tapSensitivity, settings.doubleClickInterval, settings.threeFinger, settings.fourFinger, settings.tapDrag]);

  // Losing the connection must never leave a button pressed on either side.
  useEffect(() => {
    if (!connected) engineRef.current?.cancel();
  }, [connected]);

  return (
    <div className={'pad' + (compact ? ' compact' : '')} ref={padRef} data-connected={connected}>
      <div className="pad-grain" />
      <div className="pad-hint" ref={hintRef}>
        {compact ? (
          <span>Move · tap to click · hold to drag</span>
        ) : (
          <>
            <b>Trackpad</b>
            <span>1 finger · move &amp; tap</span>
            <span>2 fingers · scroll &amp; tap for right-click</span>
            <span>3–4 fingers · swipe for shortcuts</span>
            <span>Press &amp; hold · drag</span>
          </>
        )}
      </div>
      <div className="pad-dots" ref={dotsRef} />
    </div>
  );
}
