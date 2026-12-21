import { useEffect, useState } from 'react';
import { Building2, ShieldCheck } from 'lucide-react';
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
    return <ErrorState title={`Could not load Hospital ${hospitalId}`} message={error} onRetry={onRetry} />;
  }
  if (!hospital) {
    return <LoadingState label={`Select a hospital role to inspect incoming queue...`} />;
  }

  const activePrealert =
    hospital.incoming_prealerts.find((p) => p.incident_id === selectedIncidentId) ?? null;
  const pathwayId = String(activePrealert?.handover_card?.pathway_id ?? 'STROKE');
  const basePrep =
    hospital.prep_minutes_by_pathway[pathwayId] ??
    config.pathways[pathwayId]?.prep_minutes_default ??
    10;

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
            : `No response recorded — stale status preserved. Manual phone confirmation required.`,
      );
      await onStateMutated();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to respond to confirmation.');
    } finally {
      setBusyConfId(null);
    }
  };

  return (
    <div className="space-y-3" data-testid="hospital-console-view">
      {/* Scoped simulated role banner */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#d4a64a]/35 bg-[#131c2e]/90 px-4 py-2.5">
        <div className="flex items-center gap-2.5">
          <div className="rounded-lg border border-[#d4a64a]/40 bg-[#d4a64a]/12 p-1.5 text-[#f0ca75]">
            <Building2 className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-white">
              {hospital.display_name}
            </h2>
            <p className="text-[11px] text-slate-400">
              Scoped Hospital Desk &mdash; showing only {hospital.hospital_id}&rsquo;s incoming queue,
              confirmations, and resources.
            </p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-md border border-slate-600 bg-[#0b1322] px-2.5 py-1 text-[10.5px] font-medium text-slate-300">
          <ShieldCheck className="h-3.5 w-3.5 text-[#f0ca75]" aria-hidden="true" />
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
          className="rounded-lg border border-emerald-500/35 bg-emerald-950/35 px-3.5 py-2 text-xs text-emerald-100"
        >
          {actionNotice}
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-[310px_minmax(0,1fr)]">
        {/* Left rail: incoming queue + confirmation inbox */}
        <aside className="space-y-3">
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

        {/* Main workspace: handover card + dynamic resource editor */}
        <div className="min-w-0 space-y-3">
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

      {/* Confirmation dialogs for material actions */}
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
        description={`Preserves uncertainty (never assumes available), applies the configured readiness-risk penalty, and promotes the next verified backup if within tolerance.`}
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
