import QRCode from 'qrcode';
import { describe, expect, it } from 'vitest';
import { decodeQrFromImageData, parsePairingLink } from '../src/pairing/scan';

/** Render a real QR code (like the one the laptop shows) into RGBA pixels. */
function render(text: string, px = 8, quiet = 4): { data: Uint8ClampedArray; w: number } {
  const qr = QRCode.create(text, { errorCorrectionLevel: 'M' });
  const n = qr.modules.size;
  const w = (n + quiet * 2) * px;
  const data = new Uint8ClampedArray(w * w * 4).fill(255);
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++)
      if (qr.modules.get(x, y))
        for (let dy = 0; dy < px; dy++)
          for (let dx = 0; dx < px; dx++) {
            const i = (((y + quiet) * px + dy) * w + (x + quiet) * px + dx) * 4;
            data[i] = data[i + 1] = data[i + 2] = 0;
          }
  return { data, w };
}

describe('QR pairing', () => {
  const link = 'http://192.168.0.4:8765/?t=abcDEF123_-abcDEF123_-abcDEF123_-abcDEF123_-xyz';
  it('decodes the pairing QR rendered like the desktop one', () => {
    const { data, w } = render(link);
    expect(decodeQrFromImageData(data, w, w)).toBe(link);
  });
  it('parses host and token', () => {
    const t = parsePairingLink(link)!;
    expect(t.host).toBe('192.168.0.4:8765');
    expect(t.token).toHaveLength(47);
  });
  it('rejects things that are not pairing links', () => {
    for (const bad of ['', 'hello', 'javascript:alert(1)', 'http://192.168.0.4:8765/', 'http://x/?t=short', 'ftp://h/?t=' + 'a'.repeat(30)])
      expect(parsePairingLink(bad)).toBeNull();
  });
});
