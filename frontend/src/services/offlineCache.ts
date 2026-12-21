import type {
  HospitalView,
  IncidentDetailResponse,
  QueuedOfflineEvent,
  SimulationEventType,
  SimulationStateView,
} from '../types/api';

const KEYS = {
  hospitals: 'readyreach_cache_hospitals_v1',
  detail: 'readyreach_cache_recommendation_v1',
  simState: 'readyreach_cache_sim_state_v1',
  savedAt: 'readyreach_cache_saved_at_v1',
  queue: 'readyreach_offline_queue_v1',
};

function safeRead<T>(key: string): T | null {
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return null;
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

function safeWrite(key: string, value: unknown): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage quota or private-mode restrictions.
  }
}

export function saveCachedSnapshot(data: {
  hospitals?: HospitalView[];
  detail?: IncidentDetailResponse | null;
  simState?: SimulationStateView | null;
}): string {
  const nowIso = new Date().toISOString();
  if (data.hospitals) safeWrite(KEYS.hospitals, data.hospitals);
  if (data.detail !== undefined && data.detail !== null) {
    safeWrite(KEYS.detail, data.detail);
  }
  if (data.simState) safeWrite(KEYS.simState, data.simState);
  safeWrite(KEYS.savedAt, nowIso);
  return nowIso;
}

export function loadCachedSnapshot(): {
  hospitals: HospitalView[] | null;
  detail: IncidentDetailResponse | null;
  simState: SimulationStateView | null;
  savedAt: string | null;
} {
  return {
    hospitals: safeRead<HospitalView[]>(KEYS.hospitals),
    detail: safeRead<IncidentDetailResponse>(KEYS.detail),
    simState: safeRead<SimulationStateView>(KEYS.simState),
    savedAt: safeRead<string>(KEYS.savedAt),
  };
}

export function loadOfflineQueue(): QueuedOfflineEvent[] {
  return safeRead<QueuedOfflineEvent[]>(KEYS.queue) ?? [];
}

export function saveOfflineQueue(queue: QueuedOfflineEvent[]): void {
  safeWrite(KEYS.queue, queue);
}

export function createOfflineEvent(
  eventType: SimulationEventType,
  payload: Record<string, unknown>,
  label: string,
  baseObservedAt?: string | null,
): QueuedOfflineEvent {
  const id =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? `OFF-${crypto.randomUUID()}`
      : `OFF-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
  return {
    event_id: id,
    event_type: eventType,
    payload,
    label,
    queued_at: new Date().toISOString(),
    base_observed_at: baseObservedAt ?? null,
  };
}

export function enqueueOfflineEvent(item: QueuedOfflineEvent): QueuedOfflineEvent[] {
  const current = loadOfflineQueue();
  const next = [...current, item];
  saveOfflineQueue(next);
  return next;
}

export function clearOfflineQueue(): void {
  saveOfflineQueue([]);
}
