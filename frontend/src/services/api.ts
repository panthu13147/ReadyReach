import type {
  ApiErrorEnvelope,
  AppConfigResponse,
  ConfirmationRespondPayload,
  ConfirmationRespondResponse,
  CreateIncidentPayload,
  CreateIncidentResponse,
  DiversionResponse,
  HealthResponse,
  HospitalResponsePayload,
  HospitalResponseResult,
  HospitalsListResponse,
  HospitalView,
  IncidentDetailResponse,
  IncidentsListResponse,
  OverridePayload,
  OverrideResponse,
  PreAlertCreateResponse,
  RecommendationResponse,
  ResourceUpdatePayload,
  ResourceUpdateResponse,
  SimulationEventResponse,
  SimulationEventType,
  SimulationResetResponse,
  SimulationRunDetail,
  SimulationRunSummary,
  SimulationStateView,
} from '../types/api';

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly details?: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ?? '';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(init?.headers ?? {}),
      },
    });
  } catch (err) {
    throw new ApiClientError(
      0,
      'NETWORK_ERROR',
      err instanceof Error ? err.message : 'Unable to reach the ReadyReach backend.',
    );
  }

  if (!response.ok) {
    let envelope: ApiErrorEnvelope | null = null;
    try {
      envelope = (await response.json()) as ApiErrorEnvelope;
    } catch {
      envelope = null;
    }
    if (envelope?.error) {
      throw new ApiClientError(
        response.status,
        envelope.error.code,
        envelope.error.message,
        envelope.error.details,
      );
    }
    throw new ApiClientError(
      response.status,
      `HTTP_${response.status}`,
      `Backend returned HTTP ${response.status}.`,
    );
  }

  return (await response.json()) as T;
}

export const api = {
  getHealth: () => request<HealthResponse>('/api/health'),
  getConfig: () => request<AppConfigResponse>('/api/config'),
  listHospitals: () => request<HospitalsListResponse>('/api/hospitals'),
  getHospital: (hospitalId: string) =>
    request<HospitalView>(`/api/hospitals/${encodeURIComponent(hospitalId)}`),
  updateHospitalResource: (
    hospitalId: string,
    resourceId: string,
    payload: ResourceUpdatePayload,
  ) =>
    request<ResourceUpdateResponse>(
      `/api/hospitals/${encodeURIComponent(hospitalId)}/resources/${encodeURIComponent(resourceId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    ),
  setHospitalDiversion: (hospitalId: string, active: boolean, reason?: string) =>
    request<DiversionResponse>(
      `/api/hospitals/${encodeURIComponent(hospitalId)}/diversion`,
      {
        method: 'POST',
        body: JSON.stringify({ active, reason, source_tier: 'TIER_2' }),
      },
    ),
  respondToConfirmation: (
    hospitalId: string,
    requestId: string,
    payload: ConfirmationRespondPayload,
  ) =>
    request<ConfirmationRespondResponse>(
      `/api/hospitals/${encodeURIComponent(hospitalId)}/confirmations/${encodeURIComponent(requestId)}/respond`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),
  listIncidents: () => request<IncidentsListResponse>('/api/incidents'),
  createIncident: (payload: CreateIncidentPayload) =>
    request<CreateIncidentResponse>('/api/incidents', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getIncident: (incidentId: string) =>
    request<IncidentDetailResponse>(`/api/incidents/${encodeURIComponent(incidentId)}`),
  getRecommendations: (incidentId: string) =>
    request<RecommendationResponse>(
      `/api/incidents/${encodeURIComponent(incidentId)}/recommendations`,
    ),
  sendPreAlert: (incidentId: string, hospitalId: string, sendConfirmationIfStale = true) =>
    request<PreAlertCreateResponse>(
      `/api/incidents/${encodeURIComponent(incidentId)}/prealerts`,
      {
        method: 'POST',
        body: JSON.stringify({
          hospital_id: hospitalId,
          send_confirmation_if_stale: sendConfirmationIfStale,
          actor_role: 'DISPATCHER',
        }),
      },
    ),
  reevaluateIncident: (incidentId: string, reason = 'Manual dispatcher refresh') =>
    request<{ recommendation: RecommendationResponse; changes: Record<string, unknown> }>(
      `/api/incidents/${encodeURIComponent(incidentId)}/reevaluate`,
      {
        method: 'POST',
        body: JSON.stringify({ reason }),
      },
    ),
  overrideIncident: (incidentId: string, payload: OverridePayload) =>
    request<OverrideResponse>(`/api/incidents/${encodeURIComponent(incidentId)}/override`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  respondToIncidentPreAlert: (incidentId: string, payload: HospitalResponsePayload) =>
    request<HospitalResponseResult>(
      `/api/incidents/${encodeURIComponent(incidentId)}/hospital-response`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),
  getSimulationState: () => request<SimulationStateView>('/api/simulation/state'),
  resetSimulation: (scenarioId?: string, seed?: number) =>
    request<SimulationResetResponse>('/api/simulation/reset', {
      method: 'POST',
      body: JSON.stringify({ scenario_id: scenarioId, seed }),
    }),
  sendSimulationEvent: (
    eventType: SimulationEventType,
    payload: Record<string, unknown> = {},
    eventId?: string,
  ) =>
    request<SimulationEventResponse>('/api/simulation/events', {
      method: 'POST',
      body: JSON.stringify({
        event_type: eventType,
        payload,
        event_id: eventId,
      }),
    }),
  runSimulationBatch: (payload: {
    preset: 'quick_demo' | 'full_eval';
    cases_per_seed?: number;
    run_ablations?: boolean;
    run_sweeps?: boolean;
  }) =>
    request<SimulationRunSummary>('/api/simulation/run', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listSimulationResults: () =>
    request<{ runs: SimulationRunSummary[]; simulated: boolean; label: string }>(
      '/api/simulation/results',
    ),
  getSimulationResult: (runId: string) =>
    request<SimulationRunDetail>(`/api/simulation/results/${encodeURIComponent(runId)}`),
};
