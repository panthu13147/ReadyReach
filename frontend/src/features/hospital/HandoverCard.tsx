import { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock3,
  HeartPulse,
  Info,
  Timer,
  XCircle,
} from 'lucide-react';
import { humanizeKey } from '../../services/format';
import type { PreAlertActionStatus, PreAlertSummaryView } from '../../types/api';

interface HandoverCardProps {
  prealert: PreAlertSummaryView | null;
  basePrepMinutes: number;
  simNow: string | null;
  busyAction: string | null;
  onRespond: (
    incidentId: string,
    status: PreAlertActionStatus,
    confirmedRemaining?: number | null,
  ) => void;
  onRequestDecline: (incidentId: string) => void;
  onRequestTimeout: (incidentId: string) => void;
}

const WORKFLOW_STEPS = ['RECEIVED', 'ACCEPTED', 'PREPARING', 'READY'] as const;

function computeRemainingPrep(
  pa: PreAlertSummaryView,
  basePrep: number,
  simNow: string | null,
): { remaining: number; label: string; percent: number } {
  const status = pa.status.toUpperCase();
  if (status === 'READY') {
    return { remaining: 0, label: '0m base prep (subject to serial queue)', percent: 100 };
  }
  if (pa.confirmed_remaining_minutes !== null && pa.confirmed_remaining_minutes !== undefined) {
    const rem = Math.max(0, pa.confirmed_remaining_minutes);
    const pct = basePrep > 0 ? Math.min(100, Math.max(0, ((basePrep - rem) / basePrep) * 100)) : 0;
    return { remaining: rem, label: `${rem.toFixed(1).replace(/\.0$/, '')}m remaining (confirmed)`, percent: pct };
  }
  if (status === 'PREPARING' && pa.preparation_started_at && simNow) {
    const initial = pa.initial_remaining_minutes ?? basePrep;
    const elapsed = Math.max(
      0,
      (new Date(simNow).getTime() - new Date(pa.preparation_started_at).getTime()) / 60000,
    );
    const rem = Math.max(0, initial - elapsed);
    const pct = initial > 0 ? Math.min(100, (elapsed / initial) * 100) : 0;
    return {
      remaining: rem,
      label: `${rem.toFixed(1).replace(/\.0$/, '')}m remaining (${elapsed.toFixed(0)}m elapsed)`,
      percent: pct,
    };
  }
  return {
    remaining: basePrep,
    label: `${basePrep}m baseline (not reduced until PREPARING)`,
    percent: 0,
  };
}

export function HandoverCard({
  prealert,
  basePrepMinutes,
  simNow,
  busyAction,
  onRespond,
  onRequestDecline,
  onRequestTimeout,
}: HandoverCardProps) {
  const [prepEstimateInput, setPrepEstimateInput] = useState<string>('');

  if (!prealert) {
    return (
      <section className="rounded-xl border border-dashed border-[#2e405e] bg-[#0f172a]/70 p-6 text-center">
        <p className="text-sm font-semibold text-white">No incoming case selected</p>
        <p className="mt-1 text-xs text-slate-400">
          Select an incoming pre-alert from the queue to inspect the synthetic handover card and
          update hospital readiness state.
        </p>
      </section>
    );
  }

  const card = prealert.handover_card ?? {};
  const pathway = String(card.pathway_id ?? 'UNKNOWN');
  const severity = String(card.severity ?? 'CRITICAL');
  const ageBand = String(card.age_band ?? '—');
  const lkw = card.last_known_well_minutes_ago as number | null | undefined;
  const vitals = (card.synthetic_vitals as Record<string, string | number>) ?? {};
  const interventions = (card.interventions_given as string[]) ?? [];
  const resourcesToPrep = (card.resources_to_prepare as string[]) ?? [];
  const etaInterval = card.eta_interval as
    | { low?: number; expected?: number; high?: number; basis_label?: string }
    | undefined;

  const status = prealert.status.toUpperCase();
  const stepIndex = WORKFLOW_STEPS.indexOf(status as (typeof WORKFLOW_STEPS)[number]);
  const prep = computeRemainingPrep(prealert, basePrepMinutes, simNow);

  const parsedCustomPrep =
    prepEstimateInput.trim() === '' ? null : Number(prepEstimateInput.trim());
  const validCustomPrep =
    parsedCustomPrep === null || (!Number.isNaN(parsedCustomPrep) && parsedCustomPrep >= 0);

  return (
    <section
      data-testid="handover-card"
      className="space-y-3 rounded-xl border border-[#223047] bg-[#131c2e]/95 p-4 shadow-lg shadow-black/20"
    >
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[#223047] pb-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <HeartPulse className="h-4 w-4 text-[#f0ca75]" aria-hidden="true" />
            <h2 className="font-mono text-sm font-bold text-white">{prealert.incident_id}</h2>
            <span className="rounded border border-[#d4a64a]/45 bg-[#d4a64a]/12 px-2 py-0.5 font-mono text-[10px] font-semibold text-[#f0ca75]">
              {pathway}
            </span>
            <span className="rounded border border-slate-600 bg-slate-800/80 px-2 py-0.5 text-[10px] font-medium text-slate-200">
              {severity}
            </span>
            <span className="rounded border border-sky-500/40 bg-sky-500/12 px-2 py-0.5 font-mono text-[10px] font-semibold text-sky-200 uppercase">
              {status}
            </span>
          </div>
          <p className="mt-1 text-[11px] text-slate-400">
            Synthetic pseudonymous handover card &bull; Age band{' '}
            <strong className="text-slate-200">{ageBand}</strong>
            {lkw !== null && lkw !== undefined && (
              <>
                {' '}
                &bull; LKW <strong className="text-slate-200">{lkw} min ago</strong>
              </>
            )}
          </p>
        </div>

        {/* ETA Range */}
        <div className="rounded-lg border border-[#223047] bg-[#0b1322] px-3 py-1.5 text-right">
          <span className="block text-[9px] tracking-wider text-slate-400 uppercase">
            Ambulance ETA (Sim.)
          </span>
          <span className="font-mono text-sm font-bold text-[#f0ca75] tabular-nums">
            {etaInterval?.low !== undefined && etaInterval?.high !== undefined
              ? `${etaInterval.low}–${etaInterval.high}m`
              : '—'}
          </span>
        </div>
      </div>

      {/* Non-reservation safety banner */}
      <div className="flex items-start gap-2 rounded-lg border border-sky-500/35 bg-sky-950/30 px-3 py-2 text-[11px] text-sky-100">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sky-300" aria-hidden="true" />
        <span>
          <strong>Not a guaranteed bed reservation:</strong> <code>RECEIVED</code> and{' '}
          <code>ACCEPTED</code> acknowledge receipt/readiness intent only and do{' '}
          <strong>not</strong> automatically reduce preparation time.
        </span>
      </div>

      {/* Clinical observations & required resources */}
      <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
        <div className="rounded-lg border border-[#223047] bg-[#0b1322] p-2.5">
          <p className="mb-1.5 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
            Synthetic Observations &amp; Interventions
          </p>
          <div className="flex flex-wrap gap-2 text-[11px]">
            {Object.keys(vitals).length === 0 ? (
              <span className="text-slate-500">No synthetic vitals entered</span>
            ) : (
              Object.entries(vitals).map(([k, v]) => (
                <span
                  key={k}
                  className="rounded border border-[#223047] bg-[#131c2e] px-2 py-0.5 font-mono text-[10.5px] text-slate-100"
                >
                  {humanizeKey(k)}: {String(v)}
                </span>
              ))
            )}
          </div>
          {interventions.length > 0 && (
            <p className="mt-2 text-[11px] text-slate-300">
              <span className="text-slate-400">Interventions:</span> {interventions.join(', ')}
            </p>
          )}
        </div>

        <div className="rounded-lg border border-[#223047] bg-[#0b1322] p-2.5">
          <p className="mb-1.5 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
            Required Resources to Prepare
          </p>
          <div className="flex flex-wrap gap-1.5">
            {resourcesToPrep.map((rid) => (
              <span
                key={rid}
                className="rounded-full border border-[#d4a64a]/35 bg-[#d4a64a]/10 px-2 py-0.5 text-[10.5px] font-medium text-[#f0ca75]"
              >
                {humanizeKey(rid)}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* State progression tracker */}
      <div className="rounded-lg border border-[#223047] bg-[#0b1322] p-3">
        <div className="mb-2 flex items-center justify-between gap-2 text-[11px]">
          <span className="inline-flex items-center gap-1.5 font-semibold text-white">
            <Clock3 className="h-3.5 w-3.5 text-[#f0ca75]" aria-hidden="true" />
            Preparation Progress
          </span>
          <span className="font-mono text-[10.5px] text-slate-300 tabular-nums">{prep.label}</span>
        </div>

        <div className="grid grid-cols-4 gap-1.5">
          {WORKFLOW_STEPS.map((step, idx) => {
            const done = stepIndex >= idx && status !== 'DECLINED' && status !== 'TIMED_OUT';
            const current = status === step;
            return (
              <div
                key={step}
                className={`rounded border px-2 py-1 text-center font-mono text-[9.5px] font-semibold ${
                  current
                    ? 'border-[#d4a64a] bg-[#d4a64a]/20 text-[#f0ca75]'
                    : done
                      ? 'border-emerald-500/40 bg-emerald-500/12 text-emerald-300'
                      : 'border-[#223047] bg-[#0f172a] text-slate-500'
                }`}
              >
                {step}
              </div>
            );
          })}
        </div>

        <div className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-[#090f1a]">
          <div
            style={{ width: `${prep.percent}%` }}
            className={`h-full transition-all ${
              status === 'READY' ? 'bg-emerald-400' : 'bg-[#d4a64a]'
            }`}
          />
        </div>

        {status === 'DECLINED' && (
          <p className="mt-2 flex items-center gap-1.5 text-[11px] text-rose-300">
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            Declined — excluded for this incident; backup promoted.
          </p>
        )}
        {status === 'TIMED_OUT' && (
          <p className="mt-2 flex items-center gap-1.5 text-[11px] text-amber-300">
            <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
            Timed out — uncertainty preserved and readiness-risk penalty applied.
          </p>
        )}
      </div>

      {/* READY post-state operational guidance */}
      {status === 'READY' && (
        <div
          data-testid="ready-lock-notice"
          className="flex items-start gap-2 rounded-lg border border-emerald-500/35 bg-emerald-950/35 px-3 py-2 text-[11px] text-emerald-100"
        >
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-300" aria-hidden="true" />
          <span>
            Case is <strong>READY</strong> — direct transition to <code>DECLINED</code> is blocked.
            If this hospital can no longer receive the case, activate{' '}
            <strong>Diversion</strong> or report the required resource unavailable in the Resource
            Editor below to re-evaluate and promote the backup.
          </span>
        </div>
      )}

      {/* Action controls */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#223047] pt-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            disabled={busyAction !== null || status === 'READY' || status === 'DECLINED'}
            onClick={() => onRespond(prealert.incident_id, 'RECEIVED')}
            className="rounded-md border border-cyan-500/40 bg-cyan-500/10 px-2.5 py-1.5 text-[11px] font-medium text-cyan-200 transition hover:bg-cyan-500/20 disabled:cursor-not-allowed disabled:opacity-45"
          >
            Mark Received
          </button>
          <button
            type="button"
            disabled={busyAction !== null || status === 'READY' || status === 'DECLINED'}
            onClick={() => onRespond(prealert.incident_id, 'ACCEPTED')}
            className="inline-flex items-center gap-1 rounded-md border border-emerald-500/45 bg-emerald-500/15 px-2.5 py-1.5 text-[11px] font-semibold text-emerald-200 transition hover:bg-emerald-500/25 disabled:cursor-not-allowed disabled:opacity-45"
          >
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            Accept Case
          </button>
          <div className="flex items-center gap-1 rounded-md border border-[#2e405e] bg-[#0b1322] p-0.5">
            <input
              type="number"
              min={0}
              disabled={status === 'READY' || status === 'DECLINED'}
              aria-label="Confirmed remaining prep minutes (optional)"
              placeholder="min"
              value={prepEstimateInput}
              onChange={(e) => setPrepEstimateInput(e.target.value)}
              className="w-12 bg-transparent px-1.5 py-1 font-mono text-[10.5px] text-white placeholder:text-slate-500 focus:outline-none disabled:opacity-45"
            />
            <button
              type="button"
              disabled={
                busyAction !== null ||
                !validCustomPrep ||
                status === 'READY' ||
                status === 'DECLINED'
              }
              onClick={() => {
                onRespond(prealert.incident_id, 'PREPARING', parsedCustomPrep);
                setPrepEstimateInput('');
              }}
              className="inline-flex items-center gap-1 rounded bg-[#d4a64a] px-2.5 py-1 text-[11px] font-semibold text-[#090f1a] transition hover:bg-[#e3b960] disabled:cursor-not-allowed disabled:opacity-45"
            >
              <Timer className="h-3 w-3" aria-hidden="true" />
              Preparing
            </button>
          </div>
          <button
            type="button"
            disabled={busyAction !== null || status === 'DECLINED'}
            onClick={() => onRespond(prealert.incident_id, 'READY')}
            className="rounded-md border border-emerald-400/60 bg-emerald-600 px-2.5 py-1.5 text-[11px] font-semibold text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-45"
          >
            Mark Ready
          </button>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={busyAction !== null || status === 'READY' || status === 'DECLINED'}
            onClick={() => onRequestTimeout(prealert.incident_id)}
            title={status === 'READY' ? 'READY cases cannot transition to TIMED_OUT' : undefined}
            className="rounded-md border border-amber-500/45 bg-amber-500/12 px-2.5 py-1.5 text-[11px] font-medium text-amber-200 transition hover:bg-amber-500/22 disabled:cursor-not-allowed disabled:opacity-45"
          >
            Timed Out
          </button>
          <button
            type="button"
            disabled={busyAction !== null || status === 'READY' || status === 'DECLINED'}
            onClick={() => onRequestDecline(prealert.incident_id)}
            title={
              status === 'READY'
                ? 'Use Activate Diversion or report a required resource unavailable instead'
                : undefined
            }
            className="rounded-md border border-rose-500/45 bg-rose-500/15 px-2.5 py-1.5 text-[11px] font-semibold text-rose-200 transition hover:bg-rose-500/25 disabled:cursor-not-allowed disabled:opacity-45"
          >
            Decline
          </button>
        </div>
      </div>
    </section>
  );
}
