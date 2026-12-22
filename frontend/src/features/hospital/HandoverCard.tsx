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
    return {
      remaining: rem,
      label: `${rem.toFixed(1).replace(/\.0$/, '')}m remaining (confirmed)`,
      percent: pct,
    };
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
      <section className="border border-dashed border-[#2c3c56] bg-[#0b111b] p-6 text-center">
        <p className="text-sm font-semibold text-white">No incoming case selected</p>
        <p className="mt-1 text-xs text-slate-400">
          Select an incoming pre-alert from the queue to review handover details and advance
          preparation state.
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
  const isTerminal = status === 'DECLINED' || status === 'TIMED_OUT';
  const isLocked = status === 'READY' || isTerminal;
  const stepIndex = WORKFLOW_STEPS.indexOf(status as (typeof WORKFLOW_STEPS)[number]);
  const prep = computeRemainingPrep(prealert, basePrepMinutes, simNow);

  const parsedCustomPrep =
    prepEstimateInput.trim() === '' ? null : Number(prepEstimateInput.trim());
  const validCustomPrep =
    parsedCustomPrep === null || (!Number.isNaN(parsedCustomPrep) && parsedCustomPrep >= 0);

  return (
    <section
      data-testid="handover-card"
      className="divide-y divide-[#1e2a3d] border border-[#1e2a3d] bg-[#0b111b]"
    >
      {/* Clinical Header Band */}
      <div className="flex flex-wrap items-center justify-between gap-2 bg-[#0e1522] px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <HeartPulse className="h-4 w-4 text-[#cfa048]" aria-hidden="true" />
          <h2 className="font-mono text-sm font-bold text-white">{prealert.incident_id}</h2>
          <span className="rounded-[2px] border border-[#cfa048]/45 bg-[#cfa048]/10 px-1.5 py-[1px] font-mono text-[10px] font-semibold text-[#e8c373]">
            {pathway}
          </span>
          <span
            className={`rounded-[2px] border px-1.5 py-[1px] font-mono text-[9.5px] font-semibold uppercase ${
              severity === 'CRITICAL'
                ? 'border-[#df5e67]/50 bg-[#df5e67]/12 text-[#f0838b]'
                : 'border-[#2c3c56] bg-[#151e2e] text-slate-200'
            }`}
          >
            {severity}
          </span>
          <span className="font-mono text-[10px] font-semibold text-[#86bff0] uppercase">
            [{status}]
          </span>
        </div>

        <div className="flex items-baseline gap-2 font-mono tabular-nums">
          <span className="text-[9.5px] tracking-wider text-slate-400 uppercase">
            ETA (Sim.)
          </span>
          <span className="text-[15px] font-bold text-[#e8c373]">
            {etaInterval?.low !== undefined && etaInterval?.high !== undefined
              ? `${etaInterval.low}–${etaInterval.high}m`
              : '—'}
          </span>
        </div>
      </div>

      {/* Tabular Clinical Observations Strip */}
      <div className="grid grid-cols-2 divide-x divide-y divide-[#1e2a3d] bg-[#090e16] md:grid-cols-5 md:divide-y-0">
        <div className="px-3 py-2">
          <span className="block font-mono text-[9px] text-slate-400 uppercase">Age Band</span>
          <span className="font-mono text-xs font-semibold text-white">{ageBand}</span>
        </div>
        <div className="px-3 py-2">
          <span className="block font-mono text-[9px] text-slate-400 uppercase">LKW</span>
          <span className="font-mono text-xs font-semibold text-white tabular-nums">
            {lkw !== null && lkw !== undefined ? `${lkw}m ago` : '—'}
          </span>
        </div>
        {Object.entries(vitals).slice(0, 3).map(([k, v]) => (
          <div key={k} className="px-3 py-2">
            <span className="block font-mono text-[9px] text-slate-400 uppercase">
              {humanizeKey(k)}
            </span>
            <span className="font-mono text-xs font-semibold text-white tabular-nums">
              {String(v)}
            </span>
          </div>
        ))}
      </div>

      {/* Interventions & Required Resources */}
      <div className="grid grid-cols-1 gap-3 px-4 py-2.5 md:grid-cols-2">
        <div className="text-[11px]">
          <span className="ops-section-label mr-2">Interventions</span>
          <span className="text-slate-200">
            {interventions.length > 0 ? interventions.join(' • ') : 'None recorded'}
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="ops-section-label mr-1">Prepare</span>
          {resourcesToPrep.map((rid) => (
            <span
              key={rid}
              className="rounded-[2px] border border-[#cfa048]/35 bg-[#cfa048]/8 px-1.5 py-[1px] font-mono text-[10px] text-[#e8c373]"
            >
              {humanizeKey(rid)}
            </span>
          ))}
        </div>
      </div>

      {/* Non-reservation safety advisory */}
      <div className="flex items-start gap-2 border-l-2 border-[#569cd6]/70 bg-[#0d1422] px-4 py-1.5 text-[10.5px] text-slate-200">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#569cd6]" aria-hidden="true" />
        <span>
          <strong>Not a guaranteed bed reservation:</strong> <code>RECEIVED</code> and{' '}
          <code>ACCEPTED</code> acknowledge receipt/intent only and do <strong>not</strong>{' '}
          automatically reduce preparation time.
        </span>
      </div>

      {/* Preparation Workflow Rail */}
      <div className="space-y-2 px-4 py-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
          <span className="inline-flex items-center gap-1.5 font-semibold text-white">
            <Clock3 className="h-3.5 w-3.5 text-[#cfa048]" aria-hidden="true" />
            Preparation Workflow
          </span>
          <span className="font-mono text-[10.5px] text-slate-300 tabular-nums">{prep.label}</span>
        </div>

        <div className="grid grid-cols-4 gap-1">
          {WORKFLOW_STEPS.map((step, idx) => {
            const done = stepIndex >= idx && status !== 'DECLINED' && status !== 'TIMED_OUT';
            const current = status === step;
            return (
              <div
                key={step}
                className={`border-b-2 px-2 py-1 text-center font-mono text-[9.5px] font-semibold tracking-wider ${
                  current
                    ? 'border-[#cfa048] bg-[#cfa048]/12 text-[#e8c373]'
                    : done
                      ? 'border-[#34b887] bg-[#34b887]/8 text-[#5cd6a6]'
                      : 'border-[#1e2a3d] bg-[#0e1522] text-slate-400'
                }`}
              >
                {done && !current ? '✓ ' : ''}
                {step}
              </div>
            );
          })}
        </div>

        <div className="h-1.5 w-full overflow-hidden bg-[#162032]">
          <div
            style={{ width: `${prep.percent}%` }}
            className={`h-full transition-all ${
              status === 'READY' ? 'bg-[#34b887]' : 'bg-[#cfa048]'
            }`}
          />
        </div>

        {status === 'DECLINED' && (
          <p
            data-testid="declined-lock-notice"
            className="flex items-start gap-1.5 border-l-2 border-[#df5e67] bg-[#1e1216] px-2.5 py-1.5 text-[10.5px] text-rose-100"
          >
            <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#f0838b]" aria-hidden="true" />
            <span>
              <strong>Terminal state (DECLINED):</strong> Facility excluded for this incident and
              backup promoted. Progression actions are disabled — send a{' '}
              <strong>new pre-alert</strong> from the Dispatcher Console to start a fresh attempt.
            </span>
          </p>
        )}
        {status === 'TIMED_OUT' && (
          <p
            data-testid="timed-out-lock-notice"
            className="flex items-start gap-1.5 border-l-2 border-[#d99b38] bg-[#1c160c] px-2.5 py-1.5 text-[10.5px] text-amber-100"
          >
            <AlertTriangle
              className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#f0b95a]"
              aria-hidden="true"
            />
            <span>
              <strong>Terminal state (TIMED_OUT):</strong> Uncertainty preserved and readiness-risk
              penalty applied. Progression actions are disabled — send a{' '}
              <strong>new pre-alert</strong> from the Dispatcher Console to retry.
            </span>
          </p>
        )}
        {status === 'READY' && (
          <p
            data-testid="ready-lock-notice"
            className="flex items-start gap-1.5 border-l-2 border-[#34b887] bg-[#0e1b18] px-2.5 py-1.5 text-[10.5px] text-emerald-100"
          >
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#5cd6a6]" aria-hidden="true" />
            <span>
              Case is <strong>READY</strong> — direct transition to <code>DECLINED</code> is blocked.
              Activate <strong>Diversion</strong> or mark the required resource unavailable below to
              promote the backup.
            </span>
          </p>
        )}
      </div>

      {/* Action Control Strip */}
      <div className="flex flex-wrap items-center justify-between gap-2 bg-[#0e1522] px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            disabled={busyAction !== null || isLocked}
            title={isTerminal ? 'Terminal pre-alert — send a new pre-alert to retry' : undefined}
            onClick={() => onRespond(prealert.incident_id, 'RECEIVED')}
            className="rounded-[3px] border border-cyan-500/40 bg-cyan-500/10 px-2.5 py-1 text-[11px] font-medium text-cyan-200 transition hover:bg-cyan-500/20 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Mark Received
          </button>
          <button
            type="button"
            disabled={busyAction !== null || isLocked}
            title={isTerminal ? 'Terminal pre-alert — send a new pre-alert to retry' : undefined}
            onClick={() => onRespond(prealert.incident_id, 'ACCEPTED')}
            className="inline-flex items-center gap-1 rounded-[3px] border border-[#34b887]/45 bg-[#34b887]/12 px-2.5 py-1 text-[11px] font-semibold text-[#5cd6a6] transition hover:bg-[#34b887]/22 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            Accept Case
          </button>
          <div className="flex items-center border border-[#2c3c56] bg-[#080d16]">
            <input
              type="number"
              min={0}
              disabled={isLocked}
              aria-label="Confirmed remaining prep minutes (optional)"
              placeholder="min"
              value={prepEstimateInput}
              onChange={(e) => setPrepEstimateInput(e.target.value)}
              className="w-12 bg-transparent px-1.5 py-1 font-mono text-[10.5px] text-white placeholder:text-slate-500 focus:outline-none disabled:opacity-40"
            />
            <button
              type="button"
              disabled={busyAction !== null || !validCustomPrep || isLocked}
              title={isTerminal ? 'Terminal pre-alert — send a new pre-alert to retry' : undefined}
              onClick={() => {
                onRespond(prealert.incident_id, 'PREPARING', parsedCustomPrep);
                setPrepEstimateInput('');
              }}
              className="inline-flex items-center gap-1 bg-[#cfa048] px-2.5 py-1 text-[11px] font-semibold text-[#070b12] transition hover:bg-[#deb35d] disabled:cursor-not-allowed disabled:opacity-40"
            >
              <Timer className="h-3 w-3" aria-hidden="true" />
              Preparing
            </button>
          </div>
          <button
            type="button"
            disabled={busyAction !== null || isTerminal}
            title={isTerminal ? 'Terminal pre-alert — send a new pre-alert to retry' : undefined}
            onClick={() => onRespond(prealert.incident_id, 'READY')}
            className="rounded-[3px] bg-[#2a936b] px-2.5 py-1 text-[11px] font-semibold text-white transition hover:bg-[#34b887] disabled:cursor-not-allowed disabled:opacity-40"
          >
            Mark Ready
          </button>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={busyAction !== null || isLocked}
            title={
              status === 'READY'
                ? 'READY cases cannot transition to TIMED_OUT'
                : isTerminal
                  ? 'Terminal pre-alert — send a new pre-alert to retry'
                  : undefined
            }
            onClick={() => onRequestTimeout(prealert.incident_id)}
            className="rounded-[3px] border border-[#d99b38]/45 bg-[#d99b38]/12 px-2.5 py-1 text-[11px] font-medium text-[#f0b95a] transition hover:bg-[#d99b38]/22 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Timed Out
          </button>
          <button
            type="button"
            disabled={busyAction !== null || isLocked}
            title={
              status === 'READY'
                ? 'Use Activate Diversion or report a required resource unavailable instead'
                : isTerminal
                  ? 'Terminal pre-alert — send a new pre-alert to retry'
                  : undefined
            }
            onClick={() => onRequestDecline(prealert.incident_id)}
            className="rounded-[3px] border border-[#df5e67]/45 bg-[#df5e67]/12 px-2.5 py-1 text-[11px] font-semibold text-[#f0838b] transition hover:bg-[#df5e67]/22 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Decline
          </button>
        </div>
      </div>
    </section>
  );
}
