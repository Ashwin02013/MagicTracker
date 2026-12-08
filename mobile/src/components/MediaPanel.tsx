import { useSettings } from '../config/settings';
import { haptic } from '../haptics';
import { controller } from '../state/app';
import type { MediaKey } from '../types/protocol';
import { MuteIcon, NextIcon, PlayPauseIcon, PrevIcon, VolDownIcon, VolUpIcon } from './Icons';
import { PressButton } from './ui';

export function MediaPanel() {
  const s = useSettings();
  const feel = () => s.haptics && haptic('light');
  const b = (k: MediaKey, label: string, icon: React.ReactNode, cls = '', repeat = false) => (
    <PressButton label={label} className={'media-btn ' + cls} haptic={feel} repeatMs={repeat ? 140 : undefined}
      onPress={() => controller.media(k)}>
      {icon}
      <span>{label}</span>
    </PressButton>
  );
  return (
    <div className="media-panel">
      <div className="media-transport">
        {b('prev', 'Previous', <PrevIcon />)}
        {b('playpause', 'Play / Pause', <PlayPauseIcon />, 'primary')}
        {b('next', 'Next', <NextIcon />)}
      </div>
      <div className="media-volume">
        {b('voldown', 'Vol −', <VolDownIcon />, '', true)}
        {b('mute', 'Mute', <MuteIcon />)}
        {b('volup', 'Vol +', <VolUpIcon />, '', true)}
      </div>
    </div>
  );
}
