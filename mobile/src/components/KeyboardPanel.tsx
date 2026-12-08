import { useRef, useState } from 'react';
import { SHORTCUTS } from '../config/actions';
import { useSettings } from '../config/settings';
import { computeEdit, SENTINEL } from '../gestures/textDiff';
import { haptic } from '../haptics';
import { controller } from '../state/app';
import type { KeyName } from '../types/protocol';
import { BackspaceIcon } from './Icons';
import { PressButton } from './ui';

type Mod = 'ctrl' | 'alt' | 'shift' | 'win';
const MODS: { k: Mod; label: string }[] = [
  { k: 'ctrl', label: 'Ctrl' }, { k: 'alt', label: 'Alt' }, { k: 'shift', label: 'Shift' }, { k: 'win', label: 'Win' },
];
const ORDER: Mod[] = ['ctrl', 'alt', 'shift', 'win'];

export function KeyboardPanel() {
  const s = useSettings();
  const taRef = useRef<HTMLTextAreaElement>(null);
  const prev = useRef(SENTINEL);
  const composing = useRef(false);
  const [mods, setMods] = useState<Mod[]>([]);
  const modsRef = useRef<Mod[]>([]);
  const feel = () => s.haptics && haptic('light');

  const setMod = (next: Mod[]) => {
    modsRef.current = next;
    setMods(next);
  };
  const toggleMod = (m: Mod) => {
    feel();
    const has = modsRef.current.includes(m);
    setMod(ORDER.filter((x) => (x === m ? !has : modsRef.current.includes(x))));
  };

  /** Send a key; if modifiers are latched, send it as a shortcut and clear them. */
  const sendKey = (k: KeyName) => {
    const m = modsRef.current;
    if (m.length) {
      controller.combo([...m, k]);
      setMod([]);
    } else {
      controller.key(k);
    }
  };

  const reset = () => {
    const ta = taRef.current;
    if (ta) ta.value = SENTINEL;
    prev.current = SENTINEL;
  };

  const process = () => {
    const ta = taRef.current;
    if (!ta) return;
    const next = ta.value;
    const edit = computeEdit(prev.current, next);
    prev.current = next;
    for (let i = 0; i < Math.min(edit.backspaces, 200); i++) controller.key('backspace');
    if (edit.insert) {
      const m = modsRef.current;
      const single = edit.insert.length === 1 ? edit.insert.toLowerCase() : '';
      if (m.length && /^[a-z0-9]$/.test(single)) {
        controller.combo([...m, single as KeyName]);
        setMod([]);
      } else {
        controller.text(edit.insert);
        if (m.length) setMod([]);
      }
    }
    if (!next.startsWith(SENTINEL) || next.length > 120 || next.endsWith('\n')) reset();
  };

  const onInput = (e: React.FormEvent<HTMLTextAreaElement>) => {
    if (composing.current || (e.nativeEvent as InputEvent).isComposing) return;
    process();
  };

  const keep = () => {
    const ta = taRef.current;
    if (ta) ta.setSelectionRange(ta.value.length, ta.value.length);
  };

  const k = (key: KeyName, label: React.ReactNode, cls = '', repeat = false) => (
    <PressButton key={key + cls} label={String(key)} className={'kb ' + cls} haptic={feel}
      repeatMs={repeat ? 55 : undefined} onPress={() => sendKey(key)}>
      {label}
    </PressButton>
  );

  return (
    <div className="kb-panel" data-scroll>
      <div className="typebox" onPointerDown={() => taRef.current?.focus()}>
        <textarea
          ref={taRef} defaultValue={SENTINEL} rows={2}
          autoCapitalize="none" autoCorrect="off" spellCheck={false} autoComplete="off"
          enterKeyHint="enter" aria-label="Type to send text to the laptop"
          onFocus={() => { reset(); }} onInput={onInput} onSelect={keep}
          onCompositionStart={() => { composing.current = true; }}
          onCompositionEnd={() => { composing.current = false; process(); }}
        />
        <span className="typebox-hint">Tap here to open the iPhone keyboard — what you type goes to the laptop</span>
      </div>

      <div className="kb-row mods">
        {MODS.map((m) => (
          <button key={m.k} className={'kb mod' + (mods.includes(m.k) ? ' on' : '')} aria-pressed={mods.includes(m.k)}
            onClick={() => toggleMod(m.k)}>
            {m.label}
          </button>
        ))}
      </div>

      <div className="kb-row">
        {k('escape', 'Esc')}
        {k('tab', 'Tab')}
        {k('backspace', <BackspaceIcon />, '', true)}
        {k('delete', 'Del', '', true)}
        {k('enter', 'Enter', 'wide')}
      </div>

      <div className="kb-mid">
        <div className="kb-cluster">
          {k('home', 'Home')}{k('pageup', 'PgUp')}
          {k('end', 'End')}{k('pagedown', 'PgDn')}
        </div>
        <div className="kb-arrows">
          <span />{k('up', '↑', '', true)}<span />
          {k('left', '←', '', true)}{k('down', '↓', '', true)}{k('right', '→', '', true)}
        </div>
      </div>

      <div className="kb-shortcuts">
        {SHORTCUTS.map((sc) => (
          <PressButton key={sc.label} label={sc.label} className="kb sc" haptic={feel}
            onPress={() => { controller.combo(sc.keys); setMod([]); }}>
            {sc.label}
          </PressButton>
        ))}
      </div>
    </div>
  );
}
