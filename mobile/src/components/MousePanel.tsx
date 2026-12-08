import { useEffect, useRef, useState } from 'react';
import { updateSettings, useSettings } from '../config/settings';
import { haptic } from '../haptics';
import { controller } from '../state/app';
import { ChevronDown, ChevronUp } from './Icons';
import { PressButton, Slider } from './ui';
import { Trackpad } from './Trackpad';

type Btn = 'left' | 'right' | 'middle';

export function MousePanel({ connected }: { connected: boolean }) {
  const s = useSettings();
  const [dragLock, setDragLock] = useState(false);
  const [holdMode, setHoldMode] = useState(false);
  const [latched, setLatched] = useState<Btn | null>(null);
  const [speedOpen, setSpeedOpen] = useState(false);
  const railRef = useRef<HTMLDivElement>(null);
  const feel = () => s.haptics && haptic('light');

  // Anything still pressed is released on leaving the panel or losing the link.
  useEffect(() => () => controller.releaseAll(), []);
  useEffect(() => {
    if (!connected) {
      setDragLock(false);
      setLatched(null);
    }
  }, [connected]);

  const toggleDragLock = () => {
    feel();
    if (dragLock) controller.buttonUp('left');
    else controller.buttonDown('left');
    setDragLock(!dragLock);
  };

  const toggleHold = () => {
    feel();
    if (holdMode && latched) controller.buttonUp(latched);
    setLatched(null);
    setHoldMode(!holdMode);
  };

  const press = (b: Btn) => {
    if (holdMode) {
      if (latched === b) {
        controller.buttonUp(b);
        setLatched(null);
      } else {
        if (latched) controller.buttonUp(latched);
        controller.buttonDown(b);
        setLatched(b);
      }
    } else {
      controller.buttonDown(b);
    }
  };
  const release = (b: Btn) => {
    if (!holdMode) controller.buttonUp(b);
  };

  // Scroll rail: dragging up/down scrolls like two fingers would.
  useEffect(() => {
    const rail = railRef.current!;
    let id = -1;
    let y = 0;
    const down = (e: PointerEvent) => {
      e.preventDefault();
      id = e.pointerId;
      y = e.clientY;
      rail.setPointerCapture(id);
    };
    const move = (e: PointerEvent) => {
      if (e.pointerId !== id) return;
      e.preventDefault();
      controller.scroll(0, e.clientY - y);
      y = e.clientY;
    };
    const up = (e: PointerEvent) => {
      if (e.pointerId === id) id = -1;
    };
    const stop = (e: TouchEvent) => e.preventDefault();
    rail.addEventListener('pointerdown', down);
    rail.addEventListener('pointermove', move);
    rail.addEventListener('pointerup', up);
    rail.addEventListener('pointercancel', up);
    rail.addEventListener('touchmove', stop, { passive: false });
    return () => {
      rail.removeEventListener('pointerdown', down);
      rail.removeEventListener('pointermove', move);
      rail.removeEventListener('pointerup', up);
      rail.removeEventListener('pointercancel', up);
      rail.removeEventListener('touchmove', stop);
    };
  }, []);

  // Held scroll buttons speed up the longer they are held.
  const heldFor = useRef(0);
  const wheelStep = (dir: 1 | -1) => () => {
    heldFor.current += 1;
    controller.wheel(dir * Math.min(60, 14 + heldFor.current * 3));
  };
  const resetHeld = () => { heldFor.current = 0; };

  const mk = (b: Btn, label: string) => (
    <PressButton
      key={b} label={label + ' click'} haptic={feel}
      className={'mbtn ' + b + (latched === b ? ' latched' : '') + (b === 'left' && dragLock ? ' latched' : '')}
      onPress={() => press(b)} onRelease={() => release(b)}
    >
      {label}
    </PressButton>
  );

  const sliders = (
    <>
      <Slider label="Cursor speed" value={s.sensitivity} min={0.3} max={3} step={0.05}
        format={(v) => v.toFixed(2) + '×'} onChange={(v) => updateSettings({ sensitivity: v })} />
      <Slider label="Scroll speed" value={s.scrollSensitivity} min={0.3} max={3} step={0.05}
        format={(v) => v.toFixed(2) + '×'} onChange={(v) => updateSettings({ scrollSensitivity: v })} />
    </>
  );

  return (
    <div className={'mouse-panel' + (s.leftHanded ? ' lefty' : '')}>
      <div className="mouse-top">
        <Trackpad connected={connected} compact />
        <div className="scroll-col">
          <PressButton label="Scroll up" className="sbtn" repeatMs={50} onPress={wheelStep(1)} onRelease={resetHeld} haptic={feel}>
            <ChevronUp />
          </PressButton>
          <div className="rail" ref={railRef}><span>scroll</span></div>
          <PressButton label="Scroll down" className="sbtn" repeatMs={50} onPress={wheelStep(-1)} onRelease={resetHeld} haptic={feel}>
            <ChevronDown />
          </PressButton>
        </div>
      </div>
      <div className="mouse-btns">
        {mk('left', 'Left')}
        {mk('middle', 'Mid')}
        {mk('right', 'Right')}
      </div>
      <div className="chips">
        <button className={'chip' + (dragLock ? ' on' : '')} onClick={toggleDragLock} aria-pressed={dragLock}>
          Drag lock
        </button>
        <button className={'chip' + (holdMode ? ' on' : '')} onClick={toggleHold} aria-pressed={holdMode}>
          Click &amp; hold
        </button>
      </div>
      <div className="mouse-sliders">
        {sliders}
      </div>
      <button className={'speed-fab' + (speedOpen ? ' on' : '')} onClick={() => setSpeedOpen(!speedOpen)}
        aria-pressed={speedOpen} aria-label="Cursor and scroll speed">
        Speed
      </button>
      {speedOpen && <div className="speed-pop">{sliders}</div>}
    </div>
  );
}
