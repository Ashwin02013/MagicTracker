import type { SVGProps } from 'react';

const base: SVGProps<SVGSVGElement> = {
  width: 24, height: 24, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor',
  strokeWidth: 1.7, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true,
};
type P = SVGProps<SVGSVGElement>;
const I = (children: React.ReactNode) => (p: P) => <svg {...base} {...p}>{children}</svg>;

export const TrackpadIcon = I(<><rect x="3.5" y="5" width="17" height="14" rx="3.5" /><path d="M3.5 15h17" /></>);
export const MouseIcon = I(<><rect x="6.5" y="3" width="11" height="18" rx="5.5" /><path d="M12 3v6M6.5 9.5h11" /></>);
export const KeyboardIcon = I(<><rect x="2.5" y="6" width="19" height="12" rx="3" /><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10" /></>);
export const MediaIcon = I(<><circle cx="12" cy="12" r="9" /><path d="M10 8.5l5 3.5-5 3.5z" fill="currentColor" /></>);
export const GearIcon = I(<><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" /></>);
export const PrevIcon = I(<><path d="M18 6v12L9 12z" fill="currentColor" /><path d="M6 6v12" /></>);
export const NextIcon = I(<><path d="M6 6v12l9-6z" fill="currentColor" /><path d="M18 6v12" /></>);
export const PlayPauseIcon = I(<><path d="M5 5.5v13l8-6.5z" fill="currentColor" /><path d="M16.5 6v12M20 6v12" /></>);
export const VolUpIcon = I(<><path d="M4 9.5h3.5L12 6v12l-4.5-3.5H4z" fill="currentColor" /><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" /></>);
export const VolDownIcon = I(<><path d="M4 9.5h3.5L12 6v12l-4.5-3.5H4z" fill="currentColor" /><path d="M15.5 9a4 4 0 0 1 0 6" /></>);
export const MuteIcon = I(<><path d="M4 9.5h3.5L12 6v12l-4.5-3.5H4z" fill="currentColor" /><path d="M16 9.5l5 5M21 9.5l-5 5" /></>);
export const ChevronUp = I(<path d="M6 15l6-6 6 6" />);
export const ChevronDown = I(<path d="M6 9l6 6 6-6" />);
export const CloseIcon = I(<path d="M6 6l12 12M18 6L6 18" />);
export const BackspaceIcon = I(<><path d="M9 5h11a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H9l-6-7z" /><path d="M13 10l5 4M18 10l-5 4" /></>);
export const LaptopIcon = I(<><rect x="5" y="5" width="14" height="10" rx="1.5" /><path d="M2.5 19h19" /></>);
export const BatteryIcon = I(<><rect x="3" y="8" width="16" height="8" rx="2" /><path d="M21 11v2" /></>);

/** MagicTracker logo (the night cat). */
export function Logo({ size = 22 }: { size?: number }) {
  return <img src="/icons/logo.png" width={size} height={size} alt="" aria-hidden draggable={false} style={{ display: 'block' }} />;
}
