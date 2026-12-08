/**
 * Haptics. iOS Safari has no Vibration API; since iOS 17.4 toggling a native
 * <input type="checkbox" switch> from a user gesture produces a light tap.
 * It is best-effort and silently does nothing where unsupported.
 */
let label: HTMLLabelElement | null = null;

function ensure(): HTMLLabelElement | null {
  if (label || typeof document === 'undefined') return label;
  const l = document.createElement('label');
  l.setAttribute('aria-hidden', 'true');
  l.style.cssText = 'position:fixed;left:-100px;top:-100px;width:1px;height:1px;opacity:0;pointer-events:none;';
  const i = document.createElement('input');
  i.type = 'checkbox';
  i.setAttribute('switch', '');
  i.tabIndex = -1;
  l.appendChild(i);
  document.body.appendChild(l);
  label = l;
  return l;
}

export function haptic(kind: 'light' | 'double' = 'light'): void {
  try {
    if (typeof navigator !== 'undefined' && 'vibrate' in navigator) {
      navigator.vibrate(kind === 'double' ? [8, 40, 8] : 8);
      return;
    }
    const l = ensure();
    if (!l) return;
    l.click();
    if (kind === 'double') window.setTimeout(() => l.click(), 70);
  } catch {
    /* unsupported */
  }
}
