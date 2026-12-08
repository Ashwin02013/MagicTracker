import { useEffect, useState } from 'react';
import { ACTIONS, type GestureSlot, type SwipeDir } from '../config/actions';
import { resetSettings, updateSettings, useSettings, type ThemeName } from '../config/settings';
import { conn, displayGet, displayKeep, displayRevert, displaySet, forgetLaptop, hasToken } from '../state/app';
import type { DisplayOrientation } from '../types/protocol';
import { useConnection } from '../net/connection';
import { CloseIcon } from './Icons';
import { Row, Section, Segmented, Slider, Toggle } from './ui';

const DIRS: { d: SwipeDir; label: string }[] = [
  { d: 'up', label: 'Swipe up' }, { d: 'down', label: 'Swipe down' },
  { d: 'left', label: 'Swipe left' }, { d: 'right', label: 'Swipe right' },
];

function GestureSelect({ slot, label }: { slot: GestureSlot; label: string }) {
  const s = useSettings();
  return (
    <Row label={label}>
      <select
        className="select" value={s.gestures[slot]} aria-label={label}
        onChange={(e) => updateSettings({ gestures: { ...s.gestures, [slot]: e.target.value } })}
      >
        {ACTIONS.map((a) => <option key={a.id} value={a.id}>{a.label}</option>)}
      </select>
    </Row>
  );
}

const ORIENTATIONS: { value: DisplayOrientation; label: string }[] = [
  { value: 'landscape', label: 'Landscape' },
  { value: 'portrait', label: 'Portrait' },
  { value: 'landscape-flipped', label: 'Landscape (flipped)' },
  { value: 'portrait-flipped', label: 'Portrait (flipped)' },
];

/** Rotates the laptop / PC screen, like Windows' Display orientation menu, with a "keep changes?" safety net. */
function DisplaySection() {
  const c = useConnection(conn);
  const d = c.display;
  const connected = c.status === 'connected';
  const [left, setLeft] = useState(0);

  useEffect(() => {
    if (connected) displayGet();
  }, [connected]);

  useEffect(() => {
    if (!d.revertAt) { setLeft(0); return; }
    const tick = () => setLeft(Math.max(0, Math.ceil((d.revertAt! - Date.now()) / 1000)));
    tick();
    const id = window.setInterval(tick, 250);
    return () => window.clearInterval(id);
  }, [d.revertAt]);

  const hint = !connected ? 'Connect to your computer first'
    : d.supported === false ? d.why ?? 'Not available on this computer'
    : d.error ?? "Rotates your computer's main screen";

  return (
    <Section title="Computer display">
      <Row label="Display orientation" hint={hint}>
        <select
          className="select" aria-label="Display orientation"
          value={d.orientation ?? ''} disabled={!connected || d.supported === false || d.busy || d.revertAt !== null}
          onChange={(e) => displaySet(e.target.value as DisplayOrientation)}
        >
          {d.orientation === null && <option value="" disabled>{d.supported === false ? 'Not available' : '…'}</option>}
          {ORIENTATIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
      </Row>
      {d.revertAt !== null && (
        <div className="keep-box" role="alert">
          <b>Keep this display orientation?</b>
          <small>Going back to the previous one in {left} s.</small>
          <div className="btn-row">
            <button className="btn primary" onClick={displayKeep}>Keep changes</button>
            <button className="btn" onClick={displayRevert}>Revert</button>
          </div>
        </div>
      )}
    </Section>
  );
}

export function SettingsSheet({ onClose }: { onClose: () => void }) {
  const s = useSettings();
  const c = useConnection(conn);
  const standalone = (navigator as unknown as { standalone?: boolean }).standalone === true ||
    window.matchMedia('(display-mode: standalone)').matches;
  const x = (v: number) => v.toFixed(2) + '×';

  return (
    <div className="sheet-wrap" role="dialog" aria-modal="true" aria-label="Settings">
      <div className="sheet-backdrop" onClick={onClose} />
      <div className="sheet" data-scroll>
        <header>
          <h2>Settings</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close settings"><CloseIcon /></button>
        </header>

        <Section title="Pointer">
          <Slider label="Cursor sensitivity" value={s.sensitivity} min={0.3} max={3} step={0.05} format={x}
            onChange={(v) => updateSettings({ sensitivity: v })} />
          <Slider label="Cursor acceleration" value={s.acceleration} min={0} max={1} step={0.05}
            format={(v) => (v === 0 ? 'Off' : Math.round(v * 100) + '%')} onChange={(v) => updateSettings({ acceleration: v })}
            hint="Faster finger movement travels further." />
          <Slider label="Pointer smoothing" value={s.smoothing} min={0} max={0.8} step={0.05}
            format={(v) => (v === 0 ? 'Off' : Math.round(v * 100) + '%')} onChange={(v) => updateSettings({ smoothing: v })}
            hint="Softens jitter; adds a little lag when on." />
          <Slider label="Maximum speed" value={s.maxSpeed} min={1000} max={12000} step={250}
            format={(v) => Math.round(v / 100) / 10 + 'k px/s'} onChange={(v) => updateSettings({ maxSpeed: v })} />
        </Section>

        <Section title="Scrolling &amp; taps">
          <Slider label="Scroll sensitivity" value={s.scrollSensitivity} min={0.3} max={3} step={0.05} format={x}
            onChange={(v) => updateSettings({ scrollSensitivity: v })} />
          <Row label="Natural scrolling" hint="Content follows your fingers (on = like your laptop touchpad)">
            <Toggle label="Natural scrolling" checked={s.naturalScroll} onChange={(v) => updateSettings({ naturalScroll: v })} />
          </Row>
          <Row label="Tap and drag to select" hint="Tap, then touch again and move to select text or drag (like a laptop touchpad). Press and hold also drags.">
            <Toggle label="Tap and drag to select" checked={s.tapDrag} onChange={(v) => updateSettings({ tapDrag: v })} />
          </Row>
          <Row label="Keep phone screen on" hint="Stops the phone locking (and disconnecting) while you use MagicTracker, e.g. while watching a video on the laptop.">
            <Toggle label="Keep phone screen on" checked={s.keepAwake} onChange={(v) => updateSettings({ keepAwake: v })} />
          </Row>
          <Row label="Pinch to zoom" hint="Whole screen = magnify everything like Windows Magnifier (Windows only). This app = zoom just the window under the cursor.">
            <select
              className="select" aria-label="Pinch to zoom" value={s.pinchMode}
              onChange={(e) => updateSettings({ pinchMode: e.target.value as 'screen' | 'app' })}
            >
              <option value="screen">Whole screen</option>
              <option value="app">App under cursor</option>
            </select>
          </Row>
          <Slider label="Tap sensitivity" value={s.tapSensitivity} min={0} max={1} step={0.05}
            format={(v) => (v < 0.34 ? 'Strict' : v < 0.67 ? 'Normal' : 'Forgiving')}
            onChange={(v) => updateSettings({ tapSensitivity: v })} />
          <Slider label="Double-click interval" value={s.doubleClickInterval} min={150} max={500} step={10}
            format={(v) => v + ' ms'} onChange={(v) => updateSettings({ doubleClickInterval: v })}
            hint="Second tap within this time gets extra tolerance. Windows still decides what counts as a double-click." />
        </Section>

        <Section title="Gestures">
          <Row label="3-finger gestures"><Toggle label="3-finger gestures" checked={s.threeFinger} onChange={(v) => updateSettings({ threeFinger: v })} /></Row>
          {s.threeFinger && DIRS.map(({ d, label }) => <GestureSelect key={'t' + d} slot={`three_${d}`} label={'3 fingers · ' + label} />)}
          <Row label="4-finger gestures"><Toggle label="4-finger gestures" checked={s.fourFinger} onChange={(v) => updateSettings({ fourFinger: v })} /></Row>
          {s.fourFinger && DIRS.map(({ d, label }) => <GestureSelect key={'f' + d} slot={`four_${d}`} label={'4 fingers · ' + label} />)}
        </Section>

        <Section title="Feel &amp; layout">
          <Row label="Haptic feedback" hint="iOS 17.4 or later">
            <Toggle label="Haptic feedback" checked={s.haptics} onChange={(v) => updateSettings({ haptics: v })} />
          </Row>
          <Row label="Left-handed mode" hint="Mirrors the mouse layout">
            <Toggle label="Left-handed mode" checked={s.leftHanded} onChange={(v) => updateSettings({ leftHanded: v })} />
          </Row>
          <Row label="Theme">
            <Segmented<ThemeName> value={s.theme} onChange={(v) => updateSettings({ theme: v })}
              options={[{ value: 'charcoal', label: 'Charcoal' }, { value: 'midnight', label: 'Midnight' }, { value: 'light', label: 'Light' }]} />
          </Row>
        </Section>

        <DisplaySection />

        <Section title="Connection">
          <Row label="Auto-reconnect"><Toggle label="Auto-reconnect" checked={s.autoReconnect} onChange={(v) => updateSettings({ autoReconnect: v })} /></Row>
          <Row label="This iPhone's name">
            <input className="text-in" value={s.deviceName} maxLength={32} aria-label="Device name"
              onChange={(e) => updateSettings({ deviceName: e.target.value })} />
          </Row>
          <Row label="Laptop" hint={c.status === 'connected' ? 'Connected' : c.status}>
            <span className="muted">{c.host || '—'}</span>
          </Row>
          <div className="btn-row">
            {c.status === 'connected' ? (
              <button className="btn" onClick={() => conn.stop()}>Disconnect</button>
            ) : (
              <button className="btn primary" disabled={!hasToken()} onClick={() => conn.restart()}>Reconnect</button>
            )}
            <button className="btn danger" onClick={() => { if (confirm('Forget this laptop? You will need to scan its QR code again.')) { forgetLaptop(); onClose(); } }}>
              Forget this laptop
            </button>
          </div>
          {c.devices.length > 0 && (
            <div className="devices">
              <small>Phones paired with this laptop</small>
              {c.devices.map((d) => (
                <div className="device" key={d.id}>
                  <div>
                    <b>{d.name}{d.self ? ' (this iPhone)' : ''}</b>
                    <small>{d.connected ? 'Connected' : 'Not connected'}</small>
                  </div>
                  <div className="device-actions">
                    {c.myRole === 'owner' && d.connected && !d.self && <button className="btn sm" onClick={() => conn.send({ t: 'kick', id: d.id })}>Disconnect</button>}
                    {(c.myRole === 'owner' || d.self) && <button className="btn sm danger" onClick={() => {
                      if (confirm(`Unpair ${d.self ? 'this iPhone' : d.name}?`)) {
                        conn.send({ t: 'unpair', id: d.id });
                        if (d.self) { forgetLaptop(); onClose(); }
                      }
                    }}>Unpair</button>}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Section>

        <Section title="Diagnostics">
          <Diagnostics />
        </Section>

        <Section title="Install on Home Screen">
          {standalone ? (
            <p className="muted">MagicTracker is running full-screen from your Home Screen.</p>
          ) : (
            <p className="muted">
              In Safari tap <b>Share</b> → <b>Add to Home Screen</b> for a full-screen app without the browser bar.
              Do it from the page you opened by scanning the QR code so the pairing is kept.
            </p>
          )}
        </Section>

        <div className="btn-row end">
          <button className="btn" onClick={() => { if (confirm('Reset all settings to defaults?')) resetSettings(); }}>Reset settings</button>
        </div>
      </div>
    </div>
  );
}

function fmtDuration(ms: number): string {
  const s = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return h ? `${h} h ${m} min` : m ? `${m} min ${s % 60} s` : `${s} s`;
}

/** Only measured values: nothing here is estimated. */
function Diagnostics() {
  const c = useConnection(conn);
  const [, tick] = useState(0);
  useEffect(() => {
    const id = window.setInterval(() => tick((n) => n + 1), 1000);
    return () => window.clearInterval(id);
  }, []);
  const d = c.diag;
  const live = c.status === 'connected';
  // A ping still waiting for its answer is not a loss, so leave the newest one out.
  const settled = Math.max(0, d.pingsSent - 1);
  const lost = Math.max(0, settled - d.pongsReceived);
  return (
    <dl className="diag">
      <dt>Status</dt><dd>{c.status}</dd>
      <dt>Laptop</dt><dd>{c.host || '—'}</dd>
      <dt>Connection</dt><dd>{window.location.hostname}{window.location.protocol === 'https:' ? ' (secure)' : ' (local network, not encrypted)'}</dd>
      <dt>This phone's role</dt><dd>{c.myRole}</dd>
      <dt>Controlling the laptop</dt><dd>{live ? (c.hasControl ? 'yes' : 'no') : '—'}</dd>
      <dt>Connected for</dt><dd>{live && d.connectedAt ? fmtDuration(Date.now() - d.connectedAt) : '—'}</dd>
      <dt>Round-trip latency</dt><dd>{live && c.latency !== null ? `${c.latency} ms` : '—'}</dd>
      <dt>Heartbeats lost</dt><dd>{live && settled > 0 ? `${lost} of ${settled}` : '—'}</dd>
      <dt>Last reply from laptop</dt><dd>{live && d.lastPongAt ? `${Math.round((Date.now() - d.lastPongAt) / 1000)} s ago` : '—'}</dd>
      <dt>Reconnections this session</dt><dd>{d.reconnects}</dd>
    </dl>
  );
}
