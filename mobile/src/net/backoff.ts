/** Exponential reconnect delay with jitter: 0.5s, 1s, 2s, 4s, 8s, then 10s. */
export function backoffDelay(attempt: number, rand: () => number = Math.random): number {
  const base = Math.min(10_000, 500 * 2 ** Math.max(0, attempt));
  const jitter = 0.8 + rand() * 0.4; // +/-20%
  return Math.round(Math.min(10_000, base * jitter));
}
