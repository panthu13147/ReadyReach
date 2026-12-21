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
      <section className="p-3.5">
        <h3 className="ops-section-label">Score Breakdown</h3>
        <p className="mt-1.5 text-[11.5px] text-slate-400">
          Select a ranked hospital or map marker to inspect score components and resource freshness.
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
    <section data-testid="score-breakdown-panel" className="divide-y divide-[#1e2a3d]">
      {/* Header */}
      <div className="flex items-start justify-between gap-2 bg-[#0e1522] px-3.5 py-2.5">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5">
            <Layers className="h-3.5 w-3.5 shrink-0 text-[#cfa048]" aria-hidden="true" />
            <h3 className="font-mono text-[10.5px] font-semibold tracking-[0.07em] text-white uppercase">
              Decision Basis &mdash; {candidate.hospital_id}
            </h3>
          </div>
          <p className="mt-0.5 truncate text-[10.5px] text-slate-400">
            {candidate.display_name.replace(' (SIMULATED)', '')}
          </p>
        </div>
        <div className="text-right">
          <span className="block font-mono text-[15px] font-bold text-[#e8c373] tabular-nums">
            {formatMinutes(candidate.risk_adjusted_t2t_minutes)}m
          </span>
          <span className="block font-mono text-[8.5px] tracking-wider text-slate-500 uppercase">
            RA-T2T Est.
          </span>
        </div>
      </div>

      {/* Equation + contribution bar */}
      <div className="space-y-2 px-3.5 py-2.5">
        <div className="flex h-2 w-full overflow-hidden bg-[#162032]">
          <div
            style={{ width: `${(eta / total) * 100}%` }}
            className="bg-[#569cd6]"
            title={`ETA: ${formatMinutes(eta)}m`}
          />
          <div
            style={{ width: `${(prep / total) * 100}%` }}
            className="bg-[#cfa048]"
            title={`Prep & Queue: ${formatMinutes(prep)}m`}
          />
          <div
            style={{ width: `${(penalty / total) * 100}%` }}
            className="bg-[#df5e67]"
            title={`Risk × Redirect: ${formatMinutes(penalty)}m`}
          />
        </div>

        <div className="grid grid-cols-3 divide-x divide-[#1e2a3d] text-[10px]">
          <div className="pr-2">
            <span className="flex items-center gap-1 text-slate-400">
              <span className="h-1.5 w-1.5 bg-[#569cd6]" /> ETA
            </span>
            <span className="font-mono text-xs font-semibold text-white tabular-nums">
              {formatMinutes(eta)}m
            </span>
          </div>
          <div className="px-2">
            <span className="flex items-center gap-1 text-slate-400">
              <span className="h-1.5 w-1.5 bg-[#cfa048]" /> Prep+Q
            </span>
            <span className="font-mono text-xs font-semibold text-white tabular-nums">
              {formatMinutes(prep)}m
            </span>
          </div>
          <div className="pl-2">
            <span className="flex items-center gap-1 text-slate-400">
              <span className="h-1.5 w-1.5 bg-[#df5e67]" /> R&times;Redir
            </span>
            <span className="font-mono text-xs font-semibold text-white tabular-nums">
              +{formatMinutes(penalty)}m
            </span>
          </div>
        </div>

        <p className="font-mono text-[10px] text-slate-400 tabular-nums">
          {formatMinutes(eta)} + {formatMinutes(prep)} + (
          {candidate.readiness_risk_heuristic.toFixed(2)} &times;{' '}
          {formatMinutes(candidate.redirect_cost_minutes)}) ={' '}
          <strong className="text-[#e8c373]">
            {formatMinutes(candidate.risk_adjusted_t2t_minutes)} min
          </strong>
        </p>

        {/* Modifiers as crisp inline key-value row */}
        {sc && (
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-[#1e2a3d] pt-1.5 font-mono text-[9.5px] text-slate-400">
            <span>
              Scarce:{' '}
              <strong className={sc.scarce_consumable_bump_applied ? 'text-[#f0b95a]' : 'text-slate-300'}>
                {sc.scarce_consumable_bump_applied ? 'YES' : 'NO'}
              </strong>
            </span>
            <span>
              Timeout:{' '}
              <strong className={sc.prealert_timeout_risk_applied ? 'text-[#f0838b]' : 'text-slate-300'}>
                {sc.prealert_timeout_risk_applied ? 'YES' : 'NO'}
              </strong>
            </span>
            <span>
              History:{' '}
              <strong className={sc.beta_binomial_history_used ? 'text-[#5cd6a6]' : 'text-slate-300'}>
                {sc.beta_binomial_history_used ? 'ACTIVE' : 'N<MIN'}
              </strong>
            </span>
          </div>
        )}

        <div className="flex items-start gap-1.5 border-l-2 border-[#569cd6]/70 bg-[#0f1726] px-2.5 py-1.5 text-[10px] leading-snug text-slate-300">
          <Info className="mt-0.5 h-3 w-3 shrink-0 text-[#569cd6]" aria-hidden="true" />
          <span>{riskNotice}</span>
        </div>

        {candidate.manual_confirmation_required && (
          <div className="flex items-start gap-1.5 border-l-2 border-[#d99b38] bg-[#1a150b] px-2.5 py-1.5 text-[10px] leading-snug text-amber-100">
            <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-[#f0b95a]" aria-hidden="true" />
            <span>
              Essential readiness is stale or unverified. Confirm manually before dispatch.
            </span>
          </div>
        )}
      </div>

      {/* Tight tabular Resource Freshness ledger */}
      <div className="px-3.5 py-2.5">
        <h4 className="ops-section-label mb-1.5">Required Live Resources</h4>
        <table className="w-full text-left text-[10.5px]">
          <thead className="border-b border-[#1e2a3d] font-mono text-[9px] tracking-wider text-slate-500 uppercase">
            <tr>
              <th className="py-1 font-medium">Resource</th>
              <th className="py-1 font-medium">State</th>
              <th className="py-1 text-right font-medium">Age / TTL</th>
              <th className="py-1 text-right font-medium">Heur.</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1a2437] tabular-nums">
            {candidate.requirements.map((req) => (
              <tr key={req.key} title={req.reason}>
                <td className="py-1.5 pr-2 font-medium text-slate-200">
                  {humanizeKey(req.key)}
                </td>
                <td className="py-1.5 pr-2">
                  <StatusBadge state={req.state} compact />
                </td>
                <td className="py-1.5 pr-2 text-right font-mono text-[10px] text-slate-400">
                  {req.age_minutes !== null
                    ? `${formatMinutes(req.age_minutes)}/${req.ttl_minutes ?? '?'}m`
                    : `—/${req.ttl_minutes ?? '?'}m`}
                </td>
                <td className="py-1.5 text-right font-mono text-[10px] text-slate-300">
                  {req.risk.toFixed(2)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {candidate.eta_interval && (
          <p className="mt-2 font-mono text-[9.5px] text-slate-500">
            ETA basis: {candidate.eta_interval.basis_label} (simulated estimate)
          </p>
        )}
      </div>
    </section>
  );
}
