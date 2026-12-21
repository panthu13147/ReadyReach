import type { WsEventMessage } from '../types/api';

export type ConnectionMode = 'ws' | 'polling' | 'connecting' | 'offline';

export interface LiveFeedOptions {
  onEvent: (event: WsEventMessage) => void;
  onPoll: () => void;
  onStatusChange: (status: ConnectionMode) => void;
  pollIntervalMs?: number;
  reconnectDelayMs?: number;
}

export function resolveWsUrl(): string {
  const configured = import.meta.env.VITE_WS_URL as string | undefined;
  if (configured) return configured;
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}/ws/events`;
}

/**
 * Manages a WebSocket connection to /ws/events with automatic HTTP polling
 * fallback whenever the socket disconnects or cannot be established.
 */
export class LiveEventClient {
  private ws: WebSocket | null = null;
  private pollTimer: number | null = null;
  private reconnectTimer: number | null = null;
  private pingTimer: number | null = null;
  private disposed = false;
  private status: ConnectionMode = 'connecting';
  private readonly pollIntervalMs: number;
  private readonly reconnectDelayMs: number;

  constructor(private readonly options: LiveFeedOptions) {
    this.pollIntervalMs = options.pollIntervalMs ?? 3000;
    this.reconnectDelayMs = options.reconnectDelayMs ?? 3500;
  }

  public start(): void {
    this.disposed = false;
    this.connect();
  }

  public stop(): void {
    this.disposed = true;
    this.clearTimers();
    if (this.ws) {
      const socket = this.ws;
      this.ws = null;
      socket.onopen = null;
      socket.onmessage = null;
      socket.onerror = null;
      socket.onclose = null;
      socket.close();
    }
  }

  public getStatus(): ConnectionMode {
    return this.status;
  }

  private setStatus(next: ConnectionMode): void {
    if (this.status === next) return;
    this.status = next;
    this.options.onStatusChange(next);
  }

  private connect(): void {
    if (this.disposed) return;
    this.setStatus(this.pollTimer !== null ? 'polling' : 'connecting');

    if (typeof WebSocket === 'undefined') {
      this.startPolling();
      return;
    }

    try {
      const socket = new WebSocket(resolveWsUrl());
      this.ws = socket;

      socket.onopen = () => {
        if (this.disposed) {
          socket.close();
          return;
        }
        this.stopPolling();
        this.setStatus('ws');
        this.startPing(socket);
      };

      socket.onmessage = (msg) => {
        try {
          const parsed = JSON.parse(String(msg.data)) as WsEventMessage;
          if (parsed.type === 'pong') return;
          this.options.onEvent(parsed);
        } catch {
          // Ignore malformed keepalive frames.
        }
      };

      socket.onerror = () => {
        this.handleDisconnect();
      };

      socket.onclose = () => {
        if (this.ws === socket) {
          this.ws = null;
        }
        this.handleDisconnect();
      };
    } catch {
      this.handleDisconnect();
    }
  }

  private handleDisconnect(): void {
    if (this.disposed) return;
    this.stopPing();
    this.startPolling();
    if (this.reconnectTimer === null) {
      this.reconnectTimer = window.setTimeout(() => {
        this.reconnectTimer = null;
        this.connect();
      }, this.reconnectDelayMs);
    }
  }

  private startPolling(): void {
    this.setStatus('polling');
    if (this.pollTimer !== null) return;
    this.pollTimer = window.setInterval(() => {
      if (!this.disposed) {
        this.options.onPoll();
      }
    }, this.pollIntervalMs);
  }

  private stopPolling(): void {
    if (this.pollTimer !== null) {
      window.clearInterval(this.pollTimer);
      this.pollTimer = null;
    }
  }

  private startPing(socket: WebSocket): void {
    this.stopPing();
    this.pingTimer = window.setInterval(() => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send('ping');
      }
    }, 20000);
  }

  private stopPing(): void {
    if (this.pingTimer !== null) {
      window.clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
  }

  private clearTimers(): void {
    this.stopPolling();
    this.stopPing();
    if (this.reconnectTimer !== null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }
}
