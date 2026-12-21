import { describe, expect, it, vi, afterEach } from 'vitest';
import { LiveEventClient } from '../ws';

class FakeWebSocket {
  static OPEN = 1;
  static instances: FakeWebSocket[] = [];
  readyState = 0;
  onopen: (() => void) | null = null;
  onmessage: ((ev: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;
  sent: string[] = [];

  constructor(public url: string) {
    FakeWebSocket.instances.push(this);
  }
  send(data: string) {
    this.sent.push(data);
  }
  close() {
    this.readyState = 3;
    this.onclose?.();
  }
}

describe('LiveEventClient', () => {
  afterEach(() => {
    vi.useRealTimers();
    FakeWebSocket.instances = [];
    vi.unstubAllGlobals();
  });

  it('switches to polling fallback on socket disconnect and delivers events when open', () => {
    vi.useFakeTimers();
    vi.stubGlobal('WebSocket', FakeWebSocket as unknown as typeof WebSocket);

    const events: unknown[] = [];
    const statuses: string[] = [];
    const onPoll = vi.fn();

    const client = new LiveEventClient({
      onEvent: (e) => events.push(e),
      onPoll,
      onStatusChange: (s) => statuses.push(s),
      pollIntervalMs: 1000,
      reconnectDelayMs: 5000,
    });
    client.start();

    const ws = FakeWebSocket.instances[0];
    ws.readyState = FakeWebSocket.OPEN;
    ws.onopen?.();
    expect(statuses).toContain('ws');

    ws.onmessage?.({ data: JSON.stringify({ type: 'pong' }) });
    ws.onmessage?.({ data: JSON.stringify({ type: 'incident_updated', seq: 1 }) });
    expect(events).toHaveLength(1);

    // Simulate WebSocket drop -> must fall back to HTTP polling.
    ws.onclose?.();
    expect(client.getStatus()).toBe('polling');

    vi.advanceTimersByTime(2200);
    expect(onPoll).toHaveBeenCalledTimes(2);
    client.stop();
  });
});
