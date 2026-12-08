import { useState } from 'react';
import type { ConnectionState } from '../net/connection';
import { conn } from '../state/app';
import { ScanPairing } from './ScanPairing';
import { BatteryIcon, GearIcon, KeyboardIcon, LaptopIcon, Logo, MediaIcon, MouseIcon, TrackpadIcon } from './Icons';

export type Tab = 'trackpad' | 'mouse' | 'keyboard' | 'media';

export function TopBar({ c, onSettings }: { c: ConnectionState; onSettings: () => void }) {
  const live = c.status === 'connected';
  return (
    <header className="top">
      <div className="brand"><Logo /><span>MagicTracker</span></div>
      <div className="top-mid">
        {live && (
          <span className="host"><LaptopIcon width={15} height={15} />{c.host}</span>
        )}
        <span className={'status ' + (live ? 'ok' : c.status === 'unauthorized' ? 'bad' : 'wait')}>
          <i />{statusText(c)}
        </span>
        {live && c.battery && (
          <span className="batt" title="Laptop battery">
            <BatteryIcon width={15} height={15} />{c.battery.pct}%{c.battery.charging ? ' ⚡' : ''}
          </span>
        )}
      </div>
      <button className="icon-btn" onClick={onSettings} aria-label="Settings"><GearIcon /></button>
    </header>
  );
}

function statusText(c: ConnectionState): string {
  switch (c.status) {
    case 'connected': return c.latency !== null ? `Connected · ${c.latency} ms` : 'Connected';
    case 'connecting': return 'Connecting…';
    case 'reconnecting': return c.hostClosed ? 'Disconnected' : 'Reconnecting…';
    case 'unauthorized': return 'Not paired';
    case 'closed': return 'Disconnected';
    default: return 'Not paired';
  }
}

const TABS: { id: Tab; label: string; icon: JSX.Element }[] = [
  { id: 'trackpad', label: 'Trackpad', icon: <TrackpadIcon /> },
  { id: 'mouse', label: 'Mouse', icon: <MouseIcon /> },
  { id: 'keyboard', label: 'Keyboard', icon: <KeyboardIcon /> },
  { id: 'media', label: 'Media', icon: <MediaIcon /> },
];

export function BottomNav({ tab, onTab }: { tab: Tab; onTab: (t: Tab) => void }) {
  return (
    <nav className="nav" aria-label="Mode">
      {TABS.map((t) => (
        <button key={t.id} className={tab === t.id ? 'on' : ''} onClick={() => onTab(t.id)} aria-current={tab === t.id}>
          {t.icon}<span>{t.label}</span>
        </button>
      ))}
    </nav>
  );
}

/** One-time hint for Safari users who have not installed the app yet. */
export function InstallHint() {
  const standalone = (navigator as unknown as { standalone?: boolean }).standalone === true;
  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent);
  let dismissed = false;
  try { dismissed = localStorage.getItem('airtrack.installHint') === '1'; } catch { /* ignore */ }
  const [hidden, setHidden] = useState(dismissed);
  if (!ios || standalone || hidden) return null;
  return (
    <div className="hint-bar">
      <span>Tip: Share → <b>Add to Home Screen</b> for full-screen use.</span>
      <button onClick={() => { setHidden(true); try { localStorage.setItem('airtrack.installHint', '1'); } catch { /* ignore */ } }} aria-label="Dismiss">✕</button>
    </div>
  );
}

export function StatusOverlay({ c }: { c: ConnectionState }) {
  if (c.status === 'connected') return null;
  const unpaired = c.status === 'idle' || c.status === 'unauthorized';
  return (
    <div className="overlay">
      <div className="overlay-card">
        <Logo size={40} />
        {unpaired ? (
          <>
            <h2>{c.denied ? 'Not allowed' : c.status === 'unauthorized' ? 'Pairing expired' : 'Pair with your computer'}</h2>
            {c.denied && <p>The person at the computer did not accept this phone.</p>}
            <p>Open <b>MagicTracker</b> on your computer, tap <b>Scan QR code</b> below and take a photo of the QR code on its screen.</p>
            <ScanPairing />
          </>
        ) : c.status === 'closed' ? (
          <>
            <h2>Disconnected</h2>
            <p>The computer ended this session, or another phone took over.</p>
            <button className="btn primary" onClick={() => conn.restart()}>Reconnect</button>
          </>
        ) : (
          <>
            <div className="spinner" />
            {c.awaitingApproval ? (
              <>
                <h2>Waiting for approval</h2>
                <p>Click <b>Yes</b> in the MagicTracker window on the computer to allow this phone.</p>
              </>
            ) : c.hostClosed ? (
              <>
                <h2>Disconnected</h2>
                <p><b>MagicTracker</b> was closed on the computer. Open it again and this phone reconnects by itself.</p>
              </>
            ) : (
              <>
                <h2>{c.status === 'connecting' ? 'Connecting…' : 'Reconnecting…'}</h2>
                <p>Make sure both devices are on the same network (or the phone's hotspot) and MagicTracker is running on the computer.</p>
              </>
            )}
          </>
        )}
      </div>
    </div>
  );
}
