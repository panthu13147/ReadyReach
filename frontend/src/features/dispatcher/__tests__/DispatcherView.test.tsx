import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { DispatcherView } from '../DispatcherView';
import type {
  AppConfigResponse,
  HospitalView,
  IncidentDetailResponse,
} from '../../../types/api';

vi.mock('../../../services/api', () => ({
  api: {
    createIncident: vi.fn(),
    getIncident: vi.fn(),
    sendPreAlert: vi.fn(),
    overrideIncident: vi.fn(),
    reevaluateIncident: vi.fn(),
  },
}));

import { api } from '../../../services/api';

const MOCK_CONFIG: AppConfigResponse = {
  simulated: true,
  watermark: 'SIMULATED',
  disclaimer: 'SIMULATED advisory only.',
  risk_notice: 'Readiness risk is a configurable heuristic in [0, 1], not a calibrated probability.',
  pathways: {
    STROKE: {
      pathway_id: 'STROKE',
      time_critical: true,
      required_static: ['ct_24x7'],
      required_live: ['ct_scanner'],
      intake_flags: { neuro_intervention_selected: false },
      conditional_requirements: [
        { type: 'live', key: 'neuro_intervention_available', when_flag: 'neuro_intervention_selected' },
      ],
      prep_minutes_default: 10,
      stale_resource_eta_tolerance_minutes: 12,
    },
    STEMI: {
      pathway_id: 'STEMI',
      time_critical: true,
      required_static: ['acute_cardiac_pathway'],
      required_live: ['cardiac_team_available'],
      intake_flags: { primary_pci_selected: false },
      conditional_requirements: [
        { type: 'static', key: 'pci_service', when_flag: 'primary_pci_selected' },
      ],
      prep_minutes_default: 12,
      stale_resource_eta_tolerance_minutes: 12,
    },
    CARDIAC_ARREST: {
      pathway_id: 'CARDIAC_ARREST',
      time_critical: true,
      required_static: ['emergency_resuscitation'],
      required_live: ['resuscitation_team_available'],
      intake_flags: { critical_care_required: false },
      conditional_requirements: [],
      prep_minutes_default: 5,
      stale_resource_eta_tolerance_minutes: 8,
    },
    TRAUMA: {
      pathway_id: 'TRAUMA',
      time_critical: true,
      required_static: ['trauma_resuscitation'],
      required_live: ['trauma_team_available'],
      intake_flags: {},
      conditional_requirements: [],
      prep_minutes_default: 12,
      stale_resource_eta_tolerance_minutes: 10,
    },
    OBSTETRIC: {
      pathway_id: 'OBSTETRIC',
      time_critical: true,
      required_static: ['emergency_obstetric_service'],
      required_live: ['obstetric_team_available'],
      intake_flags: {},
      conditional_requirements: [],
      prep_minutes_default: 10,
      stale_resource_eta_tolerance_minutes: 10,
    },
    PAEDIATRIC: {
      pathway_id: 'PAEDIATRIC',
      time_critical: true,
      required_static: ['paediatric_emergency_capability'],
      required_live: ['paediatric_team_available'],
      intake_flags: {},
      conditional_requirements: [],
      prep_minutes_default: 10,
      stale_resource_eta_tolerance_minutes: 10,
    },
  },
  resources: {},
  static_capabilities: {},
  scoring_summary: {},
  demo_origins: {
    ghatkopar_west_corridor: { label: 'Ghatkopar West Corridor (SIMULATED pin)', lat: 19.0862, lon: 72.9092 },
  },
  traffic_regimes: {},
  scenarios: {},
};

const MOCK_HOSPITALS: HospitalView[] = [
  {
    hospital_id: 'H1',
    display_name: 'H1 — Fictional North-East Unit (SIMULATED)',
    synthetic: true,
    simulated: true,
    static_registry_tier: 'TIER_3',
    location: { lat: 19.0928, lon: 72.9154 },
    static_capabilities: {},
    prep_minutes_by_pathway: { STROKE: 10 },
    resources: [],
    pending_confirmations: [],
    incoming_prealerts: [],
    handover_history: {},
    recent_events: [],
  },
  {
    hospital_id: 'H2',
    display_name: 'H2 — Fictional Central-South Unit (SIMULATED)',
    synthetic: true,
    simulated: true,
    static_registry_tier: 'TIER_3',
    location: { lat: 19.0645, lon: 72.8998 },
    static_capabilities: {},
    prep_minutes_by_pathway: { STROKE: 10 },
    resources: [],
    pending_confirmations: [],
    incoming_prealerts: [],
    handover_history: {},
    recent_events: [],
  },
];

const MOCK_DETAIL: IncidentDetailResponse = {
  incident: {
    incident_id: 'RR-001',
    pathway_id: 'STROKE',
    origin_id: 'ghatkopar_west_corridor',
    severity: 'CRITICAL',
    intake_flags: { neuro_intervention_selected: false },
    created_at: '2026-12-21T13:00:00Z',
    selected_destination_id: null,
    plan_a_hospital_id: 'H2',
    plan_b_hospital_id: 'H3',
    plan_c_hospital_id: 'H4',
    manual_dispatcher_review_required: false,
    simulated: true,
  },
  handover_card: { case_id: 'RR-001' },
  prealerts: [],
  confirmations: [],
  overrides: [],
  timeline: [
    {
      event_id: 'E-1',
      seq: 1,
      sim_now: '2026-12-21T13:00:00Z',
      actor_role: 'DISPATCHER',
      event_type: 'INCIDENT_CREATED',
      summary: 'Created synthetic STROKE incident RR-001 (Plan A: H2)',
      incident_id: 'RR-001',
      hospital_id: null,
      payload: {},
    },
  ],
  recommendation: {
    incident_id: 'RR-001',
    pathway_id: 'STROKE',
    sim_now: '2026-12-21T13:00:00Z',
    plan_a: {
      hospital_id: 'H2',
      display_name: 'H2 — Fictional Central-South Unit (SIMULATED)',
      eta_minutes: 17,
      prep_minutes: 10,
      serial_queue_minutes: 0,
      readiness_risk_heuristic: 0.12,
      redirect_cost_minutes: 19,
      risk_adjusted_t2t_minutes: 29.2,
      stale_essential: false,
      plan_a_restricted: false,
      explanation: 'ETA 17 min + preparation 10 min; readiness-risk heuristic 0.12.',
      requirements: [
        {
          key: 'ct_scanner',
          type: 'live',
          state: 'VERIFIED',
          reason: 'Observed 2 min ago via TIER_2.',
          age_minutes: 2,
          ttl_minutes: 30,
          risk: 0.04,
        },
      ],
      eta_interval: {
        low: 16,
        expected: 17,
        high: 19,
        basis_label: 'Simulated normal-traffic corridor variance',
        simulated_estimate: true,
      },
      manual_confirmation_required: false,
      prealert_status: null,
      score_components: {
        base_eta_minutes: 17,
        prep_and_queue_minutes: 10,
        serial_queue_minutes: 0,
        readiness_risk_heuristic: 0.12,
        redirect_cost_minutes: 19,
        weighted_redirect_penalty_minutes: 2.28,
        per_resource_risks: { ct_scanner: 0.04 },
        scarce_consumable_bump_applied: false,
        prealert_timeout_risk_applied: false,
        beta_binomial_history_used: false,
        heuristic_note: MOCK_CONFIG.risk_notice,
      },
    },
    plan_b: null,
    plan_c: null,
    ranked_candidates: [],
    excluded: { H1: ['Required live resource unavailable: ct_scanner'] },
    warnings: ['H1 retained as backup only in other scenarios.'],
    manual_dispatcher_review_required: false,
    manual_review_reason: null,
    routes: {
      H2: {
        hospital_id: 'H2',
        provider: 'demo_cached',
        fallback_active: false,
        route_variant: 'normal',
        flooded_avoided: false,
        eta_interval: {
          low: 16,
          expected: 17,
          high: 19,
          basis_label: 'Simulated normal-traffic corridor variance',
          simulated_estimate: true,
        },
        geometry: {
          type: 'LineString',
          coordinates: [
            [72.9092, 19.0862],
            [72.8998, 19.0645],
          ],
        },
      },
    },
    active_flood_polygons: { type: 'FeatureCollection', features: [] },
    routing_provider: 'demo_cached',
    routing_fallback_active: false,
    simulated: true,
    disclaimer: MOCK_CONFIG.disclaimer,
    risk_notice: MOCK_CONFIG.risk_notice,
  },
};
MOCK_DETAIL.recommendation.ranked_candidates = [MOCK_DETAIL.recommendation.plan_a!];

describe('DispatcherView', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders all six configured pathways dynamically and switches conditional flags', async () => {
    const user = userEvent.setup();
    render(
      <DispatcherView
        config={MOCK_CONFIG}
        hospitals={MOCK_HOSPITALS}
        incidents={[]}
        detail={null}
        loadingDetail={false}
        error={null}
        onRetry={vi.fn()}
        onSelectIncident={vi.fn()}
        onIncidentCreated={vi.fn()}
        onRefreshAll={vi.fn()}
      />,
    );

    expect(screen.getByText(/No active incident selected/i)).toBeInTheDocument();
    const select = screen.getByLabelText(/Emergency Pathway/i);
    expect(select).toHaveTextContent('STROKE');
    expect(select).toHaveTextContent('STEMI');
    expect(select).toHaveTextContent('CARDIAC_ARREST');
    expect(select).toHaveTextContent('TRAUMA');
    expect(select).toHaveTextContent('OBSTETRIC');
    expect(select).toHaveTextContent('PAEDIATRIC');

    await user.selectOptions(select, 'STEMI');
    expect(screen.getByText(/Primary PCI Selected/i)).toBeInTheDocument();
  });

  it('displays Plan A, heuristic disclaimer, exclusions, timeline, and logs manual override', async () => {
    const user = userEvent.setup();
    vi.mocked(api.overrideIncident).mockResolvedValue({
      applied: true,
      event_id: 'OVR-1',
      incident_id: 'RR-001',
      selected_destination_id: 'H2',
      engine_plan_a_id: 'H2',
      reason: 'Radio confirmation from crew',
      operator_role: 'DISPATCHER',
      recorded_at: '2026-12-21T13:00:00Z',
    });
    const refresh = vi.fn().mockResolvedValue(undefined);

    render(
      <DispatcherView
        config={MOCK_CONFIG}
        hospitals={MOCK_HOSPITALS}
        incidents={[MOCK_DETAIL.incident]}
        detail={MOCK_DETAIL}
        loadingDetail={false}
        error={null}
        onRetry={vi.fn()}
        onSelectIncident={vi.fn()}
        onIncidentCreated={vi.fn()}
        onRefreshAll={refresh}
      />,
    );

    expect(screen.getByTestId('plan-a-card')).toHaveTextContent('H2');
    expect(screen.getByTestId('score-breakdown-panel')).toHaveTextContent(/not a calibrated probability/i);
    expect(screen.getByTestId('excluded-hospitals-panel')).toHaveTextContent('ct_scanner');
    expect(screen.getByTestId('event-timeline')).toHaveTextContent('INCIDENT_CREATED');

    await user.click(screen.getByRole('button', { name: /Override/i }));
    // Mandatory justification prevents empty submission.
    await user.click(screen.getByRole('button', { name: /Log Manual Override/i }));
    expect(screen.getByText(/at least 3 characters/i)).toBeInTheDocument();

    await user.type(
      screen.getByLabelText(/Override justification/i),
      'Radio confirmation from crew',
    );
    await user.click(screen.getByRole('button', { name: /Log Manual Override/i }));

    await waitFor(() => {
      expect(api.overrideIncident).toHaveBeenCalledWith('RR-001', {
        target_hospital_id: 'H2',
        reason: 'Radio confirmation from crew',
        operator_role: 'DISPATCHER',
      });
    });
    expect(refresh).toHaveBeenCalled();
  });

  it('shows loading and error states cleanly', () => {
    const { rerender } = render(
      <DispatcherView
        config={MOCK_CONFIG}
        hospitals={MOCK_HOSPITALS}
        incidents={[]}
        detail={null}
        loadingDetail
        error={null}
        onRetry={vi.fn()}
        onSelectIncident={vi.fn()}
        onIncidentCreated={vi.fn()}
        onRefreshAll={vi.fn()}
      />,
    );
    expect(screen.getByText(/Running matching engine/i)).toBeInTheDocument();

    rerender(
      <DispatcherView
        config={MOCK_CONFIG}
        hospitals={MOCK_HOSPITALS}
        incidents={[]}
        detail={null}
        loadingDetail={false}
        error="Backend unreachable"
        onRetry={vi.fn()}
        onSelectIncident={vi.fn()}
        onIncidentCreated={vi.fn()}
        onRefreshAll={vi.fn()}
      />,
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Backend unreachable');
  });
});
