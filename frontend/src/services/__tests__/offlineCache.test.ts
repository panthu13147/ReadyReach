import { beforeEach, describe, expect, it } from 'vitest';
import {
  clearOfflineQueue,
  createOfflineEvent,
  enqueueOfflineEvent,
  loadCachedSnapshot,
  loadOfflineQueue,
  saveCachedSnapshot,
} from '../offlineCache';

describe('offlineCache', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it('persists snapshots and queues/clears UUID-tagged offline events', () => {
    const savedAt = saveCachedSnapshot({ hospitals: [], detail: null, simState: null });
    expect(savedAt).toBeTruthy();
    expect(loadCachedSnapshot().savedAt).toBe(savedAt);

    const e1 = createOfflineEvent('TOGGLE_FLOOD', { polygon_id: 'flood_kurla_segment', active: true }, 'Kurla Flood');
    const e2 = createOfflineEvent('SET_TRAFFIC', { traffic_scenario: 'heavy' }, 'Heavy Traffic');
    expect(e1.event_id).not.toBe(e2.event_id);

    enqueueOfflineEvent(e1);
    enqueueOfflineEvent(e2);
    expect(loadOfflineQueue()).toHaveLength(2);

    clearOfflineQueue();
    expect(loadOfflineQueue()).toHaveLength(0);
  });
});
