import { useEffect, useState } from 'react';
import { Building2, ShieldCheck, X } from 'lucide-react';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { ErrorState, LoadingState } from '../../components/EmptyErrorState';
import { api } from '../../services/api';
import { humanizeKey } from '../../services/format';
import type {
  AppConfigResponse,
  ConfirmationRequestView,
  HospitalView,
  PreAlertActionStatus,
  SourceTier,
} from '../../types/api';
import { ConfirmationInbox } from './ConfirmationInbox';
import { HandoverCard } from './HandoverCard';
import { IncomingQueue } from './IncomingQueue';
import { ResourceEditor } from './ResourceEditor';

interface HospitalViewProps {
  config: AppConfigResponse;
  hospitalId: string;
  hospital: HospitalView | null;
  loading: boolean;
  error: string | null;
  simNow: string | null;
  onRetry: () => void;
  onStateMutated: () => Promise<void>;
}

export function HospitalConsoleView({
  config,
  hospitalId,
  hospital,
  loading,
  error,
  simNow,
  onRetry,
  onStateMutated,
}: HospitalViewProps) {
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [busyResourceId, setBusyResourceId] = useState<string | null>(null);
  const [busyConfId, setBusyConfId] = useState<string | null>(null);

  const [declineTargetId, setDeclineTargetId] = useState<string | null>(null);
  const [timeoutTargetId, setTimeoutTargetId] = useState<string | null>(null);
  const [diversionTarget, setDiversionTarget] = useState<boolean | null>(null);
  const [unavailConfTarget, setUnavailConfTarget] = useState<ConfirmationRequestView | null>(null);

  useEffect(() => {
    setActionError(null);
    setActionNotice(null);
    if (!hospital) return;
    const exists = hospital.incoming_prealerts.some((p) => p.incident_id === selectedIncidentId);
    if (!exists) {
      setSelectedIncidentId(hospital.incoming_prealerts[0]?.incident_id ?? null);
    }
  }, [hospitalId, hospital, selectedIncidentId]);

  if (loading && !hospital) {
    return <LoadingState label={`Loading scoped Hospital ${hospitalId} view...`} />;
  }
  if (error && !hospital) {
    return (
      <ErrorState title={`Could not load Hospital ${hospitalId}`} message={error} onRetry={onRetry} />
    );
  }
  if (!hospital) {
    return <LoadingState label="Select a hospital role to inspect incoming queue..." />;
  }

  const activePrealert =
    hospital.incoming_prealerts.find((p) => p.incident_id === selectedIncidentId) ?? null;
  const pathwayId = String(activePrealert?.handover_card?.pathway_id ?? 'STROKE');
  const basePrep =
    hospital.prep_minutes_by_pathway[pathwayId] ??
    config.pathways[pathwayId]?.prep_minutes_default ??
    10;
  const isDiverting =
    hospital.resources.find((r) => r.resource_id === 'diversion_active')?.value === true;
  const pendingConfCount = hospital.pending_confirmations.filter((c) => c.status === 'PENDING').length;

  const handlePreAlertRespond = async (
    incidentId: string,
    status: PreAlertActionStatus,
    confirmedRemaining?: number | null,
    note?: string,
  ) => {
    setBusyAction(status);
    setActionError(null);
    setActionNotice(null);
    try {
      const res = await api.respondToIncidentPreAlert(incidentId, {
        hospital_id: hospital.hospital_id,
        status,
        confirmed_remaining_minutes: confirmedRemaining ?? undefined,
        note,
        actor_role: `HOSPITAL_${hospital.hospital_id}`,
      });
      const promo = res.promoted_plan_change;
      setActionNotice(
        `${hospital.hospital_id} marked ${incidentId} as ${status}.${
          promo?.promoted_from_plan_b
            ? ` Plan B (${promo.new_plan_a}) promoted to Plan A with handover card preserved.`
            : ''
        } ${res.notice}`,
      );
      await onStateMutated();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to update case status.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleSaveResource = async (
    resourceId: string,
    value: boolean | number,
    sourceTier: SourceTier,
  ) => {
    setBusyResourceId(resourceId);
    setActionError(null);
    setActionNotice(null);
    try {
      const res = await api.updateHospitalResource(hospital.hospital_id, resourceId, {
        value,
        source_tier: sourceTier,
        source: 'SIMULATED_HOSPITAL_PORTAL',
      });
      setActionNotice(
        `Updated ${humanizeKey(resourceId)} = ${String(value)} (${res.resource.freshness_state}). Re-evaluated ${res.reevaluated_incidents.length} active incident(s).`,
      );
      await onStateMutated();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to update resource.');
    } finally {
      setBusyResourceId(null);
    }
  };

  const handleConfirmDiversion = async (reason: string) => {
    if (diversionTarget === null) return;
    setBusyResourceId('diversion_active');
    setActionError(null);
    setActionNotice(null);
    try {
      const res = await api.setHospitalDiversion(
        hospital.hospital_id,
        diversionTarget,
        reason || undefined,
      );
      setDiversionTarget(null);
      setActionNotice(
        `${hospital.hospital_id} diversion set to ${res.diversion_active ? 'ACTIVE' : 'CLEARED'}. ${
          res.promoted_incidents.length > 0
            ? `${res.promoted_incidents.length} incident(s) re-ranked / backup promoted.`
            : 'Active incidents re-evaluated.'
        }`,
      );
      await onStateMutated();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to toggle diversion.');
    } finally {
      setBusyResourceId(null);
    }
  };

  const handleConfirmation = async (
    req: ConfirmationRequestView,
    outcome: 'CONFIRM_AVAILABLE' | 'REPORT_UNAVAILABLE' | 'NO_RESPONSE_TIMEOUT',
    note?: string,
  ) => {
    setBusyConfId(req.request_id);
    setActionError(null);
    setActionNotice(null);
    try {
      const res = await api.respondToConfirmation(hospital.hospital_id, req.request_id, {
        outcome,
        note,
        source_tier: 'TIER_2',
        source: 'SIMULATED_HOSPITAL_PORTAL',
      });
      setActionNotice(
        outcome === 'CONFIRM_AVAILABLE'
          ? `Confirmed ${humanizeKey(req.resource_id)} available — observation timestamp refreshed.`
          : outcome === 'REPORT_UNAVAILABLE'
            ? `Reported ${humanizeKey(req.resource_id)} unavailable — ${res.reevaluated_incidents.length} incident(s) re-evaluated.`
            : 'No response recorded — stale status preserved. Manual phone confirmation required.',
      );
      await onStateMutated();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to respond to confirmation.');
    } finally {
      setBusyConfId(null);
    }
  };

  return (
    <div className="space-y-2.5" data-testid="hospital-console-view">
      {/* Facility Status Header Strip */}
      <div className="flex flex-wrap items-center justify-between gap-2 border border-[#1e2a3d] bg-[#0b111b] px-3 py-2">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-[#cfa048]" aria-hidden="true" />
            <div>
              <h2 className="text-[13px] font-semibold text-white">{hospital.display_name}</h2>
              <p className="text-[10.5px] text-slate-400">
                Emergency Department Coordination Desk &bull; Scoped to {hospital.hospital_id}
              </p>
            </div>
          </div>

          <div className="hidden h-6 w-px bg-[#1e2a3d] md:block" aria-hidden="true" />

          <div className="flex flex-wrap items-center gap-3 font-mono text-[10px] tabular-nums">
            <span className={isDiverting ? 'font-semibold text-[#f0838b]' : 'text-[#5cd6a6]'}>
              {isDiverting ? '■ DIVERTING' : '● OPEN'}
            </span>
            <span className="text-slate-400">
              Queue: <strong className="text-white">{hospital.incoming_prealerts.length}</strong>
            </span>
            <span className={pendingConfCount > 0 ? 'text-[#f0b95a]' : 'text-slate-400'}>
              Confirmations: <strong>{pendingConfCount} pending</strong>
            </span>
          </div>
        </div>

        <span className="inline-flex items-center gap-1.5 font-mono text-[10px] text-slate-400">
          <ShieldCheck className="h-3.5 w-3.5 text-[#cfa048]" aria-hidden="true" />
          Simulated Role Selector &bull; Not Real Authentication
        </span>
      </div>

      {error && <ErrorState title="Refresh warning" message={error} onRetry={onRetry} />}
      {actionError && (
        <ErrorState
          title="Hospital action failed"
          message={actionError}
          onRetry={() => setActionError(null)}
        />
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

      {/* Split ED Track Board */}
      <div className="grid grid-cols-1 gap-2.5 lg:grid-cols-[310px_minmax(0,1fr)] lg:items-start">
        {/* Left rail: Queue + Confirmation Inbox */}
        <aside className="flex flex-col divide-y divide-[#1e2a3d] border border-[#1e2a3d] bg-[#0b111b] lg:sticky lg:top-[58px]">
          <IncomingQueue
            hospitalId={hospital.hospital_id}
            prealerts={hospital.incoming_prealerts}
            selectedIncidentId={selectedIncidentId}
            onSelect={setSelectedIncidentId}
          />
          <ConfirmationInbox
            hospitalId={hospital.hospital_id}
            confirmations={hospital.pending_confirmations}
            busyId={busyConfId}
            onConfirmAvailable={(req) => void handleConfirmation(req, 'CONFIRM_AVAILABLE')}
            onRequestUnavailable={setUnavailConfTarget}
            onTimeout={(req) =>
              void handleConfirmation(req, 'NO_RESPONSE_TIMEOUT', 'No response within demo timeout')
            }
          />
        </aside>

        {/* Main clinical workspace: Handover sheet + Tabular Resource Ledger */}
        <div className="min-w-0 space-y-2.5">
          <HandoverCard
            prealert={activePrealert}
            basePrepMinutes={basePrep}
            simNow={simNow}
            busyAction={busyAction}
            onRespond={(incId, status, customPrep) =>
              void handlePreAlertRespond(incId, status, customPrep)
            }
            onRequestDecline={setDeclineTargetId}
            onRequestTimeout={setTimeoutTargetId}
          />

          <ResourceEditor
            config={config}
            hospital={hospital}
            busyResourceId={busyResourceId}
            onSaveResource={handleSaveResource}
            onRequestDiversionToggle={setDiversionTarget}
          />
        </div>
      </div>

      {/* Confirmation dialogs */}
      <ConfirmDialog
        open={declineTargetId !== null}
        title={`Decline Incoming Case ${declineTargetId ?? ''}?`}
        description={`${hospital.hospital_id} will be excluded for this incident and the Dispatcher Console will immediately promote Plan B to Plan A and regenerate backups.`}
        confirmLabel="Confirm Decline"
        tone="danger"
        requireReason
        reasonLabel="Decline reason (recorded in audit log)"
        reasonPlaceholder="e.g., Scanner down, team occupied, bay saturated..."
        busy={busyAction === 'DECLINED'}
        onCancel={() => setDeclineTargetId(null)}
        onConfirm={(reason) => {
          const target = declineTargetId;
          setDeclineTargetId(null);
          if (target) void handlePreAlertRespond(target, 'DECLINED', null, reason);
        }}
      />

      <ConfirmDialog
        open={timeoutTargetId !== null}
        title={`Simulate Timeout on ${timeoutTargetId ?? ''}?`}
        description="Preserves uncertainty (never assumes available), applies the configured readiness-risk penalty, and promotes the next verified backup if within tolerance."
        confirmLabel="Mark Timed Out"
        busy={busyAction === 'TIMED_OUT'}
        onCancel={() => setTimeoutTargetId(null)}
        onConfirm={() => {
          const target = timeoutTargetId;
          setTimeoutTargetId(null);
          if (target) {
            void handlePreAlertRespond(
              target,
              'TIMED_OUT',
              null,
              'Simulated response timeout — unverified',
            );
          }
        }}
      />

      <ConfirmDialog
        open={diversionTarget !== null}
        title={
          diversionTarget
            ? `Activate Diversion at ${hospital.hospital_id}?`
            : `Clear Diversion at ${hospital.hospital_id}?`
        }
        description={
          diversionTarget
            ? `Active incidents assigned to ${hospital.hospital_id} will be re-evaluated immediately and Plan B promoted where eligible.`
            : `${hospital.hospital_id} will return to eligible candidate status for active incidents.`
        }
        confirmLabel={diversionTarget ? 'Activate Diversion' : 'Clear Diversion'}
        tone={diversionTarget ? 'danger' : 'gold'}
        busy={busyResourceId === 'diversion_active'}
        onCancel={() => setDiversionTarget(null)}
        onConfirm={(reason) => void handleConfirmDiversion(reason)}
      />

      <ConfirmDialog
        open={unavailConfTarget !== null}
        title={`Report ${unavailConfTarget ? humanizeKey(unavailConfTarget.resource_id) : ''} Unavailable?`}
        description={`Writes a fresh unavailable observation for ${hospital.hospital_id}, which hard-excludes this facility for pathways requiring this resource until restored.`}
        confirmLabel="Report Unavailable"
        tone="danger"
        busy={busyConfId !== null}
        onCancel={() => setUnavailConfTarget(null)}
        onConfirm={() => {
          const target = unavailConfTarget;
          setUnavailConfTarget(null);
          if (target) void handleConfirmation(target, 'REPORT_UNAVAILABLE');
        }}
      />
    </div>
  );
}
