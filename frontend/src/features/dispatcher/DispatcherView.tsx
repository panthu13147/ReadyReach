import { useState } from 'react';
import { ArrowRight, Plus, RefreshCw, X } from 'lucide-react';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { EmptyState, ErrorState, LoadingState } from '../../components/EmptyErrorState';
import { OperationsMap } from '../../components/map/OperationsMap';
import { api } from '../../services/api';
import { formatMinutes } from '../../services/format';
import type {
  AppConfigResponse,
  CreateIncidentPayload,
  HospitalView,
  IncidentDetailResponse,
  IncidentSummaryView,
  TrafficScenario,
} from '../../types/api';
import { EventTimeline } from './EventTimeline';
import { ExcludedPanel } from './ExcludedPanel';
import { IncidentForm } from './IncidentForm';
import { RecommendationCards } from './RecommendationCards';
import { RecommendationDetailsPanel } from './RecommendationDetailsPanel';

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

const SEVERITY_STYLE: Record<string, string> = {
  CRITICAL: 'border-[#df5e67]/50 bg-[#df5e67]/12 text-[#f0838b]',
  HIGH: 'border-[#d99b38]/45 bg-[#d99b38]/12 text-[#f0b95a]',
  MODERATE: 'border-[#569cd6]/40 bg-[#569cd6]/10 text-[#86bff0]',
};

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
  const [intakeDrawerOpen, setIntakeDrawerOpen] = useState(false);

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
      setIntakeDrawerOpen(false);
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

  // Empty / onboarding mode keeps the YAML-driven IncidentForm immediately visible.
  if (!detail && !loadingDetail) {
    return (
      <div className="space-y-2.5">
        {error && <ErrorState title="Could not load incident data" message={error} onRetry={onRetry} />}
        {actionError && (
          <ErrorState title="Action failed" message={actionError} onRetry={() => setActionError(null)} />
        )}
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-[340px_minmax(0,1fr)]">
          <aside className="border border-[#1e2a3d] bg-[#0b111b]">
            <IncidentForm
              config={config}
              incidents={incidents}
              selectedIncidentId={null}
              submitting={submitting}
              onSelectIncident={(id) => {
                setSelectedCandidateId(null);
                onSelectIncident(id);
              }}
              onCreateIncident={handleCreateIncident}
            />
          </aside>
          <EmptyState
            title="No active incident selected"
            description="Create a synthetic emergency using the form on the left to evaluate fictional hospitals H1–H4 via the ReadyReach matching engine."
          />
        </div>
      </div>
    );
  }

  const destId = detail?.incident.selected_destination_id ?? rec?.plan_a?.hospital_id ?? 'NONE';
  const planAEta = rec?.plan_a?.eta_interval
    ? `${formatMinutes(rec.plan_a.eta_interval.low)}–${formatMinutes(rec.plan_a.eta_interval.high)}m`
    : rec?.plan_a
      ? `${formatMinutes(rec.plan_a.eta_minutes)}m`
      : '—';

  return (
    <div className="space-y-2">
      {error && <ErrorState title="Could not load incident data" message={error} onRetry={onRetry} />}
      {actionError && (
        <ErrorState title="Action failed" message={actionError} onRetry={() => setActionError(null)} />
      )}
      {actionNotice && (
        <div
          role="status"
          className="flex items-center justify-between gap-2 border-y border-l-2 border-[#1e2a3d] border-l-[#34b887] bg-[#0f1c19] px-3 py-1.5 text-[11.5px] text-emerald-100"
        >
          <span>{actionNotice}</span>
          <button
            type="button"
            onClick={() => setActionNotice(null)}
            className="text-slate-400 hover:text-white"
            aria-label="Dismiss notice"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {loadingDetail || !detail || !rec ? (
        <LoadingState label="Running matching engine on backend..." />
      ) : (
        <>
          {/* Active Incident Command Strip — immediate situation awareness */}
          <div className="flex flex-wrap items-center justify-between gap-2 border border-[#1e2a3d] bg-[#0b111b] px-3 py-1.5">
            <div className="flex flex-wrap items-center gap-2.5">
              {/* Fast incident switcher */}
              <select
                aria-label="Active incident selector"
                value={detail.incident.incident_id}
                onChange={(e) => {
                  setSelectedCandidateId(null);
                  onSelectIncident(e.target.value);
                }}
                className="ops-control px-2 py-1 font-mono text-xs font-bold text-white"
              >
                {incidents.map((inc) => (
                  <option key={inc.incident_id} value={inc.incident_id} className="bg-[#0b111b]">
                    {inc.incident_id} &bull; {inc.pathway_id}
                  </option>
                ))}
              </select>

              <span className="rounded-[2px] border border-[#cfa048]/45 bg-[#cfa048]/10 px-1.5 py-[2px] font-mono text-[10px] font-semibold text-[#e8c373]">
                {detail.incident.pathway_id}
              </span>
              <span
                className={`rounded-[2px] border px-1.5 py-[2px] font-mono text-[9.5px] font-semibold uppercase ${
                  SEVERITY_STYLE[detail.incident.severity] ??
                  'border-[#2c3c56] bg-[#151e2e] text-slate-200'
                }`}
              >
                {detail.incident.severity}
              </span>

              <div className="hidden h-4 w-px bg-[#1e2a3d] md:block" aria-hidden="true" />

              {/* Origin -> Destination vector */}
              <div className="flex items-center gap-1.5 text-[11.5px] text-slate-300">
                <span className="max-w-[200px] truncate text-slate-300">
                  {(
                    config.demo_origins[detail.incident.origin_id]?.label ??
                    detail.incident.origin_id
                  ).replace(' (SIMULATED pin)', '')}
                </span>
                <ArrowRight className="h-3 w-3 shrink-0 text-[#cfa048]" aria-hidden="true" />
                <span className="font-mono font-bold text-white">
                  {destId}
                  {detail.incident.selected_destination_id && (
                    <span className="ml-1 text-[9.5px] font-semibold text-[#e8c373]">(OVR)</span>
                  )}
                </span>
                <span className="ml-1 font-mono text-[11px] text-[#e8c373] tabular-nums">
                  ETA {planAEta}
                </span>
                {rec.plan_a && (
                  <span className="hidden font-mono text-[10.5px] text-slate-400 tabular-nums lg:inline">
                    &bull; RA-T2T {formatMinutes(rec.plan_a.risk_adjusted_t2t_minutes)}m
                  </span>
                )}
              </div>
            </div>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={reevalBusy}
                onClick={handleReevaluate}
                className="inline-flex items-center gap-1 rounded-[3px] border border-[#2c3c56] bg-[#101724] px-2.5 py-1 text-[11px] font-medium text-slate-200 transition hover:border-[#cfa048]/60 hover:text-[#e8c373] disabled:opacity-50"
              >
                <RefreshCw
                  className={`h-3 w-3 ${reevalBusy ? 'animate-spin' : ''}`}
                  aria-hidden="true"
                />
                Re-evaluate
              </button>
              <button
                type="button"
                onClick={() => setIntakeDrawerOpen(true)}
                className="inline-flex items-center gap-1 rounded-[3px] bg-[#cfa048] px-2.5 py-1 text-[11px] font-semibold text-[#070b12] transition hover:bg-[#deb35d]"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                New Incident
              </button>
            </div>
          </div>

          {/* Primary Command Grid: Map-centered workspace + Right operational rail */}
          <div className="grid grid-cols-1 gap-2.5 lg:grid-cols-[minmax(0,1fr)_370px] xl:grid-cols-[minmax(0,1fr)_400px]">
            {/* Center operational stage */}
            <div className="min-w-0 space-y-2.5">
              <OperationsMap
                recommendation={rec}
                hospitals={hospitals}
                originLocation={originLocation}
                selectedHospitalId={activeCandidate?.hospital_id ?? null}
                trafficScenario={trafficScenario}
                offlineMode={offlineMode}
                heightClass="h-[clamp(270px,calc(100vh-445px),460px)]"
                onSelectHospital={setSelectedCandidateId}
              />

              <RecommendationCards
                recommendation={rec}
                selectedHospitalId={activeCandidate?.hospital_id ?? null}
                overriddenHospitalId={detail.incident.selected_destination_id}
                busyPreAlertHospitalId={busyPreAlertHid}
                onSelectCandidate={setSelectedCandidateId}
                onSendPreAlert={handleSendPreAlert}
                onRequestOverride={setOverrideTargetHid}
              />

              <ExcludedPanel excluded={rec.excluded} />
            </div>

            {/* Right Inspector Rail: Decision Score Breakdown + Audit Timeline */}
            <aside className="flex min-w-0 flex-col border border-[#1e2a3d] bg-[#0b111b] lg:max-h-[calc(100vh-146px)] lg:overflow-y-auto">
              <RecommendationDetailsPanel
                candidate={activeCandidate}
                riskNotice={rec.risk_notice}
              />
              <div className="border-t border-[#1e2a3d]">
                <EventTimeline events={detail.timeline} overrides={detail.overrides} />
              </div>
            </aside>
          </div>
        </>
      )}

      {/* Slide-over Incident Intake Drawer (keeps command view uncluttered!) */}
      {intakeDrawerOpen && (
        <div
          className="fixed inset-0 z-40 flex justify-end bg-[#04070c]/75"
          role="dialog"
          aria-modal="true"
          aria-label="Create new synthetic incident"
        >
          <div className="flex h-full w-full max-w-[390px] flex-col border-l border-[#2c3c56] bg-[#0b111b]">
            <div className="flex items-center justify-between border-b border-[#1e2a3d] px-4 py-2.5">
              <span className="font-mono text-[11px] font-semibold tracking-[0.07em] text-[#e8c373] uppercase">
                New Emergency Intake
              </span>
              <button
                type="button"
                onClick={() => setIntakeDrawerOpen(false)}
                className="rounded-[2px] p-1 text-slate-400 hover:bg-[#1a2437] hover:text-white"
                aria-label="Close intake drawer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto">
              <IncidentForm
                config={config}
                incidents={incidents}
                selectedIncidentId={detail?.incident.incident_id ?? null}
                submitting={submitting}
                onSelectIncident={(id) => {
                  setSelectedCandidateId(null);
                  setIntakeDrawerOpen(false);
                  onSelectIncident(id);
                }}
                onCreateIncident={handleCreateIncident}
              />
            </div>
          </div>
        </div>
      )}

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
        <p className="border-y border-l-2 border-[#1e2a3d] border-l-[#d99b38] bg-[#1a150b] px-3 py-2 text-[11px] text-amber-100">
          Reminder: Readiness scores are advisory heuristics only. Never assume unverified essential
          resources are available.
        </p>
      </ConfirmDialog>
    </div>
  );
}
