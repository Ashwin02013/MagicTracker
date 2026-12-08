/**
 * Coalesces high-rate deltas (pointer moves, scroll) so at most one message per
 * animation frame goes over the socket. Never delays beyond the next frame.
 */
export class DeltaBatcher {
  private dx = 0;
  private dy = 0;
  private raf = 0;
  private lastFlush = 0;

  constructor(
    private readonly emit: (dx: number, dy: number, dtMs: number) => void,
    private readonly schedule: (cb: () => void) => number = (cb) => requestAnimationFrame(cb),
    private readonly cancel: (id: number) => void = (id) => cancelAnimationFrame(id),
    private readonly now: () => number = () => performance.now(),
  ) {}

  add(dx: number, dy: number): void {
    this.dx += dx;
    this.dy += dy;
    if (!this.raf) this.raf = this.schedule(() => this.flush());
  }

  /** Send anything pending right now (used before clicks to keep ordering). */
  flush(): void {
    if (this.raf) {
      this.cancel(this.raf);
      this.raf = 0;
    }
    if (this.dx === 0 && this.dy === 0) return;
    const t = this.now();
    let dt = t - this.lastFlush;
    if (this.lastFlush === 0 || dt > 60) dt = 16.7; // first frame after idle
    dt = Math.max(1, Math.min(dt, 60));
    this.lastFlush = t;
    const x = Math.round(this.dx * 100) / 100;
    const y = Math.round(this.dy * 100) / 100;
    this.dx = this.dy = 0;
    if (x !== 0 || y !== 0) this.emit(x, y, Math.round(dt * 10) / 10);
  }

  clear(): void {
    if (this.raf) this.cancel(this.raf);
    this.raf = 0;
    this.dx = this.dy = 0;
  }
}
