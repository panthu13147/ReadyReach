import { useState } from 'react';
import {
  AlertTriangle,
  Ban,
  BarChart3,
  Clock,
  CloudRain,
  PlusCircle,
  RefreshCcw,
  RotateCcw,
  ServerOff,
  SlidersHorizontal,
  Timer,
  Upload,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { EmptyState, ErrorState } from '../../components/EmptyErrorState';
import { OperationsMap } from '../../components/map/OperationsMap';
import { StatusBadge } from '../../components/StatusBadge';
import { formatMinutes, formatShortTime } from '../../services/format';
import { SimResultsPanel } from './SimResultsPanel';
import type {
  AppConfigResponse,
  HospitalView,
  IncidentDetailResponse,
  QueuedOfflineEvent,
  SimulationEventType,
  SimulationStateView,
  SyncConflict,
  TrafficScenario,
} from '../../types/api';

interface SimulationViewProps {
  config: AppConfigResponse;
  simState: SimulationStateView | null;
  hospitals: HospitalView[];
  detail: IncidentDetailResponse | null;
  offlineQueue: QueuedOfflineEvent[];
  lastSyncSummary: {
    applied: number;
    deduped: number;
    conflicts: SyncConflict[];
  } | null;
  cacheSavedAt: string | null;
  isUsingCache: boolean;
  onDispatchSimEvent: (
    eventType: SimulationEventType,
    payload: Record<string, unknown>,
    label: string,
    baseObservedAt?: string | null,
  ) => Promise<void>;
  onResetScenario: (scenarioId: string) => Promise<void>;
  onSyncOfflineQueue: () => Promise<void>;
  onEnsureStrokeIncident: () => Promise<void>;
}

export function SimulationView({
  config,
  simState,
  hospitals,
  detail,
  offlineQueue,
  lastSyncSummary,
  cacheSavedAt,
  isUsingCache,
  onDispatchSimEvent,
  onResetScenario,
  onSyncOfflineQueue,
  onEnsureStrokeIncident,
}: SimulationViewProps) {
  const [scenarioId, setScenarioId] = useState<string>(
    simState?.scenario_id ?? 'canonical_stroke_monsoon',
  );
  const [divertHospitalId, setDivertHospitalId] = useState<string>('H2');
  const [busyLabel, setBusyLabel] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [confirmResetOpen, setConfirmResetOpen] = useState(false);
  const [confirmDivertActive, setConfirmDivertActive] = useState<boolean | null>(null);
  const [selectedMapHid, setSelectedMapHid] = useState<string | null>(null);
  const [subTab, setSubTab] = useState<'controls' | 'results'>('controls');

  const run = async (label: string, fn: () => Promise<void>) => {
    setBusyLabel(label);
    setActionError(null);
    try {
      await fn();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : `${label} failed.`);
    } finally {
      setBusyLabel(null);
    }
  };

  const activePolys = new Set(simState?.flood_polygon_ids ?? []);
  const kurlaOn = activePolys.has('flood_kurla_segment');
  const hindmataOn = activePolys.has('flood_hindmata_segment');
  const h1CtRes = hospitals
    .find((h) => h.hospital_id === 'H1')
    ?.resources.find((r) => r.resource_id === 'ct_scanner');
  const h1CtDown = h1CtRes?.value === 0;
  const divertHospital = hospitals.find((h) => h.hospital_id === divertHospitalId);
  const divertActiveNow =
    divertHospital?.resources.find((r) => r.resource_id === 'diversion_active')?.value === true;

  const rec = detail?.recommendation ?? null;
  const originLocation = detail
    ? (config.demo_origins[detail.incident.origin_id] ?? null)
    : null;

  return (
    <div className="space-y-2.5" data-testid="simulation-control-view">
      {/* Sub-navigation & Simulation Telemetry Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border border-[#1e2a3d] bg-[#0b111b] px-3 py-0">
        <div className="flex items-center gap-4">
          <div className="flex items-stretch gap-1" role="tablist" aria-label="Simulation views">
            <button
              type="button"
              role="tab"
              aria-selected={subTab === 'controls'}
              onClick={() => setSubTab('controls')}
              className={`inline-flex items-center gap-1.5 border-b-2 px-2.5 py-2 text-[11.5px] font-medium transition ${
                subTab === 'controls'
                  ? 'border-[#cfa048] text-[#e8c373]'
                  : 'border-transparent text-slate-400 hover:text-slate-200'
              }`}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
              Controls &amp; Map
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={subTab === 'results'}
              data-testid="sim-results-subtab"
              onClick={() => setSubTab('results')}
              className={`inline-flex items-center gap-1.5 border-b-2 px-2.5 py-2 text-[11.5px] font-medium transition ${
                subTab === 'results'
                  ? 'border-[#cfa048] text-[#e8c373]'
                  : 'border-transparent text-slate-400 hover:text-slate-200'
              }`}
            >
              <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
              Evaluation Results
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 py-1.5 font-mono text-[10px] tabular-nums">
          <span className="text-slate-400">
            Seed <strong className="text-slate-200">{simState?.seed ?? '—'}</strong>
          </span>
          <span className="text-slate-400">
            Lag <strong className="text-slate-200">{simState?.reporting_delay_minutes ?? 0}m</strong>
          </span>
          <span className="text-slate-400">
            Cases <strong className="text-slate-200">{simState?.active_incidents_count ?? 0}</strong>
          </span>
          {isUsingCache && (
            <span className="font-semibold text-[#f0b95a]">
              CACHED {cacheSavedAt ? `(${formatShortTime(cacheSavedAt)})` : ''}
            </span>
          )}
          <span
            className={`inline-flex items-center gap-1 font-semibold ${
              simState?.offline_mode ? 'text-[#f0838b]' : 'text-[#5cd6a6]'
            }`}
          >
            {simState?.offline_mode ? (
              <WifiOff className="h-3 w-3" aria-hidden="true" />
            ) : (
              <Wifi className="h-3 w-3" aria-hidden="true" />
            )}
            {simState?.offline_mode ? 'SIM OFFLINE' : 'SIM ONLINE'}
          </span>
        </div>
      </div>

      {actionError && (
        <ErrorState
          title="Simulation command failed"
          message={actionError}
          onRetry={() => setActionError(null)}
        />
      )}

      {subTab === 'results' ? (
        <SimResultsPanel />
      ) : (
        <div className="grid grid-cols-1 gap-2.5 lg:grid-cols-[380px_minmax(0,1fr)] xl:grid-cols-[410px_minmax(0,1fr)]">
          {/* Left: Structured Category Control Deck (hairline dividers, zero card soup) */}
          <div className="divide-y divide-[#1e2a3d] border border-[#1e2a3d] bg-[#0b111b]">
            {/* Scenario Baseline */}
            <section className="p-3">
              <div className="mb-1.5 flex items-center justify-between">
                <h3 className="ops-section-label text-slate-200">Scenario Baseline</h3>
                {!detail && (
                  <button
                    type="button"
                    disabled={busyLabel !== null}
                    onClick={() => void run('Seed Stroke Case', onEnsureStrokeIncident)}
                    className="font-mono text-[10px] font-semibold text-[#e8c373] hover:underline disabled:opacity-50"
                  >
                    + Start Stroke Demo
                  </button>
                )}
              </div>
              <div className="flex gap-1.5">
                <select
                  aria-label="Scenario preset"
                  value={scenarioId}
                  onChange={(e) => setScenarioId(e.target.value)}
                  className="ops-control flex-1 px-2 py-1 text-[11px]"
                >
                  {Object.values(config.scenarios).map((sc) => (
                    <option key={sc.scenario_id} value={sc.scenario_id} className="bg-[#0b111b]">
                      {sc.title}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  disabled={busyLabel !== null}
                  onClick={() => setConfirmResetOpen(true)}
                  className="inline-flex items-center gap-1 rounded-[3px] bg-[#cfa048] px-2.5 py-1 text-[11px] font-semibold text-[#070b12] transition hover:bg-[#deb35d] disabled:opacity-50"
                >
                  <RotateCcw className="h-3 w-3" aria-hidden="true" />
                  Reset
                </button>
              </div>
            </section>

            {/* Road, Weather & Traffic */}
            <section className="space-y-2 p-3">
              <h3 className="ops-section-label flex items-center gap-1.5 text-slate-200">
                <CloudRain className="h-3 w-3 text-[#569cd6]" aria-hidden="true" />
                Road, Weather &amp; Traffic
              </h3>
              <div className="grid grid-cols-2 gap-1.5">
                <button
                  type="button"
                  data-testid="toggle-kurla-flood"
                  disabled={busyLabel !== null}
                  onClick={() =>
                    void run('Toggle Kurla Flood', () =>
                      onDispatchSimEvent(
                        'TOGGLE_FLOOD',
                        { polygon_id: 'flood_kurla_segment', active: !kurlaOn },
                        `${kurlaOn ? 'Clear' : 'Enable'} Kurla flood segment`,
                      ),
                    )
                  }
                  className={`rounded-[3px] border px-2 py-1.5 text-left transition disabled:opacity-50 ${
                    kurlaOn
                      ? 'border-[#df5e67]/55 bg-[#261419] text-rose-100'
                      : 'border-[#2c3c56] bg-[#080d16] text-slate-200 hover:border-[#569cd6]/50'
                  }`}
                >
                  <span className="block text-[11px] font-semibold">
                    {kurlaOn ? '■ ' : '○ '}Kurla Flood
                  </span>
                  <span className="font-mono text-[9px] text-slate-400">
                    {kurlaOn ? 'ACTIVE (H2 +4m detour)' : 'Clear'}
                  </span>
                </button>

                <button
                  type="button"
                  data-testid="toggle-hindmata-flood"
                  disabled={busyLabel !== null}
                  onClick={() =>
                    void run('Toggle Hindmata Flood', () =>
                      onDispatchSimEvent(
                        'TOGGLE_FLOOD',
                        { polygon_id: 'flood_hindmata_segment', active: !hindmataOn },
                        `${hindmataOn ? 'Clear' : 'Enable'} Hindmata flood segment`,
                      ),
                    )
                  }
                  className={`rounded-[3px] border px-2 py-1.5 text-left transition disabled:opacity-50 ${
                    hindmataOn
                      ? 'border-[#df5e67]/55 bg-[#261419] text-rose-100'
                      : 'border-[#2c3c56] bg-[#080d16] text-slate-200 hover:border-[#569cd6]/50'
                  }`}
                >
                  <span className="block text-[11px] font-semibold">
                    {hindmataOn ? '■ ' : '○ '}Hindmata Flood
                  </span>
                  <span className="font-mono text-[9px] text-slate-400">
                    {hindmataOn ? 'ACTIVE (H4 +5m detour)' : 'Clear'}
                  </span>
                </button>
              </div>

              <div className="grid grid-cols-3 divide-x divide-[#1e2a3d] border border-[#2c3c56] bg-[#080d16]">
                {(['normal', 'peak', 'heavy'] as TrafficScenario[]).map((t) => {
                  const active = (simState?.traffic_scenario ?? 'normal') === t;
                  return (
                    <button
                      key={t}
                      type="button"
                      data-testid={`traffic-${t}`}
                      disabled={busyLabel !== null}
                      onClick={() =>
                        void run(`Traffic ${t}`, () =>
                          onDispatchSimEvent(
                            'SET_TRAFFIC',
                            { traffic_scenario: t },
                            `Set traffic to ${t}`,
                          ),
                        )
                      }
                      className={`py-1 font-mono text-[10px] font-semibold uppercase transition disabled:opacity-50 ${
                        active
                          ? 'bg-[#cfa048]/18 text-[#e8c373]'
                          : 'text-slate-400 hover:bg-[#101724] hover:text-white'
                      }`}
                    >
                      {t}
                    </button>
                  );
                })}
              </div>
            </section>

            {/* Hospital Conditions */}
            <section className="space-y-2 p-3">
              <h3 className="ops-section-label flex items-center gap-1.5 text-slate-200">
                <ServerOff className="h-3 w-3 text-[#d99b38]" aria-hidden="true" />
                Hospital Conditions
              </h3>
              <div className="grid grid-cols-2 gap-1.5">
                <button
                  type="button"
                  data-testid="toggle-h1-ct"
                  disabled={busyLabel !== null}
                  onClick={() =>
                    void run('Toggle H1 CT', () =>
                      onDispatchSimEvent(
                        'SET_RESOURCE',
                        { hospital_id: 'H1', resource_id: 'ct_scanner', value: h1CtDown ? 1 : 0 },
                        `Set H1 CT ${h1CtDown ? 'available (1)' : 'unavailable (0)'}`,
                        h1CtRes?.observed_at,
                      ),
                    )
                  }
                  className={`rounded-[3px] border px-2 py-1.5 text-[10.5px] font-semibold transition disabled:opacity-50 ${
                    h1CtDown
                      ? 'border-[#df5e67]/55 bg-[#261419] text-rose-100'
                      : 'border-[#2c3c56] bg-[#080d16] text-slate-200 hover:border-[#df5e67]/50'
                  }`}
                >
                  {h1CtDown ? 'Restore H1 CT (1)' : 'Set H1 CT Unavail.'}
                </button>

                <button
                  type="button"
                  data-testid="trigger-h1-timeout"
                  disabled={busyLabel !== null || !detail}
                  onClick={() => {
                    if (!detail) return;
                    void run('Trigger H1 Timeout', () =>
                      onDispatchSimEvent(
                        'TRIGGER_NO_RESPONSE',
                        { incident_id: detail.incident.incident_id, hospital_id: 'H1' },
                        `Trigger H1 confirmation timeout on ${detail.incident.incident_id}`,
                      ),
                    );
                  }}
                  title={!detail ? 'Create an incident first' : undefined}
                  className="rounded-[3px] border border-[#d99b38]/45 bg-[#d99b38]/10 px-2 py-1.5 text-[10.5px] font-semibold text-[#f0b95a] transition hover:bg-[#d99b38]/20 disabled:opacity-40"
                >
                  H1 Confirm Timeout
                </button>
              </div>

              <div className="flex items-center gap-1.5">
                <select
                  aria-label="Hospital for diversion"
                  value={divertHospitalId}
                  onChange={(e) => setDivertHospitalId(e.target.value)}
                  className="ops-control px-2 py-1 font-mono text-[11px]"
                >
                  {hospitals.map((h) => (
                    <option key={h.hospital_id} value={h.hospital_id} className="bg-[#0b111b]">
                      {h.hospital_id}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  data-testid="toggle-diversion-btn"
                  disabled={busyLabel !== null}
                  onClick={() => setConfirmDivertActive(!divertActiveNow)}
                  className={`flex flex-1 items-center justify-center gap-1.5 rounded-[3px] px-2.5 py-1 text-[10.5px] font-semibold transition disabled:opacity-50 ${
                    divertActiveNow
                      ? 'bg-[#2a936b] text-white hover:bg-[#34b887]'
                      : 'bg-[#c94a54] text-white hover:bg-[#d85963]'
                  }`}
                >
                  <Ban className="h-3 w-3" aria-hidden="true" />
                  {divertActiveNow
                    ? `Clear ${divertHospitalId} Diversion`
                    : `Activate ${divertHospitalId} Diversion`}
                </button>
              </div>
            </section>

            {/* Time & Telemetry Lag Controls */}
            <section className="space-y-2 p-3">
              <h3 className="ops-section-label flex items-center gap-1.5 text-slate-200">
                <Clock className="h-3 w-3 text-[#cfa048]" aria-hidden="true" />
                Time &amp; Reporting Lag
              </h3>
              <div className="grid grid-cols-4 gap-1">
                {[1, 4, 10, 15].map((mins) => (
                  <button
                    key={mins}
                    type="button"
                    disabled={busyLabel !== null}
                    onClick={() =>
                      void run(`Advance +${mins}m`, () =>
                        onDispatchSimEvent(
                          'ADVANCE_CLOCK',
                          { minutes: mins },
                          `Advance clock +${mins}m`,
                        ),
                      )
                    }
                    className="inline-flex items-center justify-center gap-0.5 rounded-[2px] border border-[#2c3c56] bg-[#080d16] py-1 font-mono text-[10px] font-semibold text-slate-200 transition hover:border-[#cfa048]/60 hover:text-[#e8c373] disabled:opacity-50"
                  >
                    <Timer className="h-2.5 w-2.5" aria-hidden="true" />+{mins}m
                  </button>
                ))}
              </div>
              <div className="grid grid-cols-4 divide-x divide-[#1e2a3d] border border-[#2c3c56] bg-[#080d16]">
                {[0, 5, 15, 35].map((d) => {
                  const active = (simState?.reporting_delay_minutes ?? 0) === d;
                  return (
                    <button
                      key={d}
                      type="button"
                      disabled={busyLabel !== null}
                      onClick={() =>
                        void run(`Delay ${d}m`, () =>
                          onDispatchSimEvent(
                            'SET_REPORTING_DELAY',
                            { minutes: d },
                            `Set reporting delay ${d}m`,
                          ),
                        )
                      }
                      className={`py-1 font-mono text-[9.5px] transition disabled:opacity-50 ${
                        active
                          ? 'bg-[#d99b38]/18 font-semibold text-[#f0b95a]'
                          : 'text-slate-400 hover:text-white'
                      }`}
                    >
                      Lag {d}m
                    </button>
                  );
                })}
              </div>
            </section>

            {/* Network & Offline Behaviour */}
            <section className="space-y-2 p-3">
              <h3 className="ops-section-label flex items-center gap-1.5 text-slate-200">
                <WifiOff className="h-3 w-3 text-[#d99b38]" aria-hidden="true" />
                Network &amp; Offline Behaviour
              </h3>
              <div className="grid grid-cols-2 gap-1.5">
                <button
                  type="button"
                  data-testid="toggle-offline-btn"
                  disabled={busyLabel !== null}
                  onClick={() =>
                    void run('Toggle Offline', () =>
                      onDispatchSimEvent(
                        'SET_OFFLINE',
                        { offline: !(simState?.offline_mode ?? false) },
                        `${simState?.offline_mode ? 'Disable' : 'Enable'} offline mode`,
                      ),
                    )
                  }
                  className={`inline-flex items-center justify-center gap-1.5 rounded-[3px] border px-2 py-1.5 text-[10.5px] font-semibold transition disabled:opacity-50 ${
                    simState?.offline_mode
                      ? 'border-[#d99b38]/55 bg-[#d99b38]/18 text-[#f0b95a]'
                      : 'border-[#2c3c56] bg-[#080d16] text-slate-200 hover:border-[#d99b38]/50'
                  }`}
                >
                  {simState?.offline_mode ? (
                    <Wifi className="h-3 w-3" aria-hidden="true" />
                  ) : (
                    <WifiOff className="h-3 w-3" aria-hidden="true" />
                  )}
                  {simState?.offline_mode ? 'Reconnect Online' : 'Toggle Offline'}
                </button>

                <button
                  type="button"
                  data-testid="sync-offline-btn"
                  disabled={busyLabel !== null || offlineQueue.length === 0}
                  onClick={() => void run('Sync Queue', onSyncOfflineQueue)}
                  className="inline-flex items-center justify-center gap-1.5 rounded-[3px] border border-[#569cd6]/45 bg-[#569cd6]/12 px-2 py-1.5 text-[10.5px] font-semibold text-[#86bff0] transition hover:bg-[#569cd6]/22 disabled:opacity-40"
                >
                  <Upload className="h-3 w-3" aria-hidden="true" />
                  Sync Queue ({offlineQueue.length})
                </button>
              </div>
            </section>

            {/* Additional Emergency Incidents */}
            <section className="space-y-2 p-3">
              <h3 className="ops-section-label flex items-center gap-1.5 text-slate-200">
                <PlusCircle className="h-3 w-3 text-[#34b887]" aria-hidden="true" />
                Simultaneous Emergency Load
              </h3>
              <div className="grid grid-cols-2 gap-1.5">
                <button
                  type="button"
                  data-testid="spawn-stroke-btn"
                  disabled={busyLabel !== null}
                  onClick={() =>
                    void run('Spawn Stroke #2', () =>
                      onDispatchSimEvent(
                        'SPAWN_SECOND_INCIDENT',
                        { pathway_id: 'STROKE' },
                        'Spawn simultaneous STROKE incident (CT queue)',
                      ),
                    )
                  }
                  className="rounded-[3px] border border-[#2c3c56] bg-[#080d16] px-2 py-1.5 text-[10.5px] font-medium text-slate-200 transition hover:border-[#cfa048]/60 hover:text-[#e8c373] disabled:opacity-50"
                >
                  +2nd STROKE (CT Q)
                </button>
                <button
                  type="button"
                  data-testid="spawn-cardiac-btn"
                  disabled={busyLabel !== null}
                  onClick={() =>
                    void run('Spawn Cardiac Arrest', () =>
                      onDispatchSimEvent(
                        'SPAWN_SECOND_INCIDENT',
                        {
                          pathway_id: 'CARDIAC_ARREST',
                          intake_flags: { critical_care_required: true },
                        },
                        'Spawn CARDIAC_ARREST + ICU (herding check)',
                      ),
                    )
                  }
                  className="rounded-[3px] border border-[#2c3c56] bg-[#080d16] px-2 py-1.5 text-[10.5px] font-medium text-slate-200 transition hover:border-[#cfa048]/60 hover:text-[#e8c373] disabled:opacity-50"
                >
                  +2nd ICU Case (Herd)
                </button>
              </div>
            </section>
          </div>

          {/* Right: Integrated Operational Map + Live Outcome Strip + Sync Log */}
          <div className="min-w-0 space-y-2.5">
            {rec ? (
              <OperationsMap
                recommendation={rec}
                hospitals={hospitals}
                originLocation={originLocation}
                selectedHospitalId={selectedMapHid ?? rec.plan_a?.hospital_id ?? null}
                trafficScenario={simState?.traffic_scenario ?? 'normal'}
                offlineMode={Boolean(simState?.offline_mode) || isUsingCache}
                heightClass="h-[clamp(285px,calc(100vh-355px),490px)]"
                onSelectHospital={setSelectedMapHid}
              />
            ) : (
              <EmptyState
                title="No active incident for route overlay"
                description="Create a stroke incident (or click '+ Start Stroke Demo' on the left) to inspect live routes, flood polygons, and hospital shifts."
                action={
                  <button
                    type="button"
                    onClick={() => void run('Seed Stroke Case', onEnsureStrokeIncident)}
                    className="inline-flex items-center gap-1.5 rounded-[3px] bg-[#cfa048] px-3 py-1.5 text-xs font-semibold text-[#070b12] hover:bg-[#deb35d]"
                  >
                    <RefreshCcw className="h-3.5 w-3.5" aria-hidden="true" />
                    Start Canonical Stroke Incident
                  </button>
                }
              />
            )}

            {/* Integrated Plan A/B/C Outcome Strip */}
            {rec && (
              <div className="grid grid-cols-1 divide-y divide-[#1e2a3d] border border-[#1e2a3d] bg-[#0b111b] md:grid-cols-3 md:divide-x md:divide-y-0">
                {[
                  { label: 'Plan A', c: rec.plan_a },
                  { label: 'Plan B', c: rec.plan_b },
                  { label: 'Plan C', c: rec.plan_c },
                ].map(({ label, c }) => (
                  <div
                    key={label}
                    className={`px-3 py-2 ${
                      label === 'Plan A' ? 'border-t-2 border-t-[#cfa048] bg-[#101827]' : ''
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
                        {label}{' '}
                        <strong className="ml-1 text-sm text-white">
                          {c?.hospital_id ?? 'NONE'}
                        </strong>
                      </span>
                      {c && (
                        <StatusBadge
                          state={c.stale_essential ? 'STALE' : 'VERIFIED'}
                          compact
                        />
                      )}
                    </div>
                    {c && (
                      <p className="mt-1 font-mono text-[10.5px] text-slate-300 tabular-nums">
                        ETA{' '}
                        {c.eta_interval
                          ? `${formatMinutes(c.eta_interval.low)}–${formatMinutes(c.eta_interval.high)}m`
                          : `${formatMinutes(c.eta_minutes)}m`}{' '}
                        &bull; RA-T2T{' '}
                        <strong className="text-[#e8c373]">
                          {formatMinutes(c.risk_adjusted_t2t_minutes)}m
                        </strong>
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}

            {rec && rec.manual_dispatcher_review_required && (
              <div
                role="alert"
                className="flex items-start gap-2 border-y border-l-2 border-[#1e2a3d] border-l-[#d99b38] bg-[#1e170c] px-3 py-1.5 text-[11.5px] text-amber-100"
              >
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#f0b95a]" aria-hidden="true" />
                <span>{rec.manual_review_reason}</span>
              </div>
            )}

            {/* Offline Queue & Conflict Ledger */}
            <section
              data-testid="offline-queue-panel"
              className="border border-[#1e2a3d] bg-[#0b111b] px-3 py-2"
            >
              <div className="flex items-center justify-between">
                <h3 className="ops-section-label text-slate-200">
                  Offline Event Queue &amp; Sync Log
                </h3>
                <span className="font-mono text-[10px] text-slate-400 tabular-nums">
                  {offlineQueue.length} queued
                </span>
              </div>

              {offlineQueue.length > 0 ? (
                <ul className="mt-1.5 max-h-20 divide-y divide-[#1a2437] overflow-y-auto text-[10.5px]">
                  {offlineQueue.map((item) => (
                    <li
                      key={item.event_id}
                      className="flex items-center justify-between py-1 text-amber-100"
                    >
                      <span>{item.label}</span>
                      <span className="font-mono text-[9.5px] text-slate-500">
                        {item.event_id.slice(0, 14)}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-1 text-[10.5px] text-slate-500">
                  Queue empty — enable Offline Mode to buffer operator events with UUIDs.
                </p>
              )}

              {lastSyncSummary && (
                <div
                  data-testid="sync-summary-banner"
                  className="mt-2 border-l-2 border-[#569cd6] bg-[#0f1726] px-2.5 py-1.5 text-[10.5px] text-slate-200"
                >
                  Last sync: <strong>{lastSyncSummary.applied} applied</strong>,{' '}
                  <strong>{lastSyncSummary.deduped} deduplicated</strong>,{' '}
                  <strong>{lastSyncSummary.conflicts.length} conflict(s)</strong>.
                  {lastSyncSummary.conflicts.map((c) => (
                    <p key={c.event_id} className="mt-0.5 font-mono text-[10px] text-[#f0838b]">
                      Conflict ({c.code}): {c.message}
                    </p>
                  ))}
                </div>
              )}
            </section>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={confirmResetOpen}
        title="Reset Simulation Scenario?"
        description={`Resets SQLite state, inbound ledger, active incidents, and simulation clock to '${scenarioId}'.`}
        confirmLabel="Confirm Reset"
        tone="danger"
        busy={busyLabel !== null}
        onCancel={() => setConfirmResetOpen(false)}
        onConfirm={() => {
          setConfirmResetOpen(false);
          void run('Reset Scenario', () => onResetScenario(scenarioId));
        }}
      />

      <ConfirmDialog
        open={confirmDivertActive !== null}
        title={
          confirmDivertActive
            ? `Activate Diversion at ${divertHospitalId}?`
            : `Clear Diversion at ${divertHospitalId}?`
        }
        description={`Updates ${divertHospitalId} diversion_active via the backend and immediately re-evaluates active incidents (promoting Plan B where applicable).`}
        confirmLabel={confirmDivertActive ? 'Activate Diversion' : 'Clear Diversion'}
        tone={confirmDivertActive ? 'danger' : 'gold'}
        busy={busyLabel !== null}
        onCancel={() => setConfirmDivertActive(null)}
        onConfirm={() => {
          const next = Boolean(confirmDivertActive);
          setConfirmDivertActive(null);
          void run('Diversion Toggle', () =>
            onDispatchSimEvent(
              'SET_DIVERSION',
              { hospital_id: divertHospitalId, active: next, reason: 'Operator simulation toggle' },
              `${next ? 'Activate' : 'Clear'} ${divertHospitalId} diversion`,
              divertHospital?.resources.find((r) => r.resource_id === 'diversion_active')
                ?.observed_at,
            ),
          );
        }}
      />
    </div>
  );
}
