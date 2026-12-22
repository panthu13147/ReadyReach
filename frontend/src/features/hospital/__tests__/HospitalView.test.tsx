import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { HospitalConsoleView } from '../HospitalView';
import type { AppConfigResponse, HospitalView } from '../../../types/api';

vi.mock('../../../services/api', () => ({
  api: {
    respondToIncidentPreAlert: vi.fn(),
    updateHospitalResource: vi.fn(),
    setHospitalDiversion: vi.fn(),
    respondToConfirmation: vi.fn(),
  },
}));

import { api } from '../../../services/api';

const MOCK_CONFIG: AppConfigResponse = {
  simulated: true,
  watermark: 'SIMULATED',
  disclaimer: 'SIMULATED',
  risk_notice: 'Heuristic only.',
  pathways: {
    STROKE: {
      pathway_id: 'STROKE',
      time_critical: true,
      required_static: ['ct_24x7'],
      required_live: ['ct_scanner'],
      intake_flags: {},
      conditional_requirements: [],
      prep_minutes_default: 10,
      stale_resource_eta_tolerance_minutes: 12,
    },
  },
  resources: {
    diversion_active: {
      resource_id: 'diversion_active',
      value_type: 'boolean',
      kind: 'flag',
      default_ttl_minutes: 10,
      default_service_minutes: 0,
      available_boolean_value: false,
      description: 'Hospital-wide diversion status.',
    },
    ct_scanner: {
      resource_id: 'ct_scanner',
      value_type: 'count',
      kind: 'serial',
      default_ttl_minutes: 30,
      default_service_minutes: 20,
      available_boolean_value: true,
      description: 'Operational CT scanners.',
    },
    icu_beds: {
      resource_id: 'icu_beds',
      value_type: 'count',
      kind: 'consumable',
      default_ttl_minutes: 15,
      default_service_minutes: 0,
      available_boolean_value: true,
      description: 'Reported available ICU beds.',
    },
  },
  static_capabilities: {},
  scoring_summary: {},
  demo_origins: {},
  traffic_regimes: {},
  scenarios: {},
};

const MOCK_HOSPITAL: HospitalView = {
  hospital_id: 'H2',
  display_name: 'H2 — Fictional Central-South Unit (SIMULATED)',
  synthetic: true,
  simulated: true,
  static_registry_tier: 'TIER_3',
  location: { lat: 19.0645, lon: 72.8998 },
  static_capabilities: {},
  prep_minutes_by_pathway: { STROKE: 10 },
  resources: [
    {
      resource_id: 'diversion_active',
      value_type: 'boolean',
      kind: 'flag',
      description: 'Hospital-wide diversion status.',
      value: false,
      source_tier: 'TIER_2',
      source: 'SIMULATED_HOSPITAL_PORTAL',
      observed_at: '2026-12-21T12:58:00Z',
      age_minutes: 2,
      ttl_minutes: 10,
      freshness_state: 'VERIFIED',
      uncommitted_count: null,
      active_inbound_count: 1,
      serial_queue_minutes: 0,
      available_boolean_value: false,
    },
    {
      resource_id: 'ct_scanner',
      value_type: 'count',
      kind: 'serial',
      description: 'Operational CT scanners.',
      value: 1,
      source_tier: 'TIER_2',
      source: 'SIMULATED_HOSPITAL_PORTAL',
      observed_at: '2026-12-21T12:05:00Z',
      age_minutes: 55,
      ttl_minutes: 30,
      freshness_state: 'STALE',
      uncommitted_count: null,
      active_inbound_count: 1,
      serial_queue_minutes: 20,
      available_boolean_value: null,
    },
    {
      resource_id: 'icu_beds',
      value_type: 'count',
      kind: 'consumable',
      description: 'Reported available ICU beds.',
      value: 1,
      source_tier: 'TIER_2',
      source: 'SIMULATED_HOSPITAL_PORTAL',
      observed_at: '2026-12-21T12:58:00Z',
      age_minutes: 2,
      ttl_minutes: 15,
      freshness_state: 'VERIFIED',
      uncommitted_count: 0,
      active_inbound_count: 1,
      serial_queue_minutes: 0,
      available_boolean_value: null,
    },
  ],
  pending_confirmations: [
    {
      request_id: 'CONF-1',
      incident_id: 'RR-001',
      hospital_id: 'H2',
      resource_id: 'ct_scanner',
      status: 'PENDING',
      requested_at: '2026-12-21T13:00:00Z',
      responded_at: null,
      note: null,
    },
  ],
  incoming_prealerts: [
    {
      incident_id: 'RR-001',
      hospital_id: 'H2',
      status: 'SENT',
      updated_at: '2026-12-21T13:00:00Z',
      preparation_started_at: null,
      initial_remaining_minutes: null,
      confirmed_remaining_minutes: null,
      handover_card: {
        case_id: 'RR-001',
        pathway_id: 'STROKE',
        severity: 'CRITICAL',
        age_band: '55-64',
        last_known_well_minutes_ago: 45,
        synthetic_vitals: { bp: '158/94', hr_bpm: 92 },
        interventions_given: ['IV line placed'],
        resources_to_prepare: ['ct_scanner', 'stroke_team_available'],
        eta_interval: { low: 16, expected: 17, high: 19 },
      },
      notice: 'Acceptance acknowledges readiness; not a guaranteed bed reservation.',
    },
  ],
  handover_history: {},
  recent_events: [],
};

describe('HospitalConsoleView', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('displays scoped queue, handover card, non-reservation notice, inbound demand, and responds to actions', async () => {
    const user = userEvent.setup();
    const mutated = vi.fn().mockResolvedValue(undefined);
    vi.mocked(api.respondToIncidentPreAlert).mockResolvedValue({
      applied: true,
      event_id: 'EV-1',
      prealert: { ...MOCK_HOSPITAL.incoming_prealerts[0], status: 'ACCEPTED' },
      commitment_status: 'ACCEPTED',
      promoted_plan_change: null,
      recommendation: {} as never,
      notice: 'Not a guaranteed bed reservation.',
    });
    vi.mocked(api.respondToConfirmation).mockResolvedValue({
      applied: true,
      event_id: 'EV-2',
      confirmation: { ...MOCK_HOSPITAL.pending_confirmations[0], status: 'CONFIRMED' },
      updated_resource: null,
      reevaluated_incidents: ['RR-001'],
      manual_phone_confirmation_required: false,
      simulated: true,
    });
    vi.mocked(api.updateHospitalResource).mockResolvedValue({
      applied: true,
      event_id: 'EV-3',
      hospital_id: 'H2',
      resource: { ...MOCK_HOSPITAL.resources[2], value: 2, freshness_state: 'VERIFIED' },
      reevaluated_incidents: ['RR-001'],
      simulated: true,
    });

    render(
      <HospitalConsoleView
        config={MOCK_CONFIG}
        hospitalId="H2"
        hospital={MOCK_HOSPITAL}
        loading={false}
        error={null}
        simNow="2026-12-21T13:00:00Z"
        onRetry={vi.fn()}
        onStateMutated={mutated}
      />,
    );

    expect(screen.getByText(/Not Real Authentication/i)).toBeInTheDocument();
    expect(screen.getByTestId('handover-card')).toHaveTextContent(/Not a guaranteed bed reservation/i);
    expect(screen.getByTestId('handover-card')).toHaveTextContent(/55-64/);
    expect(screen.getByTestId('inbound-ledger-notice')).toHaveTextContent(/1 active acknowledged inbound/i);
    expect(screen.getByTestId('resource-row-ct_scanner')).toHaveTextContent(/Inbound queue \+20m/i);
    expect(screen.getByTestId('resource-row-icu_beds')).toHaveTextContent(/Uncommitted: 0/i);

    await user.click(screen.getByRole('button', { name: /Accept Case/i }));
    await waitFor(() => {
      expect(api.respondToIncidentPreAlert).toHaveBeenCalledWith('RR-001', {
        hospital_id: 'H2',
        status: 'ACCEPTED',
        confirmed_remaining_minutes: undefined,
        note: undefined,
        actor_role: 'HOSPITAL_H2',
      });
    });

    await user.click(screen.getByRole('button', { name: /^Confirm$/i }));
    await waitFor(() => {
      expect(api.respondToConfirmation).toHaveBeenCalledWith('H2', 'CONF-1', {
        outcome: 'CONFIRM_AVAILABLE',
        note: undefined,
        source_tier: 'TIER_2',
        source: 'SIMULATED_HOSPITAL_PORTAL',
      });
    });

    const icuRow = screen.getByTestId('resource-row-icu_beds');
    const icuInput = icuRow.querySelector('input[type="number"]') as HTMLInputElement;
    await user.clear(icuInput);
    await user.type(icuInput, '2');
    await user.click(icuRow.querySelector('button')!);
    await waitFor(() => {
      expect(api.updateHospitalResource).toHaveBeenCalledWith('H2', 'icu_beds', {
        value: 2,
        source_tier: 'TIER_2',
        source: 'SIMULATED_HOSPITAL_PORTAL',
      });
    });
  });

  it('requires confirmation dialog before declining a case', async () => {
    const user = userEvent.setup();
    vi.mocked(api.respondToIncidentPreAlert).mockResolvedValue({
      applied: true,
      event_id: 'EV-DECL',
      prealert: { ...MOCK_HOSPITAL.incoming_prealerts[0], status: 'DECLINED' },
      commitment_status: 'CANCELLED',
      promoted_plan_change: {
        previous_plan_a: 'H2',
        previous_plan_b: 'H3',
        new_plan_a: 'H3',
        new_plan_b: 'H4',
        promoted_from_plan_b: true,
        handover_card_preserved: true,
      },
      recommendation: {} as never,
      notice: 'Not a guaranteed bed reservation.',
    });

    render(
      <HospitalConsoleView
        config={MOCK_CONFIG}
        hospitalId="H2"
        hospital={MOCK_HOSPITAL}
        loading={false}
        error={null}
        simNow="2026-12-21T13:00:00Z"
        onRetry={vi.fn()}
        onStateMutated={vi.fn().mockResolvedValue(undefined)}
      />,
    );

    await user.click(screen.getByRole('button', { name: /^Decline$/i }));
    await user.type(screen.getByLabelText(/Decline reason/i), 'CT bay blocked');
    await user.click(screen.getByRole('button', { name: /Confirm Decline/i }));

    await waitFor(() => {
      expect(api.respondToIncidentPreAlert).toHaveBeenCalledWith('RR-001', {
        hospital_id: 'H2',
        status: 'DECLINED',
        confirmed_remaining_minutes: undefined,
        note: 'CT bay blocked',
        actor_role: 'HOSPITAL_H2',
      });
    });
  });

  it('disables all progression controls on terminal TIMED_OUT and DECLINED pre-alerts', () => {
    for (const terminalStatus of ['TIMED_OUT', 'DECLINED'] as const) {
      const { unmount } = render(
        <HospitalConsoleView
          config={MOCK_CONFIG}
          hospitalId="H1"
          hospital={{
            ...MOCK_HOSPITAL,
            hospital_id: 'H1',
            incoming_prealerts: [
              {
                ...MOCK_HOSPITAL.incoming_prealerts[0],
                hospital_id: 'H1',
                status: terminalStatus,
              },
            ],
          }}
          loading={false}
          error={null}
          simNow="2026-12-21T13:00:00Z"
          onRetry={vi.fn()}
          onStateMutated={vi.fn().mockResolvedValue(undefined)}
        />,
      );

      for (const label of [
        /Mark Received/i,
        /Accept Case/i,
        /^Preparing$/i,
        /Mark Ready/i,
        /^Timed Out$/i,
        /^Decline$/i,
      ]) {
        expect(screen.getByRole('button', { name: label })).toBeDisabled();
      }
      expect(
        screen.getByTestId(
          terminalStatus === 'TIMED_OUT' ? 'timed-out-lock-notice' : 'declined-lock-notice',
        ),
      ).toHaveTextContent(/send a new pre-alert/i);
      expect(screen.getByTestId('confirmation-inbox')).toHaveTextContent(
        /separate from patient handover/i,
      );
      unmount();
    }
  });
});
