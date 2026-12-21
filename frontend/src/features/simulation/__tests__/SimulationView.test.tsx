import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { SimulationView } from '../SimulationView';
import type {
  AppConfigResponse,
  HospitalView,
  IncidentDetailResponse,
  SimulationStateView,
} from '../../../types/api';

const CONFIG: AppConfigResponse = {
  simulated: true,
  watermark: 'SIMULATED',
  disclaimer: 'SIMULATED',
  risk_notice: 'Heuristic only.',
  pathways: {},
  resources: {},
  static_capabilities: {},
  scoring_summary: {},
  demo_origins: {
    ghatkopar_west_corridor: { label: 'Ghatkopar West', lat: 19.0862, lon: 72.9092 },
  },
  traffic_regimes: {},
  flood_polygons: [
    { polygon_id: 'flood_kurla_segment', label: 'Kurla short segment (SIMULATED)' },
    { polygon_id: 'flood_hindmata_segment', label: 'Hindmata short segment (SIMULATED)' },
  ],
  scenarios: {
    canonical_stroke_monsoon: {
      scenario_id: 'canonical_stroke_monsoon',
      title: 'Canonical Stroke (SIMULATED)',
      description: 'H1–H4 demo',
      seed: 2026,
      sim_start_utc: '2026-12-21T13:00:00Z',
    },
  },
};

const SIM_STATE: SimulationStateView = {
  scenario_id: 'canonical_stroke_monsoon',
  seed: 2026,
  sim_now: '2026-12-21T13:00:00Z',
  traffic_scenario: 'normal',
  flood_active: true,
  flood_polygon_ids: ['flood_kurla_segment'],
  offline_mode: false,
  reporting_delay_minutes: 0,
  routing_provider: 'demo_cached',
  routing_fallback_active: false,
  active_incidents_count: 1,
  simulated: true,
  watermark: 'SIMULATED',
};

const HOSPITALS: HospitalView[] = ['H1', 'H2', 'H3', 'H4'].map((id, i) => ({
  hospital_id: id,
  display_name: `${id} Fictional`,
  synthetic: true,
  simulated: true,
  static_registry_tier: 'TIER_3',
  location: { lat: 19.06 + i * 0.015, lon: 72.9 + i * 0.005 },
  static_capabilities: {},
  prep_minutes_by_pathway: { STROKE: 10 },
  resources: [
    {
      resource_id: 'ct_scanner',
      value_type: 'count',
      kind: 'serial',
      description: 'CT',
      value: 1,
      source_tier: 'TIER_2',
      source: 'PORTAL',
      observed_at: '2026-12-21T12:58:00Z',
      age_minutes: 2,
      ttl_minutes: 30,
      freshness_state: 'VERIFIED',
      uncommitted_count: null,
      active_inbound_count: 0,
      serial_queue_minutes: 0,
      available_boolean_value: null,
    },
  ],
  pending_confirmations: [],
  incoming_prealerts: [],
  handover_history: {},
  recent_events: [],
}));

const DETAIL: IncidentDetailResponse = {
  incident: {
    incident_id: 'RR-001',
    pathway_id: 'STROKE',
    origin_id: 'ghatkopar_west_corridor',
    severity: 'CRITICAL',
    intake_flags: {},
    created_at: '2026-12-21T13:00:00Z',
    selected_destination_id: null,
    plan_a_hospital_id: 'H3',
    plan_b_hospital_id: 'H2',
    plan_c_hospital_id: 'H4',
    manual_dispatcher_review_required: false,
    simulated: true,
  },
  handover_card: {},
  prealerts: [],
  confirmations: [],
  overrides: [],
  timeline: [],
  recommendation: {
    incident_id: 'RR-001',
    pathway_id: 'STROKE',
    sim_now: '2026-12-21T13:00:00Z',
    plan_a: {
      hospital_id: 'H3',
      display_name: 'H3',
      eta_minutes: 18,
      prep_minutes: 10,
      serial_queue_minutes: 0,
      readiness_risk_heuristic: 0.12,
      redirect_cost_minutes: 19,
      risk_adjusted_t2t_minutes: 30.2,
      stale_essential: false,
      plan_a_restricted: false,
      explanation: 'Verified',
      requirements: [],
      eta_interval: { low: 17, expected: 18, high: 20, basis_label: 'Normal', simulated_estimate: true },
      manual_confirmation_required: false,
      prealert_status: null,
      score_components: null,
    },
    plan_b: null,
    plan_c: null,
    ranked_candidates: [],
    excluded: {},
    warnings: [],
    manual_dispatcher_review_required: false,
    manual_review_reason: null,
    routes: {
      H3: {
        hospital_id: 'H3',
        provider: 'demo_cached',
        fallback_active: false,
        route_variant: 'normal',
        flooded_avoided: false,
        eta_interval: { low: 17, expected: 18, high: 20, basis_label: 'Normal', simulated_estimate: true },
        geometry: { type: 'LineString', coordinates: [[72.9092, 19.0862], [72.9112, 19.1155]] },
      },
    },
    active_flood_polygons: {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          properties: { polygon_id: 'flood_kurla_segment', label: 'Kurla (sim)' },
          geometry: {
            type: 'Polygon',
            coordinates: [[[72.9028, 19.0742], [72.9062, 19.0742], [72.9062, 19.0768], [72.9028, 19.0768], [72.9028, 19.0742]]],
          },
        },
      ],
    },
    routing_provider: 'demo_cached',
    routing_fallback_active: false,
    simulated: true,
    disclaimer: 'SIMULATED',
    risk_notice: 'Heuristic.',
  },
};

describe('SimulationView & OperationsMap fallback', () => {
  it('renders map fallback with H1–H4 markers, flood polygon, controls, and sync conflicts', async () => {
    const user = userEvent.setup();
    const dispatch = vi.fn().mockResolvedValue(undefined);
    const sync = vi.fn().mockResolvedValue(undefined);

    render(
      <SimulationView
        config={CONFIG}
        simState={SIM_STATE}
        hospitals={HOSPITALS}
        detail={DETAIL}
        offlineQueue={[
          {
            event_id: 'OFF-123',
            event_type: 'SET_TRAFFIC',
            payload: { traffic_scenario: 'heavy' },
            label: 'Set traffic to heavy',
            queued_at: '2026-12-21T13:01:00Z',
          },
        ]}
        lastSyncSummary={{
          applied: 1,
          deduped: 1,
          conflicts: [{ event_id: 'OFF-OLD', event_type: 'SET_RESOURCE', code: 'STALE_OFFLINE_CONFLICT', message: 'Backend newer.' }],
        }}
        cacheSavedAt="2026-12-21T13:00:00Z"
        isUsingCache={false}
        onDispatchSimEvent={dispatch}
        onResetScenario={vi.fn().mockResolvedValue(undefined)}
        onSyncOfflineQueue={sync}
        onEnsureStrokeIncident={vi.fn().mockResolvedValue(undefined)}
      />,
    );

    expect(screen.getByTestId('map-fallback-badge')).toBeInTheDocument();
    expect(screen.getByTestId('flood-poly-flood_kurla_segment')).toBeInTheDocument();
    ['H1', 'H2', 'H3', 'H4'].forEach((id) => {
      expect(screen.getByTestId(`map-marker-${id}`)).toBeInTheDocument();
    });
    expect(screen.getByTestId('sync-summary-banner')).toHaveTextContent(/STALE_OFFLINE_CONFLICT/);

    await user.click(screen.getByTestId('toggle-hindmata-flood'));
    expect(dispatch).toHaveBeenCalledWith(
      'TOGGLE_FLOOD',
      { polygon_id: 'flood_hindmata_segment', active: true },
      'Enable Hindmata flood segment',
    );

    await user.click(screen.getByTestId('traffic-heavy'));
    expect(dispatch).toHaveBeenCalledWith('SET_TRAFFIC', { traffic_scenario: 'heavy' }, 'Set traffic to heavy');

    await user.click(screen.getByTestId('sync-offline-btn'));
    expect(sync).toHaveBeenCalled();
  });
});
