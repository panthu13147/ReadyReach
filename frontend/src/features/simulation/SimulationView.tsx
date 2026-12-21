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

  const run = async (
    label: string,
    fn: () => Promise<void>,
  ) => {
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
    <div className="space-y-3" data-testid="simulation-control-view">
      {/* Top status strip */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#d4a64a]/35 bg-[#131c2e]/95 px-4 py-2">
        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <span className="font-semibold tracking-wider text-[#f0ca75] uppercase">
            Simulation Operator Console
          </span>
          <span className="rounded bg-[#090f1a] px-2 py-0.5 font-mono text-[10px] text-slate-300">
            Seed: {simState?.seed ?? '—'}
          </span>
          <span className="rounded bg-[#090f1a] px-2 py-0.5 font-mono text-[10px] text-slate-300">
            Delay: {simState?.reporting_delay_minutes ?? 0}m
          </span>
          <span className="rounded bg-[#090f1a] px-2 py-0.5 font-mono text-[10px] text-slate-300">
            Active Cases: {simState?.active_incidents_count ?? 0}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-0.5 rounded-lg border border-[#223047] bg-[#090f1a] p-0.5">
            <button
              type="button"
              onClick={() => setSubTab('controls')}
              className={`inline-flex items-center gap-1 rounded px-2 py-1 text-[10.5px] font-medium transition ${
                subTab === 'controls'
                  ? 'bg-[#172236] text-[#f0ca75]'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <SlidersHorizontal className="h-3 w-3" aria-hidden="true" />
              Controls &amp; Map
            </button>
            <button
              type="button"
              data-testid="sim-results-subtab"
              onClick={() => setSubTab('results')}
              className={`inline-flex items-center gap-1 rounded px-2 py-1 text-[10.5px] font-medium transition ${
                subTab === 'results'
                  ? 'bg-[#172236] text-[#f0ca75]'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <BarChart3 className="h-3 w-3" aria-hidden="true" />
              Evaluation Results
            </button>
          </div>
          {isUsingCache && (
            <span className="rounded border border-amber-500/45 bg-amber-500/15 px-2 py-0.5 font-mono text-[10px] font-semibold text-amber-200">
              CACHED DATA {cacheSavedAt ? `(${formatShortTime(cacheSavedAt)})` : ''}
            </span>
          )}
          <span
            className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-[10px] font-semibold ${
              simState?.offline_mode
                ? 'border-rose-500/45 bg-rose-500/15 text-rose-200'
                : 'border-emerald-500/35 bg-emerald-500/12 text-emerald-300'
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
      <>
      {/* Main 1366x768 side-by-side grid */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-[430px_minmax(0,1fr)]">
        {/* Left: All 12 backend-connected operator controls */}
        <div className="space-y-2.5">
          {/* 1. Scenario Reset */}
          <section className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3">
            <div className="mb-2 flex items-center justify-between">
              <h3 className="text-[11px] font-semibold tracking-wider text-white uppercase">
                1. Scenario Reset (Deterministic)
              </h3>
              {!detail && (
                <button
                  type="button"
                  disabled={busyLabel !== null}
                  onClick={() => void run('Seed Stroke Case', onEnsureStrokeIncident)}
                  className="rounded border border-[#d4a64a]/45 bg-[#d4a64a]/12 px-2 py-0.5 text-[10px] font-semibold text-[#f0ca75] hover:bg-[#d4a64a]/22 disabled:opacity-50"
                >
                  + Start Stroke Demo
                </button>
              )}
            </div>
            <div className="flex gap-2">
              <select
                aria-label="Scenario preset"
                value={scenarioId}
                onChange={(e) => setScenarioId(e.target.value)}
                className="flex-1 rounded-lg border border-[#2e405e] bg-[#090f1a] px-2 py-1.5 text-xs text-white"
              >
                {Object.values(config.scenarios).map((sc) => (
                  <option key={sc.scenario_id} value={sc.scenario_id}>
                    {sc.title}
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={busyLabel !== null}
                onClick={() => setConfirmResetOpen(true)}
                className="inline-flex items-center gap-1 rounded-lg bg-[#d4a64a] px-3 py-1.5 text-xs font-semibold text-[#090f1a] transition hover:bg-[#e3b960] disabled:opacity-50"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Reset
              </button>
            </div>
          </section>

          {/* 2–4. Monsoon Floods & Traffic */}
          <section className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3">
            <h3 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold tracking-wider text-white uppercase">
              <CloudRain className="h-3.5 w-3.5 text-sky-300" aria-hidden="true" />
              2–4. Flood Segments &amp; Traffic Regime
            </h3>
            <div className="grid grid-cols-2 gap-2">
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
                className={`rounded-lg border px-2.5 py-2 text-left text-[11px] font-semibold transition disabled:opacity-50 ${
                  kurlaOn
                    ? 'border-rose-500/55 bg-rose-600/25 text-rose-100'
                    : 'border-[#2e405e] bg-[#0b1322] text-slate-200 hover:border-sky-400/50'
                }`}
              >
                <span className="block">Kurla Flooding</span>
                <span className="font-mono text-[9.5px] font-normal opacity-80">
                  {kurlaOn ? 'ACTIVE (H2 +4m detour)' : 'Inactive — segment only'}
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
                className={`rounded-lg border px-2.5 py-2 text-left text-[11px] font-semibold transition disabled:opacity-50 ${
                  hindmataOn
                    ? 'border-rose-500/55 bg-rose-600/25 text-rose-100'
                    : 'border-[#2e405e] bg-[#0b1322] text-slate-200 hover:border-sky-400/50'
                }`}
              >
                <span className="block">Hindmata Flooding</span>
                <span className="font-mono text-[9.5px] font-normal opacity-80">
                  {hindmataOn ? 'ACTIVE (H4 +5m detour)' : 'Inactive — segment only'}
                </span>
              </button>
            </div>

            <div className="mt-2 grid grid-cols-3 gap-1.5">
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
                    className={`rounded-md border px-2 py-1.5 font-mono text-[10.5px] font-semibold uppercase transition disabled:opacity-50 ${
                      active
                        ? 'border-[#d4a64a] bg-[#d4a64a]/20 text-[#f0ca75]'
                        : 'border-[#2e405e] bg-[#0b1322] text-slate-300 hover:text-white'
                    }`}
                  >
                    {t}
                  </button>
                );
              })}
            </div>
          </section>

          {/* 5–7. Hospital Outages & Diversion */}
          <section className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3">
            <h3 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold tracking-wider text-white uppercase">
              <ServerOff className="h-3.5 w-3.5 text-amber-400" aria-hidden="true" />
              5–7. Outages, Timeout &amp; Diversion
            </h3>
            <div className="grid grid-cols-2 gap-2">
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
                className={`rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition disabled:opacity-50 ${
                  h1CtDown
                    ? 'border-rose-500/55 bg-rose-600/25 text-rose-100'
                    : 'border-[#2e405e] bg-[#0b1322] text-slate-200 hover:border-rose-400/50'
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
                className="rounded-lg border border-amber-500/45 bg-amber-500/12 px-2.5 py-1.5 text-[11px] font-semibold text-amber-200 transition hover:bg-amber-500/22 disabled:opacity-45"
              >
                H1 Confirm Timeout
              </button>
            </div>

            <div className="mt-2 flex items-center gap-2">
              <select
                aria-label="Hospital for diversion"
                value={divertHospitalId}
                onChange={(e) => setDivertHospitalId(e.target.value)}
                className="rounded-lg border border-[#2e405e] bg-[#090f1a] px-2.5 py-1.5 font-mono text-xs text-white"
              >
                {hospitals.map((h) => (
                  <option key={h.hospital_id} value={h.hospital_id}>
                    {h.hospital_id}
                  </option>
                ))}
              </select>
              <button
                type="button"
                data-testid="toggle-diversion-btn"
                disabled={busyLabel !== null}
                onClick={() => setConfirmDivertActive(!divertActiveNow)}
                className={`flex flex-1 items-center justify-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[11px] font-semibold transition disabled:opacity-50 ${
                  divertActiveNow
                    ? 'bg-emerald-600 text-white hover:bg-emerald-500'
                    : 'bg-rose-600 text-white hover:bg-rose-500'
                }`}
              >
                <Ban className="h-3.5 w-3.5" aria-hidden="true" />
                {divertActiveNow
                  ? `Clear ${divertHospitalId} Diversion`
                  : `Activate ${divertHospitalId} Diversion`}
              </button>
            </div>
          </section>

          {/* 8–9. Clock & Reporting Delay */}
          <section className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3">
            <h3 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold tracking-wider text-white uppercase">
              <Clock className="h-3.5 w-3.5 text-[#f0ca75]" aria-hidden="true" />
              8–9. Clock Advance &amp; Reporting Delay
            </h3>
            <div className="grid grid-cols-4 gap-1.5">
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
                  className="inline-flex items-center justify-center gap-1 rounded-md border border-[#2e405e] bg-[#0b1322] px-2 py-1.5 font-mono text-[10.5px] font-semibold text-slate-200 transition hover:border-[#d4a64a]/50 hover:text-[#f0ca75] disabled:opacity-50"
                >
                  <Timer className="h-3 w-3" aria-hidden="true" />+{mins}m
                </button>
              ))}
            </div>
            <div className="mt-2 grid grid-cols-4 gap-1.5">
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
                    className={`rounded-md border px-2 py-1 font-mono text-[10px] transition disabled:opacity-50 ${
                      active
                        ? 'border-amber-500/55 bg-amber-500/18 text-amber-200'
                        : 'border-[#223047] bg-[#090f1a] text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    Lag {d}m
                  </button>
                );
              })}
            </div>
          </section>

          {/* 10–12. Offline, Second Incident & Queue Sync */}
          <section className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3">
            <h3 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold tracking-wider text-white uppercase">
              <PlusCircle className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
              10–12. Offline Resilience &amp; Simultaneous Load
            </h3>
            <div className="grid grid-cols-2 gap-2">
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
                className={`inline-flex items-center justify-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition disabled:opacity-50 ${
                  simState?.offline_mode
                    ? 'border-amber-500/55 bg-amber-500/20 text-amber-200'
                    : 'border-[#2e405e] bg-[#0b1322] text-slate-200 hover:border-amber-400/50'
                }`}
              >
                {simState?.offline_mode ? (
                  <Wifi className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                {simState?.offline_mode ? 'Reconnect Online' : 'Toggle Offline'}
              </button>

              <button
                type="button"
                data-testid="sync-offline-btn"
                disabled={busyLabel !== null || offlineQueue.length === 0}
                onClick={() => void run('Sync Queue', onSyncOfflineQueue)}
                className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-sky-500/45 bg-sky-500/15 px-2.5 py-1.5 text-[11px] font-semibold text-sky-200 transition hover:bg-sky-500/25 disabled:opacity-45"
              >
                <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                Sync Queue ({offlineQueue.length})
              </button>
            </div>

            <div className="mt-2 grid grid-cols-2 gap-2">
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
                className="rounded-md border border-[#2e405e] bg-[#0b1322] px-2 py-1.5 text-[10.5px] font-medium text-slate-200 transition hover:border-[#d4a64a]/50 hover:text-[#f0ca75] disabled:opacity-50"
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
                className="rounded-md border border-[#2e405e] bg-[#0b1322] px-2 py-1.5 text-[10.5px] font-medium text-slate-200 transition hover:border-[#d4a64a]/50 hover:text-[#f0ca75] disabled:opacity-50"
              >
                +2nd ICU Case (Herd)
              </button>
            </div>
          </section>
        </div>

        {/* Right: Live Map + Compact Plan A/B/C + Offline Queue Report */}
        <div className="min-w-0 space-y-3">
          {rec ? (
            <OperationsMap
              recommendation={rec}
              hospitals={hospitals}
              originLocation={originLocation}
              selectedHospitalId={selectedMapHid ?? rec.plan_a?.hospital_id ?? null}
              trafficScenario={simState?.traffic_scenario ?? 'normal'}
              offlineMode={Boolean(simState?.offline_mode) || isUsingCache}
              heightClass="h-[360px]"
              onSelectHospital={setSelectedMapHid}
            />
          ) : (
            <EmptyState
              title="No active incident for route overlay"
              description="Create a stroke incident from Dispatcher Console (or click '+ Start Stroke Demo' on the left) to inspect live routes, flood polygons, and hospital shifts."
              action={
                <button
                  type="button"
                  onClick={() => void run('Seed Stroke Case', onEnsureStrokeIncident)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#d4a64a] px-3.5 py-1.5 text-xs font-semibold text-[#090f1a] hover:bg-[#e3b960]"
                >
                  <RefreshCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  Start Canonical Stroke Incident
                </button>
              }
            />
          )}

          {/* Compact live Plan A/B/C & Excluded summary */}
          {rec && (
            <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
              {[
                { label: 'Plan A', c: rec.plan_a },
                { label: 'Plan B', c: rec.plan_b },
                { label: 'Plan C', c: rec.plan_c },
              ].map(({ label, c }) => (
                <div
                  key={label}
                  className={`rounded-xl border bg-[#131c2e]/90 p-3 ${
                    label === 'Plan A' ? 'border-[#d4a64a]/60' : 'border-[#223047]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] font-bold tracking-wider text-slate-400 uppercase">
                      {label}:{' '}
                      <strong className="text-sm text-white">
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
                      <strong className="text-[#f0ca75]">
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
              className="flex items-start gap-2 rounded-lg border border-amber-500/50 bg-amber-950/45 px-3 py-2 text-xs text-amber-100"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" aria-hidden="true" />
              <span>{rec.manual_review_reason}</span>
            </div>
          )}

          {/* Offline Queue & Sync Report */}
          <section
            data-testid="offline-queue-panel"
            className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-[11px] font-semibold tracking-wider text-white uppercase">
                Offline Event Queue &amp; Sync Log
              </h3>
              <span className="font-mono text-[10px] text-slate-400 tabular-nums">
                {offlineQueue.length} queued
              </span>
            </div>

            {offlineQueue.length > 0 ? (
              <ul className="mt-2 max-h-24 space-y-1 overflow-y-auto text-[10.5px]">
                {offlineQueue.map((item) => (
                  <li
                    key={item.event_id}
                    className="flex items-center justify-between rounded border border-amber-500/35 bg-amber-950/25 px-2 py-1 text-amber-100"
                  >
                    <span>{item.label}</span>
                    <span className="font-mono text-[9.5px] opacity-75">{item.event_id.slice(0, 14)}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-1.5 text-[11px] text-slate-500">
                No queued offline events. Toggle Offline Mode above to buffer actions with UUIDs.
              </p>
            )}

            {lastSyncSummary && (
              <div
                data-testid="sync-summary-banner"
                className="mt-2 rounded-lg border border-sky-500/35 bg-sky-950/30 px-2.5 py-1.5 text-[10.5px] text-sky-100"
              >
                Last sync: <strong>{lastSyncSummary.applied} applied</strong>,{' '}
                <strong>{lastSyncSummary.deduped} deduplicated</strong>,{' '}
                <strong>{lastSyncSummary.conflicts.length} conflict(s)</strong>.
                {lastSyncSummary.conflicts.map((c) => (
                  <p key={c.event_id} className="mt-1 text-rose-200">
                    Conflict ({c.code}): {c.message}
                  </p>
                ))}
              </div>
            )}
          </section>
        </div>
      </div>
      </>
      )}

      {/* Confirm Reset */}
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

      {/* Confirm Diversion */}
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
              divertHospital?.resources.find((r) => r.resource_id === 'diversion_active')?.observed_at,
            ),
          );
        }}
      />
    </div>
  );
}
