import { AlertTriangle, Info, Layers } from 'lucide-react';
import { StatusBadge } from '../../components/StatusBadge';
import { formatMinutes, humanizeKey } from '../../services/format';
import type { CandidateView } from '../../types/api';

interface RecommendationDetailsPanelProps {
  candidate: CandidateView | null;
  riskNotice: string;
}

export function RecommendationDetailsPanel({
  candidate,
  riskNotice,
}: RecommendationDetailsPanelProps) {
  if (!candidate) {
    return (
      <section className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3.5">
        <h3 className="text-xs font-semibold tracking-wider text-white uppercase">
          Score Breakdown
        </h3>
        <p className="mt-2 text-xs text-slate-400">
          Select a ranked hospital card or map marker to inspect score components and resource freshness.
        </p>
      </section>
    );
  }

  const sc = candidate.score_components;
  const eta = sc?.base_eta_minutes ?? candidate.eta_minutes;
  const prep = sc?.prep_and_queue_minutes ?? candidate.prep_minutes;
  const penalty =
    sc?.weighted_redirect_penalty_minutes ??
    candidate.readiness_risk_heuristic * candidate.redirect_cost_minutes;
  const total = Math.max(0.01, candidate.risk_adjusted_t2t_minutes);

  return (
    <section
      data-testid="score-breakdown-panel"
      className="space-y-3 rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3.5 shadow-lg shadow-black/20"
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="flex items-center gap-1.5">
            <Layers className="h-3.5 w-3.5 text-[#f0ca75]" aria-hidden="true" />
            <h3 className="text-xs font-semibold tracking-wider text-white uppercase">
              Recommendation Details &mdash; {candidate.hospital_id}
            </h3>
          </div>
          <p className="mt-0.5 text-[11px] text-slate-400">
            {candidate.display_name.replace(' (SIMULATED)', '')}
          </p>
        </div>
        <span className="font-mono text-sm font-bold text-[#f0ca75] tabular-nums">
          {formatMinutes(candidate.risk_adjusted_t2t_minutes)}m
        </span>
      </div>

      {/* Stacked contribution bar */}
      <div>
        <div className="flex h-3 w-full overflow-hidden rounded-full bg-[#090f1a]">
          <div
            style={{ width: `${(eta / total) * 100}%` }}
            className="bg-sky-400"
            title={`ETA: ${formatMinutes(eta)}m`}
          />
          <div
            style={{ width: `${(prep / total) * 100}%` }}
            className="bg-[#d4a64a]"
            title={`Prep & Queue: ${formatMinutes(prep)}m`}
          />
          <div
            style={{ width: `${(penalty / total) * 100}%` }}
            className="bg-rose-400"
            title={`Risk × Redirect: ${formatMinutes(penalty)}m`}
          />
        </div>
        <div className="mt-2 grid grid-cols-3 gap-1.5 text-[10px]">
          <div className="rounded bg-[#0b1322] px-2 py-1.5">
            <span className="flex items-center gap-1 text-slate-400">
              <span className="h-1.5 w-1.5 rounded-full bg-sky-400" /> ETA
            </span>
            <span className="mt-0.5 block font-mono text-xs font-semibold text-white tabular-nums">
              {formatMinutes(eta)}m
            </span>
          </div>
          <div className="rounded bg-[#0b1322] px-2 py-1.5">
            <span className="flex items-center gap-1 text-slate-400">
              <span className="h-1.5 w-1.5 rounded-full bg-[#d4a64a]" /> Prep+Q
            </span>
            <span className="mt-0.5 block font-mono text-xs font-semibold text-white tabular-nums">
              {formatMinutes(prep)}m
            </span>
          </div>
          <div className="rounded bg-[#0b1322] px-2 py-1.5">
            <span className="flex items-center gap-1 text-slate-400">
              <span className="h-1.5 w-1.5 rounded-full bg-rose-400" /> R×Redir
            </span>
            <span className="mt-0.5 block font-mono text-xs font-semibold text-white tabular-nums">
              +{formatMinutes(penalty)}m
            </span>
          </div>
        </div>
        <p className="mt-1.5 font-mono text-[10px] text-slate-400 tabular-nums">
          {formatMinutes(eta)} + {formatMinutes(prep)} + (
          {candidate.readiness_risk_heuristic.toFixed(2)} &times;{' '}
          {formatMinutes(candidate.redirect_cost_minutes)}) ={' '}
          <strong className="text-[#f0ca75]">
            {formatMinutes(candidate.risk_adjusted_t2t_minutes)} min
          </strong>
        </p>
      </div>

      {/* Explicit heuristic disclosure */}
      <div className="flex items-start gap-2 rounded-lg border border-sky-500/30 bg-sky-950/30 px-2.5 py-2 text-[10px] leading-relaxed text-sky-100">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sky-300" aria-hidden="true" />
        <span>{riskNotice}</span>
      </div>

      {candidate.manual_confirmation_required && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-950/35 px-2.5 py-2 text-[10px] leading-relaxed text-amber-100">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" aria-hidden="true" />
          <span>
            Essential readiness is stale or unverified. Manual phone confirmation is required before
            relying on this hospital as a destination.
          </span>
        </div>
      )}

      {/* Active risk modifiers */}
      {sc && (
        <div className="flex flex-wrap gap-1.5 text-[10px]">
          <span
            className={`rounded border px-1.5 py-0.5 ${
              sc.scarce_consumable_bump_applied
                ? 'border-amber-500/40 bg-amber-500/15 text-amber-200'
                : 'border-[#223047] bg-[#0b1322] text-slate-500'
            }`}
          >
            Scarce bump: {sc.scarce_consumable_bump_applied ? 'Yes' : 'No'}
          </span>
          <span
            className={`rounded border px-1.5 py-0.5 ${
              sc.prealert_timeout_risk_applied
                ? 'border-rose-500/40 bg-rose-500/15 text-rose-200'
                : 'border-[#223047] bg-[#0b1322] text-slate-500'
            }`}
          >
            Timeout risk: {sc.prealert_timeout_risk_applied ? 'Yes' : 'No'}
          </span>
          <span
            className={`rounded border px-1.5 py-0.5 ${
              sc.beta_binomial_history_used
                ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-200'
                : 'border-[#223047] bg-[#0b1322] text-slate-500'
            }`}
          >
            History adj.: {sc.beta_binomial_history_used ? 'Active' : 'Insufficient N'}
          </span>
        </div>
      )}

      {/* Resource freshness table */}
      <div>
        <h4 className="mb-1.5 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
          Required Live Resource Freshness
        </h4>
        <div className="divide-y divide-[#223047] overflow-hidden rounded-lg border border-[#223047] bg-[#0b1322]">
          {candidate.requirements.map((req) => (
            <div key={req.key} className="px-2.5 py-2 text-[11px]">
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium text-slate-100">{humanizeKey(req.key)}</span>
                <StatusBadge state={req.state} compact />
              </div>
              <div className="mt-0.5 flex items-center justify-between text-[10px] text-slate-400 tabular-nums">
                <span>
                  {req.age_minutes !== null
                    ? `${formatMinutes(req.age_minutes)}m old (TTL ${req.ttl_minutes ?? '?'}m)`
                    : `No report (TTL ${req.ttl_minutes ?? '?'}m)`}
                </span>
                <span className="font-mono">heur. {req.risk.toFixed(2)}</span>
              </div>
              <p className="mt-0.5 text-[10px] text-slate-400">{req.reason}</p>
            </div>
          ))}
        </div>
      </div>

      {candidate.eta_interval && (
        <p className="text-[10px] text-slate-400">
          ETA interval basis: <span className="text-slate-300">{candidate.eta_interval.basis_label}</span>{' '}
          (simulation estimate).
        </p>
      )}
    </section>
  );
}
