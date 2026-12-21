import { useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { EmptyState, ErrorState, LoadingState } from '../../components/EmptyErrorState';
import { api } from '../../services/api';
import type {
  AppConfigResponse,
  CreateIncidentPayload,
  HospitalView,
  IncidentDetailResponse,
  IncidentSummaryView,
} from '../../types/api';
import { EventTimeline } from './EventTimeline';
import { ExcludedPanel } from './ExcludedPanel';
import { IncidentForm } from './IncidentForm';
import { RecommendationCards } from './RecommendationCards';
import { RecommendationDetailsPanel } from './RecommendationDetailsPanel';
import { OperationsMap } from '../../components/map/OperationsMap';
import type { TrafficScenario } from '../../types/api';

interface DispatcherViewProps {
  config: AppConfigResponse;
  hospitals: HospitalView[];
  incidents: IncidentSummaryView[];
  detail: IncidentDetailResponse | null;
  loadingDetail: boolean;
  error: string | null;
  trafficScenario?: TrafficScenario;
  offlineMode?: boolean;
  onRetry: () => void;
  onSelectIncident: (incidentId: string) => void;
  onIncidentCreated: (detail: IncidentDetailResponse) => Promise<void>;
  onRefreshAll: () => Promise<void>;
}

export function DispatcherView({
  config,
  hospitals,
  incidents,
  detail,
  loadingDetail,
  error,
  trafficScenario = 'normal',
  offlineMode = false,
  onRetry,
  onSelectIncident,
  onIncidentCreated,
  onRefreshAll,
}: DispatcherViewProps) {
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const [selectedCandidateId, setSelectedCandidateId] = useState<string | null>(null);
  const [busyPreAlertHid, setBusyPreAlertHid] = useState<string | null>(null);
  const [overrideTargetHid, setOverrideTargetHid] = useState<string | null>(null);
  const [overrideBusy, setOverrideBusy] = useState(false);
  const [reevalBusy, setReevalBusy] = useState(false);

  const rec = detail?.recommendation ?? null;
  const activeCandidate =
    rec?.ranked_candidates.find((c) => c.hospital_id === selectedCandidateId) ??
    rec?.plan_a ??
    rec?.ranked_candidates[0] ??
    null;

  const originLocation = detail
    ? (config.demo_origins[detail.incident.origin_id] ?? null)
    : null;

  const handleCreateIncident = async (payload: CreateIncidentPayload) => {
    setSubmitting(true);
    setActionError(null);
    setActionNotice(null);
    try {
      const created = await api.createIncident(payload);
      const full = await api.getIncident(created.incident.incident_id);
      setSelectedCandidateId(full.recommendation.plan_a?.hospital_id ?? null);
      await onIncidentCreated(full);
      setActionNotice(
        `Created ${created.incident.incident_id} — Plan A: ${
          full.recommendation.plan_a?.hospital_id ?? 'NONE'
        } (SIMULATED).`,
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleSendPreAlert = async (hospitalId: string) => {
    if (!detail) return;
    setBusyPreAlertHid(hospitalId);
    setActionError(null);
    setActionNotice(null);
    try {
      const res = await api.sendPreAlert(detail.incident.incident_id, hospitalId, true);
      const pings = res.confirmation_requests.length;
      setActionNotice(
        `Pre-alert sent to ${hospitalId}${
          pings > 0 ? ` with ${pings} stale-resource confirmation ping(s)` : ''
        }. ${res.notice}`,
      );
      await onRefreshAll();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to send pre-alert.');
    } finally {
      setBusyPreAlertHid(null);
    }
  };

  const handleConfirmOverride = async (reason: string) => {
    if (!detail || !overrideTargetHid) return;
    setOverrideBusy(true);
    setActionError(null);
    setActionNotice(null);
    try {
      const res = await api.overrideIncident(detail.incident.incident_id, {
        target_hospital_id: overrideTargetHid,
        reason,
        operator_role: 'DISPATCHER',
      });
      setOverrideTargetHid(null);
      setActionNotice(
        `Logged manual override to ${res.selected_destination_id} (engine Plan A remains ${
          res.engine_plan_a_id ?? 'NONE'
        }).`,
      );
      await onRefreshAll();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to record override.');
    } finally {
      setOverrideBusy(false);
    }
  };

  const handleReevaluate = async () => {
    if (!detail) return;
    setReevalBusy(true);
    setActionError(null);
    try {
      await api.reevaluateIncident(detail.incident.incident_id, 'Manual dispatcher re-evaluation');
      await onRefreshAll();
      setActionNotice(`Re-evaluated ${detail.incident.incident_id} against latest backend state.`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to re-evaluate incident.');
    } finally {
      setReevalBusy(false);
    }
  };

  return (
    <div className="space-y-3">
      {error && <ErrorState title="Could not load incident data" message={error} onRetry={onRetry} />}
      {actionError && (
        <ErrorState title="Action failed" message={actionError} onRetry={() => setActionError(null)} />
      )}
      {actionNotice && (
        <div
          role="status"
          className="rounded-lg border border-emerald-500/35 bg-emerald-950/35 px-3.5 py-2 text-xs text-emerald-100"
        >
          {actionNotice}
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-[295px_minmax(0,1fr)] 2xl:grid-cols-[310px_minmax(0,1fr)_340px]">
        {/* Left rail: incident form + active incidents */}
        <aside>
          <IncidentForm
            config={config}
            incidents={incidents}
            selectedIncidentId={detail?.incident.incident_id ?? null}
            submitting={submitting}
            onSelectIncident={(id) => {
              setSelectedCandidateId(null);
              onSelectIncident(id);
            }}
            onCreateIncident={handleCreateIncident}
          />
        </aside>

        {/* Center column: Plan A/B/C + Route Preview + Excluded */}
        <div className="min-w-0 space-y-3">
          {loadingDetail ? (
            <LoadingState label="Running matching engine on backend..." />
          ) : !detail || !rec ? (
            <EmptyState
              title="No active incident selected"
              description="Create a synthetic emergency using the form on the left to evaluate fictional hospitals H1–H4 via the ReadyReach matching engine."
            />
          ) : (
            <>
              {/* Active incident header bar */}
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#223047] bg-[#131c2e]/90 px-4 py-2.5">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="font-mono text-sm font-bold text-white">
                    {detail.incident.incident_id}
                  </span>
                  <span className="rounded border border-[#d4a64a]/40 bg-[#d4a64a]/12 px-2 py-0.5 font-mono text-[10px] font-semibold text-[#f0ca75]">
                    {detail.incident.pathway_id}
                  </span>
                  <span className="rounded border border-slate-600 bg-slate-800/70 px-2 py-0.5 text-[10px] font-medium text-slate-200">
                    {detail.incident.severity}
                  </span>
                  <span className="text-[11px] text-slate-400">
                    Origin:{' '}
                    <span className="text-slate-200">
                      {config.demo_origins[detail.incident.origin_id]?.label ??
                        detail.incident.origin_id}
                    </span>
                  </span>
                </div>
                <button
                  type="button"
                  disabled={reevalBusy}
                  onClick={handleReevaluate}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#2e405e] bg-[#0b1322] px-2.5 py-1 text-[11px] font-medium text-slate-200 transition hover:border-[#d4a64a]/50 hover:text-[#f0ca75] disabled:opacity-50"
                >
                  <RefreshCw className={`h-3 w-3 ${reevalBusy ? 'animate-spin' : ''}`} aria-hidden="true" />
                  Re-evaluate
                </button>
              </div>

              <RecommendationCards
                recommendation={rec}
                selectedHospitalId={activeCandidate?.hospital_id ?? null}
                overriddenHospitalId={detail.incident.selected_destination_id}
                busyPreAlertHospitalId={busyPreAlertHid}
                onSelectCandidate={setSelectedCandidateId}
                onSendPreAlert={handleSendPreAlert}
                onRequestOverride={setOverrideTargetHid}
              />

              <OperationsMap
                recommendation={rec}
                hospitals={hospitals}
                originLocation={originLocation}
                selectedHospitalId={activeCandidate?.hospital_id ?? null}
                trafficScenario={trafficScenario}
                offlineMode={offlineMode}
                heightClass="h-[290px]"
                onSelectHospital={setSelectedCandidateId}
              />

              <ExcludedPanel excluded={rec.excluded} />
            </>
          )}
        </div>

        {/* Right column: Score Breakdown + Timeline */}
        <aside className="min-w-0 space-y-3 lg:col-span-2 2xl:col-span-1">
          {detail && rec ? (
            <div className="grid grid-cols-1 gap-3 lg:grid-cols-2 2xl:grid-cols-1">
              <RecommendationDetailsPanel
                candidate={activeCandidate}
                riskNotice={rec.risk_notice}
              />
              <EventTimeline events={detail.timeline} overrides={detail.overrides} />
            </div>
          ) : (
            <section className="rounded-xl border border-[#223047] bg-[#131c2e]/70 p-4 text-xs text-slate-400">
              Score breakdown and audit timeline appear here once an incident is evaluated.
            </section>
          )}
        </aside>
      </div>

      {/* Logged manual override dialog */}
      <ConfirmDialog
        open={overrideTargetHid !== null}
        title={`Confirm Manual Override → ${overrideTargetHid ?? ''}`}
        description={`This records an auditable dispatcher override for ${detail?.incident.incident_id ?? ''}. Engine Plan A (${rec?.plan_a?.hospital_id ?? 'NONE'}) remains unchanged and visible for traceability.`}
        confirmLabel="Log Manual Override"
        requireReason
        reasonLabel="Override justification (required for audit log)"
        reasonPlaceholder="e.g., Crew radio confirmation, patient-specific transfer instruction..."
        busy={overrideBusy}
        onCancel={() => setOverrideTargetHid(null)}
        onConfirm={handleConfirmOverride}
      >
        <p className="rounded-lg border border-amber-500/35 bg-amber-950/35 px-3 py-2 text-[11px] text-amber-100">
          Reminder: Readiness scores are advisory heuristics only. Never assume unverified essential
          resources are available.
        </p>
      </ConfirmDialog>
    </div>
  );
}
