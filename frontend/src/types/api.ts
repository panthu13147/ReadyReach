export type SourceTier = 'TIER_1' | 'TIER_2' | 'TIER_3' | 'TIER_4';
export type FreshnessState = 'VERIFIED' | 'STALE' | 'UNKNOWN' | 'UNAVAILABLE';
export type SeverityLevel = 'CRITICAL' | 'HIGH' | 'MODERATE';

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: unknown;
  };
}

export interface HealthResponse {
  status: string;
  engine_version: string;
  backend_version: string;
  routing_provider: string;
  routing_fallback_active: boolean;
  routing_warning: string | null;
  simulated: boolean;
  watermark: string;
  sim_now: string;
  offline_mode: boolean;
  disclaimer: string;
}

export interface ConditionalRequirementConfig {
  type: 'static' | 'live';
  key: string;
  when_flag: string;
}

export interface PathwayConfigView {
  pathway_id: string;
  time_critical: boolean;
  required_static: string[];
  required_live: string[];
  intake_flags: Record<string, boolean>;
  conditional_requirements: ConditionalRequirementConfig[];
  prep_minutes_default: number;
  stale_resource_eta_tolerance_minutes: number;
}

export interface ResourceDefinitionView {
  resource_id: string;
  value_type: 'boolean' | 'count';
  kind: 'flag' | 'consumable' | 'serial';
  default_ttl_minutes: number;
  default_service_minutes: number;
  available_boolean_value: boolean;
  description: string;
}

export interface OriginOption {
  label: string;
  lat: number;
  lon: number;
}

export interface TrafficRegimeInfo {
  multiplier: number;
  interval_minus_minutes: number;
  interval_plus_minutes: number;
  basis_label: string;
}

export interface ScenarioMeta {
  scenario_id: string;
  title: string;
  description: string;
  seed: number;
  sim_start_utc: string;
}

export interface FloodPolygonMeta {
  polygon_id: string;
  label: string;
}

export interface AppConfigResponse {
  simulated: boolean;
  watermark: string;
  disclaimer: string;
  risk_notice: string;
  pathways: Record<string, PathwayConfigView>;
  resources: Record<string, ResourceDefinitionView>;
  static_capabilities: Record<string, { description?: string }>;
  scoring_summary: Record<string, unknown>;
  demo_origins: Record<string, OriginOption>;
  traffic_regimes: Record<string, TrafficRegimeInfo>;
  flood_polygons?: FloodPolygonMeta[];
  scenarios: Record<string, ScenarioMeta>;
}

export interface LocationModel {
  lat: number;
  lon: number;
  corridor_label?: string | null;
}

export interface EtaInterval {
  low: number;
  expected: number;
  high: number;
  basis_label: string;
  simulated_estimate: boolean;
}

export interface ResourceView {
  resource_id: string;
  value_type: 'boolean' | 'count';
  kind: 'flag' | 'consumable' | 'serial';
  description: string;
  value: boolean | number | null;
  source_tier: SourceTier | null;
  source: string | null;
  observed_at: string | null;
  age_minutes: number | null;
  ttl_minutes: number;
  freshness_state: FreshnessState;
  uncommitted_count: number | null;
  active_inbound_count: number;
  serial_queue_minutes: number;
  available_boolean_value: boolean | null;
}

export interface ConfirmationRequestView {
  request_id: string;
  incident_id: string;
  hospital_id: string;
  resource_id: string;
  status: string;
  requested_at: string;
  responded_at: string | null;
  note: string | null;
}

export interface PreAlertSummaryView {
  incident_id: string;
  hospital_id: string;
  status: string;
  updated_at: string;
  preparation_started_at: string | null;
  initial_remaining_minutes: number | null;
  confirmed_remaining_minutes: number | null;
  handover_card: Record<string, unknown>;
  notice: string;
}

export interface HospitalView {
  hospital_id: string;
  display_name: string;
  synthetic: boolean;
  simulated: boolean;
  static_registry_tier: string;
  location: LocationModel;
  static_capabilities: Record<string, boolean>;
  prep_minutes_by_pathway: Record<string, number>;
  resources: ResourceView[];
  pending_confirmations: ConfirmationRequestView[];
  incoming_prealerts: PreAlertSummaryView[];
  handover_history: Record<string, Record<string, number>>;
  recent_events: Record<string, unknown>[];
}

export interface HospitalsListResponse {
  hospitals: HospitalView[];
  simulated: boolean;
  watermark: string;
}

export interface RequirementView {
  key: string;
  type: string;
  state: FreshnessState;
  reason: string;
  age_minutes: number | null;
  ttl_minutes: number | null;
  risk: number;
}

export interface RouteInfoView {
  hospital_id: string;
  provider: string;
  fallback_active: boolean;
  route_variant: 'normal' | 'flood_avoid' | string;
  flooded_avoided: boolean;
  eta_interval: EtaInterval;
  geometry: {
    type: 'LineString';
    coordinates: [number, number][];
  };
}

export interface ScoreComponentsView {
  base_eta_minutes: number;
  prep_and_queue_minutes: number;
  serial_queue_minutes: number;
  readiness_risk_heuristic: number;
  redirect_cost_minutes: number;
  weighted_redirect_penalty_minutes: number;
  per_resource_risks: Record<string, number>;
  scarce_consumable_bump_applied: boolean;
  prealert_timeout_risk_applied: boolean;
  beta_binomial_history_used: boolean;
  heuristic_note: string;
}

export interface CandidateView {
  hospital_id: string;
  display_name: string;
  eta_minutes: number;
  prep_minutes: number;
  serial_queue_minutes: number;
  readiness_risk_heuristic: number;
  redirect_cost_minutes: number;
  risk_adjusted_t2t_minutes: number;
  stale_essential: boolean;
  plan_a_restricted: boolean;
  explanation: string;
  requirements: RequirementView[];
  eta_interval: EtaInterval | null;
  manual_confirmation_required: boolean;
  prealert_status: string | null;
  score_components: ScoreComponentsView | null;
}

export interface FloodPolygonCollection {
  type: 'FeatureCollection';
  features: {
    type: 'Feature';
    properties: {
      polygon_id: string;
      label?: string;
      simulated?: boolean;
      [key: string]: unknown;
    };
    geometry: {
      type: 'Polygon';
      coordinates: [number, number][][];
    };
  }[];
}

export interface RecommendationResponse {
  incident_id: string;
  pathway_id: string;
  sim_now: string;
  plan_a: CandidateView | null;
  plan_b: CandidateView | null;
  plan_c: CandidateView | null;
  ranked_candidates: CandidateView[];
  excluded: Record<string, string[]>;
  warnings: string[];
  manual_dispatcher_review_required: boolean;
  manual_review_reason: string | null;
  routes: Record<string, RouteInfoView>;
  active_flood_polygons: FloodPolygonCollection;
  routing_provider: string;
  routing_fallback_active: boolean;
  simulated: boolean;
  disclaimer: string;
  risk_notice: string;
}

export interface TimelineEvent {
  event_id: string;
  seq: number;
  sim_now: string;
  actor_role: string;
  event_type: string;
  summary: string;
  incident_id: string | null;
  hospital_id: string | null;
  payload: Record<string, unknown>;
}

export interface IncidentSummaryView {
  incident_id: string;
  pathway_id: string;
  origin_id: string;
  severity: SeverityLevel;
  intake_flags: Record<string, boolean>;
  created_at: string;
  selected_destination_id: string | null;
  plan_a_hospital_id: string | null;
  plan_b_hospital_id: string | null;
  plan_c_hospital_id: string | null;
  manual_dispatcher_review_required: boolean;
  simulated: boolean;
}

export interface OverrideRecord {
  event_id: string;
  incident_id: string;
  target_hospital_id: string;
  engine_plan_a_id: string | null;
  reason: string;
  operator_role: string;
  recorded_at: string;
}

export interface IncidentsListResponse {
  incidents: IncidentSummaryView[];
  simulated: boolean;
}

export interface CreateIncidentPayload {
  pathway_id: string;
  origin_id: string;
  severity: SeverityLevel;
  intake_flags: Record<string, boolean>;
  age_band: string;
  synthetic_vitals: Record<string, string | number>;
  last_known_well_minutes_ago: number | null;
  interventions_given: string[];
}

export interface CreateIncidentResponse {
  incident: IncidentSummaryView;
  handover_card: Record<string, unknown>;
  recommendation: RecommendationResponse;
}

export interface IncidentDetailResponse {
  incident: IncidentSummaryView;
  handover_card: Record<string, unknown>;
  prealerts: PreAlertSummaryView[];
  confirmations: ConfirmationRequestView[];
  overrides: OverrideRecord[];
  timeline: TimelineEvent[];
  recommendation: RecommendationResponse;
}

export interface OverridePayload {
  target_hospital_id: string;
  reason: string;
  operator_role?: string;
}

export interface OverrideResponse {
  applied: boolean;
  event_id: string;
  incident_id: string;
  selected_destination_id: string;
  engine_plan_a_id: string | null;
  reason: string;
  operator_role: string;
  recorded_at: string;
}

export interface PreAlertCreateResponse {
  applied: boolean;
  event_id: string;
  prealert: PreAlertSummaryView;
  confirmation_requests: ConfirmationRequestView[];
  timeline_event: TimelineEvent | null;
  notice: string;
}

export type PreAlertActionStatus =
  | 'RECEIVED'
  | 'ACCEPTED'
  | 'PREPARING'
  | 'READY'
  | 'DECLINED'
  | 'TIMED_OUT';

export type ConfirmationOutcome =
  | 'CONFIRM_AVAILABLE'
  | 'REPORT_UNAVAILABLE'
  | 'NO_RESPONSE_TIMEOUT';

export interface ResourceUpdatePayload {
  value: boolean | number;
  source_tier?: SourceTier;
  source?: string;
  note?: string;
  event_id?: string;
}

export interface ResourceUpdateResponse {
  applied: boolean;
  event_id: string;
  hospital_id: string;
  resource: ResourceView;
  reevaluated_incidents: string[];
  simulated: boolean;
}

export interface DiversionResponse {
  applied: boolean;
  event_id: string;
  hospital_id: string;
  diversion_active: boolean;
  promoted_incidents: Record<string, unknown>[];
  simulated: boolean;
}

export interface ConfirmationRespondPayload {
  outcome: ConfirmationOutcome;
  value?: boolean | number;
  note?: string;
  source_tier?: SourceTier;
  source?: string;
}

export interface ConfirmationRespondResponse {
  applied: boolean;
  event_id: string;
  confirmation: ConfirmationRequestView;
  updated_resource: ResourceView | null;
  reevaluated_incidents: string[];
  manual_phone_confirmation_required: boolean;
  simulated: boolean;
}

export interface HospitalResponsePayload {
  hospital_id: string;
  status: PreAlertActionStatus;
  confirmed_remaining_minutes?: number | null;
  note?: string;
  actor_role?: string;
}

export interface HospitalResponseResult {
  applied: boolean;
  event_id: string;
  prealert: PreAlertSummaryView;
  commitment_status: string | null;
  promoted_plan_change: {
    previous_plan_a: string | null;
    previous_plan_b: string | null;
    new_plan_a: string | null;
    new_plan_b: string | null;
    promoted_from_plan_b: boolean;
    handover_card_preserved: boolean;
  } | null;
  recommendation: RecommendationResponse;
  notice: string;
}

export type TrafficScenario = 'normal' | 'peak' | 'heavy';

export interface SimulationStateView {
  scenario_id: string;
  seed: number;
  sim_now: string;
  traffic_scenario: TrafficScenario;
  flood_active: boolean;
  flood_polygon_ids: string[];
  offline_mode: boolean;
  reporting_delay_minutes: number;
  routing_provider: string;
  routing_fallback_active: boolean;
  active_incidents_count: number;
  simulated: boolean;
  watermark: string;
}

export type SimulationEventType =
  | 'SET_RESOURCE'
  | 'SET_DIVERSION'
  | 'TRIGGER_NO_RESPONSE'
  | 'TOGGLE_FLOOD'
  | 'SET_TRAFFIC'
  | 'SET_OFFLINE'
  | 'SET_REPORTING_DELAY'
  | 'ADVANCE_CLOCK'
  | 'SPAWN_SECOND_INCIDENT'
  | 'SYNC_OFFLINE_QUEUE';

export interface SyncConflict {
  event_id: string;
  event_type: string;
  code: string;
  message: string;
}

export interface SimulationEventResponse {
  applied: boolean;
  event_id: string;
  simulation_state: SimulationStateView;
  affected_incidents: string[];
  events_created: Record<string, unknown>[];
  details: {
    applied_ids?: string[];
    deduped_ids?: string[];
    conflicts?: SyncConflict[];
    [key: string]: unknown;
  };
}

export interface SimulationResetResponse {
  simulation_state: SimulationStateView;
  hospitals_count: number;
  incidents_count: number;
  message: string;
}

export interface QueuedOfflineEvent {
  event_id: string;
  event_type: SimulationEventType;
  payload: Record<string, unknown>;
  label: string;
  queued_at: string;
  base_observed_at?: string | null;
}

export interface SimulationRunSummary {
  run_id: string;
  preset: string;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | string;
  progress_pct: number;
  stage: string;
  total_held_out_cases: number;
  eval_seeds_range: string;
  generated_at: string;
  label: string;
}

export interface StrategyMetricRow {
  strategy: string;
  n_cases: number;
  n_seeds: number;
  mean_t2t_min: number;
  mean_t2t_ci_low: number;
  mean_t2t_ci_high: number;
  median_t2t_min: number;
  p90_t2t_min: number;
  redirections_per_100: number;
  redirections_ci_low: number;
  redirections_ci_high: number;
  total_secondary_delay_min: number;
  mean_secondary_delay_min: number;
  pct_ready_at_arrival: number;
  pct_fresh_at_dispatch: number;
  no_eligible_rate_pct: number;
  backup_rejected_count: number;
  avg_serial_queue_min: number;
}

export interface RegimeMetricRow {
  regime: string;
  strategy: string;
  n_cases: number;
  mean_t2t_min: number;
  p90_t2t_min: number;
  redirections_per_100: number;
  pct_ready_at_arrival: number;
}

export interface ArtifactLink {
  filename: string;
  url: string;
}

export interface SimulationRunDetail {
  run_id: string;
  status: string;
  progress_pct: number;
  stage: string;
  simulated: boolean;
  label: string;
  summary?: {
    preset: string;
    train_seeds_range: string;
    eval_seeds_range: string;
    n_eval_seeds: number;
    cases_per_seed: number;
    total_held_out_cases: number;
    bootstrap_resamples: number;
    assumptions: string[];
  };
  metrics_by_strategy?: StrategyMetricRow[];
  metrics_by_regime?: RegimeMetricRow[];
  ablation_results?: StrategyMetricRow[];
  sensitivity_results?: Record<string, string | number>[];
  charts?: ArtifactLink[];
  artifacts?: ArtifactLink[];
}

export interface WsEventMessage {
  type:
    | 'pong'
    | 'hospital_updated'
    | 'incident_updated'
    | 'prealert_updated'
    | 'confirmation_updated'
    | 'sim_updated'
    | 'sim_run_completed';
  seq?: number;
  sim_now?: string;
  event_id?: string;
  payload?: Record<string, unknown>;
}
