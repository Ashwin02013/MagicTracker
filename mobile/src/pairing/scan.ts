import jsQR from 'jsqr';

/** Decode a QR code from raw RGBA pixels. Returns the text or null. */
export function decodeQrFromImageData(data: Uint8ClampedArray, width: number, height: number): string | null {
  const r = jsQR(data, width, height, { inversionAttempts: 'attemptBoth' });
  return r ? r.data : null;
}

/** Read a photo taken with the camera and find a QR code in it (tries a few scales). */
export async function decodeQrFromFile(file: File): Promise<string | null> {
  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const i = new Image();
      i.onload = () => resolve(i);
      i.onerror = () => reject(new Error('image'));
      i.src = url;
    });
    for (const max of [1280, 800, 1800, 500]) {
      const scale = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
      const w = Math.max(1, Math.round(img.naturalWidth * scale));
      const h = Math.max(1, Math.round(img.naturalHeight * scale));
      const canvas = document.createElement('canvas');
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext('2d', { willReadFrequently: true });
      if (!ctx) return null;
      ctx.drawImage(img, 0, 0, w, h);
      const text = decodeQrFromImageData(ctx.getImageData(0, 0, w, h).data, w, h);
      if (text) return text;
    }
    return null;
  } finally {
    URL.revokeObjectURL(url);
  }
}

export interface PairingTarget { host: string; token: string; url: string }

/** Accepts the pairing link from the QR code (or pasted text). */
export function parsePairingLink(text: string): PairingTarget | null {
  let u: URL;
  try {
    u = new URL(text.trim());
  } catch {
    return null;
  }
  if (u.protocol !== 'http:' && u.protocol !== 'https:') return null;
  const token = u.searchParams.get('t');
  if (!token || token.length < 16 || token.length > 128) return null;
  return { host: u.host, token, url: u.toString() };
}
