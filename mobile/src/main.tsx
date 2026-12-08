import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { startApp } from './state/app';
import './styles.css';

// Stop Safari's pinch zoom, double-tap zoom, long-press menus and rubber-banding.
for (const type of ['gesturestart', 'gesturechange', 'gestureend']) {
  document.addEventListener(type, (e) => e.preventDefault());
}
document.addEventListener('contextmenu', (e) => e.preventDefault());
document.addEventListener(
  'touchmove',
  (e) => {
    const t = e.target as HTMLElement | null;
    if (!t?.closest('[data-scroll]')) e.preventDefault();
  },
  { passive: false },
);

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
startApp();
