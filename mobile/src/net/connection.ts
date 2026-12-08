import { useSyncExternalStore } from 'react';
import {
  CLOSE,
  PROTOCOL_VERSION,
  type Battery,
  type ClientMessage,
  type ConnectionStatus,
  type DeviceInfo,
  type DisplayOrientation,
  type HostOs,
  type ServerMessage,
} from '../types/protocol';
import { backoffDelay } from './backoff';

/** The computer's display orientation, as last reported by the companion. */
export interface DisplayState {
  supported: boolean | null;       // null = not asked yet
  orientation: DisplayOrientation | null;
  why: string | null;              // reason when unsupported
  error: string | null;            // last failed change
  revertAt: number | null;         // Date.now() deadline for confirming a change
  busy: boolean;
}

export interface ConnectionState {
  status: ConnectionStatus;
  host: string;
  battery: Battery | null;
  latency: number | null;
  devices: DeviceInfo[];
  myRole: 'owner' | 'trusted' | 'guest';
  /** this phone is the one currently allowed to drive the laptop */
  hasControl: boolean;
  controlledBy: string | null;
  /** waiting for someone at the laptop to accept this phone */
  awaitingApproval: boolean;
  denied: boolean;
  /** measured, never estimated */
  diag: { connectedAt: number | null; reconnects: number; pingsSent: number; pongsReceived: number; lastPongAt: number | null };
  attempt: number;
  display: DisplayState;
  /** the MagicTracker app on the computer was closed (we keep retrying quietly until it is back) */
  hostClosed: boolean;
  hostOs: HostOs;
}

interface Options {
  url: () => string;
  token: () => string | null;
  cred?: () => string | null;
  onCred?: (cred: string) => void;
  deviceId: string;
  deviceName: () => string;
  autoReconnect: () => boolean;
}

const PING_EVERY = 4000;
const PONG_TIMEOUT = 9000;
const CONNECT_TIMEOUT = 6000;

/**
 * Owns the WebSocket: authentication, heartbeat, reconnect with backoff,
 * and recovery after iOS suspends the page (visibility / online events).
 */
export class Connection {
  private ws: WebSocket | null = null;
  private state: ConnectionState = {
    status: 'idle', host: '', battery: null, latency: null, devices: [], myRole: 'trusted', hasControl: true, controlledBy: null, awaitingApproval: false, denied: false,
    diag: { connectedAt: null, reconnects: 0, pingsSent: 0, pongsReceived: 0, lastPongAt: null }, attempt: 0,
    hostClosed: false,
    hostOs: 'win',
    display: { supported: null, orientation: null, why: null, error: null, revertAt: null, busy: false },
  };
  private everConnected = false;
  private listeners = new Set<() => void>();
  private retryTimer: number | undefined;
  private pingTimer: number | undefined;
  private connectTimer: number | undefined;
  private lastPong = 0;
  private wantOpen = false;
  private authed = false;

  constructor(private readonly opts: Options) {
    window.addEventListener('online', this.nudge);
    document.addEventListener('visibilitychange', this.onVisibility);
    window.addEventListener('pageshow', this.nudge);
  }

  // ---- store API ---------------------------------------------------------
  getState = (): ConnectionState => this.state;
  subscribe = (l: () => void): (() => void) => {
    this.listeners.add(l);
    return () => this.listeners.delete(l);
  };
  private set(patch: Partial<ConnectionState>): void {
    this.state = { ...this.state, ...patch };
    this.listeners.forEach((l) => l());
  }

  markDisplayBusy(): void {
    this.set({ display: { ...this.state.display, busy: true, error: null } });
  }

  get isOpen(): boolean {
    return this.authed && this.ws?.readyState === WebSocket.OPEN;
  }

  // ---- lifecycle ---------------------------------------------------------
  start(): void {
    this.wantOpen = true;
    this.open();
  }

  /** User-initiated disconnect: no auto-reconnect until start() is called again. */
  stop(): void {
    this.wantOpen = false;
    this.send({ t: 'bye' });
    this.teardown(1000);
    this.set({ status: 'closed', latency: null });
  }

  destroy(): void {
    this.wantOpen = false;
    this.teardown(1000);
    window.removeEventListener('online', this.nudge);
    document.removeEventListener('visibilitychange', this.onVisibility);
    window.removeEventListener('pageshow', this.nudge);
  }

  private open(): void {
    window.clearTimeout(this.retryTimer);
    const token = this.opts.token();
    if (!token) {
      this.set({ status: 'idle' });
      return;
    }
    if (this.ws && (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING)) return;
    this.authed = false;
    this.set({ status: this.state.attempt > 0 ? 'reconnecting' : 'connecting', denied: false });
    let ws: WebSocket;
    try {
      ws = new WebSocket(this.opts.url());
    } catch {
      this.scheduleRetry();
      return;
    }
    this.ws = ws;
    this.connectTimer = window.setTimeout(() => {
      if (!this.authed) ws.close();
    }, CONNECT_TIMEOUT);
    ws.onopen = () => {
      ws.send(JSON.stringify({
        t: 'hello', v: PROTOCOL_VERSION, token, cred: this.opts.cred?.() ?? undefined, id: this.opts.deviceId, name: this.opts.deviceName(),
      } satisfies ClientMessage));
    };
    ws.onmessage = (ev) => this.onMessage(ws, ev);
    ws.onclose = (ev) => this.onClose(ws, ev.code);
    ws.onerror = () => { /* onclose follows */ };
  }

  private onMessage(ws: WebSocket, ev: MessageEvent): void {
    if (ws !== this.ws || typeof ev.data !== 'string') return;
    let msg: ServerMessage;
    try {
      msg = JSON.parse(ev.data) as ServerMessage;
    } catch {
      return;
    }
    switch (msg.t) {
      case 'hello_ok':
        this.authed = true;
        this.everConnected = true;
        if (msg.cred) this.opts.onCred?.(msg.cred);
        window.clearTimeout(this.connectTimer);
        this.lastPong = performance.now();
        this.set({ status: 'connected', host: msg.host, battery: msg.battery, devices: msg.devices, myRole: msg.role ?? 'trusted', hasControl: msg.control ?? true, awaitingApproval: false, denied: false,
          diag: { ...this.state.diag, connectedAt: Date.now(), pingsSent: 0, pongsReceived: 0, lastPongAt: Date.now(), reconnects: this.state.diag.reconnects + (this.everConnected ? 1 : 0) }, attempt: 0, hostClosed: false, hostOs: msg.os ?? 'win' });
        this.startHeartbeat();
        break;
      case 'pong':
        this.lastPong = performance.now();
        this.set({ diag: { ...this.state.diag, pongsReceived: this.state.diag.pongsReceived + 1, lastPongAt: Date.now() } });
        this.set({ latency: Math.max(0, Math.round(performance.now() - msg.ts)) });
        break;
      case 'pending':
        window.clearTimeout(this.connectTimer); // a person at the laptop has up to a minute to accept us
        this.connectTimer = window.setTimeout(() => { if (!this.authed) ws.close(); }, 70000);
        this.set({ awaitingApproval: true });
        break;
      case 'control':
        this.set({ hasControl: msg.you, controlledBy: msg.by });
        break;
      case 'devices':
        this.set({ devices: msg.list });
        break;
      case 'status':
        this.set({ battery: msg.battery });
        break;
      case 'display': {
        const d = this.state.display;
        this.set({
          display: {
            supported: msg.supported ?? d.supported,
            orientation: msg.o ?? (msg.ok === false ? d.orientation : null),
            why: msg.why ?? null,
            error: msg.ok === false ? msg.err ?? 'Could not change the orientation.' : null,
            revertAt: msg.revert ? Date.now() + msg.revert * 1000 : msg.kept ? null : d.revertAt,
            busy: false,
          },
        });
        break;
      }
      case 'err':
        if (msg.code === 'auth') this.set({ status: 'unauthorized' });
        if (msg.code === 'denied') this.set({ status: 'unauthorized', denied: true, awaitingApproval: false });
        break;
    }
  }

  private onClose(ws: WebSocket, code: number): void {
    if (ws !== this.ws) return;
    this.ws = null;
    this.authed = false;
    window.clearInterval(this.pingTimer);
    window.clearTimeout(this.connectTimer);
    this.set({ latency: null });
    if (code === CLOSE.AUTH || this.state.status === 'unauthorized') {
      this.wantOpen = false;
      this.set({ status: 'unauthorized' });
      return;
    }
    if (code === CLOSE.REPLACED || code === CLOSE.HOST) {
      this.wantOpen = false; // another session took over / host disconnected us
      this.set({ status: 'closed' });
      return;
    }
    if (code === CLOSE.SHUTDOWN) this.set({ hostClosed: true }); // MagicTracker was quit on the computer
    if (this.wantOpen && this.opts.autoReconnect()) this.scheduleRetry();
    else this.set({ status: 'closed' });
  }

  private scheduleRetry(): void {
    const attempt = this.state.attempt;
    this.set({ status: 'reconnecting', attempt: attempt + 1 });
    window.clearTimeout(this.retryTimer);
    this.retryTimer = window.setTimeout(() => this.open(), backoffDelay(attempt));
  }

  private teardown(code: number): void {
    window.clearInterval(this.pingTimer);
    window.clearTimeout(this.retryTimer);
    window.clearTimeout(this.connectTimer);
    const ws = this.ws;
    this.ws = null;
    this.authed = false;
    if (ws) {
      ws.onclose = null;
      try { ws.close(code); } catch { /* already closed */ }
    }
  }

  private startHeartbeat(): void {
    window.clearInterval(this.pingTimer);
    this.pingTimer = window.setInterval(() => {
      if (performance.now() - this.lastPong > PONG_TIMEOUT) {
        this.ws?.close(); // dead socket (Wi-Fi dropped silently): reconnect
        return;
      }
      if (this.send({ t: 'ping', ts: performance.now() })) {
        this.set({ diag: { ...this.state.diag, pingsSent: this.state.diag.pingsSent + 1 } });
      }
    }, PING_EVERY);
  }

  /** Foreground / network-up: reconnect immediately instead of waiting for backoff. */
  private nudge = (): void => {
    if (!this.wantOpen) return;
    if (this.isOpen) {
      this.send({ t: 'ping', ts: performance.now() });
      window.setTimeout(() => {
        if (this.isOpen && performance.now() - this.lastPong > 2500) this.ws?.close();
      }, 2600);
      return;
    }
    if (!this.ws) {
      this.set({ attempt: 0 });
      this.open();
    }
  };
  private onVisibility = (): void => {
    if (document.visibilityState === 'visible') this.nudge();
  };

  // ---- sending -----------------------------------------------------------
  /** Fire-and-forget. Input is dropped while offline (never queued / replayed). */
  send(msg: ClientMessage): boolean {
    if (!this.isOpen) return false;
    try {
      this.ws!.send(JSON.stringify(msg));
      return true;
    } catch {
      return false;
    }
  }

  /** Re-read credentials (after the user forgets / re-pairs) and reconnect. */
  restart(): void {
    this.teardown(1000);
    this.set({ attempt: 0 });
    this.start();
  }
}

export function useConnection(conn: Connection): ConnectionState {
  return useSyncExternalStore(conn.subscribe, conn.getState);
}
