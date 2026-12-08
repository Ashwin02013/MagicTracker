import { useEffect, useState } from 'react';
import { BottomNav, InstallHint, StatusOverlay, TopBar, type Tab } from './components/Chrome';
import { KeyboardPanel } from './components/KeyboardPanel';
import { MediaPanel } from './components/MediaPanel';
import { MousePanel } from './components/MousePanel';
import { SettingsSheet } from './components/SettingsSheet';
import { Trackpad } from './components/Trackpad';
import { useSettings } from './config/settings';
import { useConnection } from './net/connection';
import { conn, controller } from './state/app';

export default function App() {
  const s = useSettings();
  const c = useConnection(conn);
  const [tab, setTab] = useState<Tab>('trackpad');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const connected = c.status === 'connected';

  // Theme + handedness on <html> so CSS variables apply everywhere.
  useEffect(() => {
    document.documentElement.dataset.theme = s.theme;
    document.documentElement.classList.toggle('lefty', s.leftHanded);
    const meta = document.querySelector('meta[name="theme-color"]');
    meta?.setAttribute('content', s.theme === 'light' ? '#f2f3f5' : s.theme === 'midnight' ? '#080b14' : '#0d0e10');
  }, [s.theme, s.leftHanded]);

  // Push pointer/scroll tuning to the laptop on connect and whenever it changes.
  useEffect(() => {
    if (connected) controller.syncConfig();
  }, [connected, s.sensitivity, s.acceleration, s.smoothing, s.maxSpeed, s.scrollSensitivity]);

  // Keep the layout equal to the *visible* area when the iOS keyboard is open.
  useEffect(() => {
    const vv = window.visualViewport;
    if (!vv) return;
    const fit = () => {
      document.documentElement.style.setProperty('--app-h', `${vv.height}px`);
      if (vv.offsetTop !== 0) window.scrollTo(0, 0);
    };
    fit();
    vv.addEventListener('resize', fit);
    vv.addEventListener('scroll', fit);
    return () => {
      vv.removeEventListener('resize', fit);
      vv.removeEventListener('scroll', fit);
    };
  }, []);

  // Make the manifest carry the pairing token so Home Screen launches stay paired.
  useEffect(() => {
    const tok = new URLSearchParams(window.location.search).get('t') ?? localStorage.getItem('airtrack.token');
    if (!tok) return;
    let link = document.querySelector<HTMLLinkElement>('link[rel="manifest"]');
    if (!link) {
      link = document.createElement('link');
      link.rel = 'manifest';
      document.head.appendChild(link);
    }
    link.href = `/manifest.webmanifest?t=${encodeURIComponent(tok)}`;
  }, [c.status]);

  return (
    <div className={'app' + (s.leftHanded ? ' lefty' : '')}>
      <TopBar c={c} onSettings={() => setSettingsOpen(true)} />
      <InstallHint />
      {connected && !c.hasControl && (
        <div className="control-banner" role="status">
          <span>{c.controlledBy ? `${c.controlledBy} is controlling this laptop` : 'Another phone is controlling this laptop'}</span>
          <button className="btn sm primary" onClick={() => conn.send({ t: 'take' })}>Take control</button>
        </div>
      )}
      <main className="main">
        {tab === 'trackpad' && <Trackpad connected={connected} />}
        {tab === 'mouse' && <MousePanel connected={connected} />}
        {tab === 'keyboard' && <KeyboardPanel />}
        {tab === 'media' && <MediaPanel />}
        <StatusOverlay c={c} />
      </main>
      <BottomNav tab={tab} onTab={setTab} />
      {settingsOpen && <SettingsSheet onClose={() => setSettingsOpen(false)} />}
    </div>
  );
}
