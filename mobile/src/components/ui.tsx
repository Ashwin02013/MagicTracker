import { useRef, type PointerEvent as RPE, type ReactNode } from 'react';

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="sec">
      <h3>{title}</h3>
      <div className="sec-body">{children}</div>
    </section>
  );
}

export function Row({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <div className="row">
      <div className="row-label">
        <span>{label}</span>
        {hint && <small>{hint}</small>}
      </div>
      <div className="row-ctl">{children}</div>
    </div>
  );
}

export function Slider(props: {
  label: string; value: number; min: number; max: number; step: number;
  format?: (v: number) => string; onChange: (v: number) => void; hint?: string;
}) {
  const { label, value, min, max, step, format, onChange, hint } = props;
  return (
    <div className="slider">
      <div className="slider-head">
        <span>{label}</span>
        <b>{format ? format(value) : value}</b>
      </div>
      <input
        type="range" min={min} max={max} step={step} value={value}
        style={{ ['--pct' as string]: `${((value - min) / (max - min)) * 100}%` }}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        aria-label={label}
      />
      {hint && <small>{hint}</small>}
    </div>
  );
}

export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button
      role="switch" aria-checked={checked} aria-label={label}
      className={'toggle' + (checked ? ' on' : '')} onClick={() => onChange(!checked)}
    >
      <i />
    </button>
  );
}

export function Segmented<T extends string>(props: {
  value: T; options: { value: T; label: string }[]; onChange: (v: T) => void;
}) {
  return (
    <div className="seg" role="radiogroup">
      {props.options.map((o) => (
        <button
          key={o.value} role="radio" aria-checked={props.value === o.value}
          className={props.value === o.value ? 'on' : ''} onClick={() => props.onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/**
 * Button that acts like a physical key: fires on press, and optionally
 * auto-repeats while held. Always stops on release / cancel / leave.
 */
export function PressButton(props: {
  onPress: () => void; onRelease?: () => void; repeatMs?: number; className?: string;
  children: ReactNode; label: string; haptic?: () => void;
}) {
  const timers = useRef<{ delay?: number; rep?: number }>({});
  const stop = () => {
    window.clearTimeout(timers.current.delay);
    window.clearInterval(timers.current.rep);
    timers.current = {};
  };
  const down = (e: RPE) => {
    e.preventDefault();
    (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
    props.haptic?.();
    props.onPress();
    if (props.repeatMs) {
      timers.current.delay = window.setTimeout(() => {
        timers.current.rep = window.setInterval(props.onPress, props.repeatMs);
      }, 380);
    }
  };
  const up = () => {
    if (!timers.current.delay && !timers.current.rep && !props.onRelease) return;
    stop();
    props.onRelease?.();
  };
  return (
    <button
      className={'key ' + (props.className ?? '')} aria-label={props.label}
      onPointerDown={down} onPointerUp={up} onPointerCancel={up}
      onContextMenu={(e) => e.preventDefault()}
    >
      {props.children}
    </button>
  );
}
