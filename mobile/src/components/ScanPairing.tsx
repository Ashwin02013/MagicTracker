import { useRef, useState } from 'react';
import { decodeQrFromFile } from '../pairing/scan';
import { pairFromLink } from '../state/app';

/** Camera-photo QR scanner (works on plain http, unlike a live camera view) + paste fallback. */
export function ScanPairing() {
  const fileRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');
  const [paste, setPaste] = useState(false);
  const [text, setText] = useState('');

  const apply = (link: string): boolean => {
    const r = pairFromLink(link);
    if (r === 'invalid') {
      setMsg("That isn't an MagicTracker pairing code.");
      return false;
    }
    setMsg(r === 'navigating' ? 'Opening the laptop at its new address…' : 'Paired. Connecting…');
    return true;
  };

  const onPhoto = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setBusy(true);
    setMsg('Reading…');
    try {
      const link = await decodeQrFromFile(file);
      if (!link) setMsg('No QR code found. Fill the frame with the QR code on the laptop screen and try again.');
      else apply(link);
    } catch {
      setMsg('Could not read that photo. Try again.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="scan">
      <input ref={fileRef} type="file" accept="image/*" capture="environment" hidden onChange={onPhoto} />
      <button className="btn primary scan-btn" disabled={busy} onClick={() => fileRef.current?.click()}>
        {busy ? 'Reading…' : 'Scan QR code'}
      </button>
      <button className="link-btn" onClick={() => setPaste(!paste)}>
        {paste ? 'Hide' : 'Or paste the pairing link'}
      </button>
      {paste && (
        <div className="paste">
          <input className="text-in" placeholder="http://192.168.x.x:8765/?t=…" value={text}
            autoCapitalize="none" autoCorrect="off" spellCheck={false}
            onChange={(e) => setText(e.target.value)} aria-label="Pairing link" />
          <button className="btn sm" onClick={() => apply(text)}>Pair</button>
        </div>
      )}
      {msg && <p className="scan-msg" role="status">{msg}</p>}
    </div>
  );
}
