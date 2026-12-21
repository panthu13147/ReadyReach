import { AlertTriangle, BellRing, Clock3, ShieldAlert, Shuffle } from 'lucide-react';
import { StatusBadge } from '../../components/StatusBadge';
import { formatMinutes } from '../../services/format';
import type { CandidateView, FreshnessState, RecommendationResponse } from '../../types/api';

interface RecommendationCardsProps {
  recommendation: RecommendationResponse;
  selectedHospitalId: string | null;
  overriddenHospitalId: string | null;
  busyPreAlertHospitalId: string | null;
  onSelectCandidate: (hospitalId: string) => void;
  onSendPreAlert: (hospitalId: string) => void;
  onRequestOverride: (hospitalId: string) => void;
}

function candidateFreshness(c: CandidateView): FreshnessState {
  if (c.requirements.some((r) => r.state === 'UNAVAILABLE')) return 'UNAVAILABLE';
  if (c.requirements.some((r) => r.state === 'UNKNOWN')) return 'UNKNOWN';
  if (c.stale_essential || c.requirements.some((r) => r.state === 'STALE')) return 'STALE';
  return 'VERIFIED';
}

export function RecommendationCards({
  recommendation,
  selectedHospitalId,
  overriddenHospitalId,
  busyPreAlertHospitalId,
  onSelectCandidate,
  onSendPreAlert,
  onRequestOverride,
}: RecommendationCardsProps) {
  const slots: { label: string; key: 'A' | 'B' | 'C'; candidate: CandidateView | null }[] = [
    { label: 'Plan A', key: 'A', candidate: recommendation.plan_a },
    { label: 'Plan B', key: 'B', candidate: recommendation.plan_b },
    { label: 'Plan C', key: 'C', candidate: recommendation.plan_c },
  ];

  // Show additional ranked candidates (e.g. H1 restricted 4th behind H2/H3/H4).
  const topIds = new Set(slots.map((s) => s.candidate?.hospital_id).filter(Boolean));
  const extraCandidates = recommendation.ranked_candidates.filter(
    (c) => !topIds.has(c.hospital_id),
  );

  return (
    <div className="space-y-2.5">
      {/* Manual dispatcher review alert */}
      {recommendation.manual_dispatcher_review_required && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-amber-500/50 bg-amber-950/45 px-3.5 py-2.5 text-amber-100"
        >
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" aria-hidden="true" />
          <div className="text-xs leading-relaxed">
            <p className="font-semibold text-amber-200">Manual Dispatcher Review Required</p>
            <p className="text-amber-100/90">
              {recommendation.manual_review_reason ??
                'Top candidate has unverified readiness or no verified hospital is eligible.'}
            </p>
          </div>
        </div>
      )}

      {/* Plan A / B / C cards */}
      <div className="grid grid-cols-1 gap-2.5 xl:grid-cols-3">
        {slots.map(({ label, key, candidate }) => {
          if (!candidate) {
            return (
              <div
                key={key}
                className="flex min-h-[210px] flex-col items-center justify-center rounded-xl border border-dashed border-[#223047] bg-[#0f172a]/50 p-4 text-center"
              >
                <span className="font-mono text-[10px] font-semibold tracking-wider text-slate-500 uppercase">
                  {label}
                </span>
                <p className="mt-1 text-xs text-slate-400">No eligible backup</p>
              </div>
            );
          }

          const freshness = candidateFreshness(candidate);
          const isSelected = selectedHospitalId === candidate.hospital_id;
          const isOverrideTarget = overriddenHospitalId === candidate.hospital_id;
          const isPlanA = key === 'A';
          const borderClass = isPlanA
            ? 'border-[#d4a64a]/65 shadow-[0_0_0_1px_rgba(212,166,74,0.18)]'
            : isSelected
              ? 'border-sky-400/55'
              : 'border-[#223047] hover:border-[#2e405e]';

          return (
            <article
              key={key}
              data-testid={`plan-${key.toLowerCase()}-card`}
              onClick={() => onSelectCandidate(candidate.hospital_id)}
              className={`flex cursor-pointer flex-col rounded-xl border bg-[#131c2e]/95 p-3.5 transition ${borderClass}`}
            >
              {/* Top row */}
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span
                      className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold tracking-wider uppercase ${
                        isPlanA
                          ? 'bg-[#d4a64a] text-[#090f1a]'
                          : 'bg-[#0b1322] text-slate-300 ring-1 ring-[#2e405e]'
                      }`}
                    >
                      {label}
                    </span>
                    <span className="font-mono text-sm font-bold text-white">
                      {candidate.hospital_id}
                    </span>
                    {isOverrideTarget && (
                      <span className="rounded border border-[#d4a64a]/50 bg-[#d4a64a]/15 px-1.5 py-0.5 font-mono text-[9px] font-semibold text-[#f0ca75]">
                        OVERRIDE
                      </span>
                    )}
                    {candidate.prealert_status && (
                      <span className="rounded border border-sky-500/35 bg-sky-500/12 px-1.5 py-0.5 font-mono text-[9px] text-sky-300">
                        {candidate.prealert_status}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 line-clamp-1 text-[11px] text-slate-400">
                    {candidate.display_name.replace(' (SIMULATED)', '')}
                  </p>
                </div>
                <StatusBadge state={freshness} compact />
              </div>

              {/* Primary metrics */}
              <div className="mt-3 grid grid-cols-3 gap-1.5 rounded-lg border border-[#223047] bg-[#0b1322] p-2">
                <div>
                  <span className="block text-[9px] tracking-wide text-slate-400 uppercase">
                    RA-T2T Est.
                  </span>
                  <span className="font-mono text-base font-bold text-[#f0ca75] tabular-nums">
                    {formatMinutes(candidate.risk_adjusted_t2t_minutes)}
                    <span className="ml-0.5 text-[10px] font-normal text-slate-400">m</span>
                  </span>
                </div>
                <div>
                  <span className="block text-[9px] tracking-wide text-slate-400 uppercase">
                    ETA Range
                  </span>
                  <span className="font-mono text-xs font-semibold text-white tabular-nums">
                    {candidate.eta_interval
                      ? `${formatMinutes(candidate.eta_interval.low)}–${formatMinutes(candidate.eta_interval.high)}`
                      : `${formatMinutes(candidate.eta_minutes)}`}
                    <span className="ml-0.5 text-[10px] font-normal text-slate-400">m</span>
                  </span>
                </div>
                <div>
                  <span className="block text-[9px] tracking-wide text-slate-400 uppercase">
                    Risk (heur.)
                  </span>
                  <span
                    className={`font-mono text-xs font-semibold tabular-nums ${
                      candidate.readiness_risk_heuristic >= 0.3
                        ? 'text-rose-300'
                        : candidate.readiness_risk_heuristic >= 0.16
                          ? 'text-amber-300'
                          : 'text-emerald-300'
                    }`}
                  >
                    {candidate.readiness_risk_heuristic.toFixed(2)}
                  </span>
                </div>
              </div>

              {/* Prep / queue micro line */}
              <div className="mt-2 flex items-center justify-between text-[10px] text-slate-400">
                <span className="inline-flex items-center gap-1 tabular-nums">
                  <Clock3 className="h-3 w-3 text-slate-500" aria-hidden="true" />
                  Prep {formatMinutes(candidate.prep_minutes)}m
                  {candidate.serial_queue_minutes > 0 && (
                    <span className="text-amber-300">
                      (incl. +{formatMinutes(candidate.serial_queue_minutes)}m queue)
                    </span>
                  )}
                </span>
                <span className="font-mono tabular-nums">
                  Redirect +{formatMinutes(candidate.redirect_cost_minutes)}m
                </span>
              </div>

              {/* Explanation */}
              <p className="mt-2 flex-1 text-[11px] leading-relaxed text-slate-300">
                {candidate.explanation}
              </p>

              {/* Manual confirmation flag */}
              {candidate.manual_confirmation_required && (
                <div className="mt-2 flex items-center gap-1.5 rounded border border-amber-500/40 bg-amber-500/12 px-2 py-1 text-[10px] font-medium text-amber-200">
                  <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
                  Manual confirmation required
                </div>
              )}

              {/* Actions */}
              <div
                className="mt-3 flex items-center gap-1.5 border-t border-[#223047] pt-2.5"
                onClick={(e) => e.stopPropagation()}
              >
                <button
                  type="button"
                  disabled={busyPreAlertHospitalId === candidate.hospital_id}
                  onClick={() => onSendPreAlert(candidate.hospital_id)}
                  className="inline-flex flex-1 items-center justify-center gap-1 rounded-md border border-[#2e405e] bg-[#0b1322] px-2 py-1.5 text-[11px] font-medium text-slate-100 transition hover:border-[#d4a64a]/50 hover:text-[#f0ca75] disabled:opacity-50"
                >
                  <BellRing className="h-3 w-3" aria-hidden="true" />
                  {busyPreAlertHospitalId === candidate.hospital_id
                    ? 'Sending...'
                    : candidate.prealert_status
                      ? 'Resend Alert'
                      : 'Pre-Alert'}
                </button>
                <button
                  type="button"
                  onClick={() => onRequestOverride(candidate.hospital_id)}
                  className="inline-flex items-center justify-center gap-1 rounded-md border border-[#2e405e] bg-transparent px-2.5 py-1.5 text-[11px] font-medium text-slate-300 transition hover:border-[#d4a64a]/50 hover:text-white"
                  title={`Log manual override to ${candidate.hospital_id}`}
                >
                  <Shuffle className="h-3 w-3" aria-hidden="true" />
                  Override
                </button>
              </div>
            </article>
          );
        })}
      </div>

      {/* Additional ranked candidates (e.g. stale-restricted 4th site like H1) */}
      {extraCandidates.length > 0 && (
        <div className="rounded-xl border border-amber-500/35 bg-[#131c2e]/85 px-3.5 py-2.5">
          <div className="mb-1.5 flex items-center justify-between">
            <h4 className="text-[11px] font-semibold tracking-wider text-amber-300 uppercase">
              Additional Ranked Candidates (Guardrail-Restricted / Reserve)
            </h4>
          </div>
          <div className="space-y-1.5">
            {extraCandidates.map((cand) => (
              <div
                key={cand.hospital_id}
                onClick={() => onSelectCandidate(cand.hospital_id)}
                className={`flex cursor-pointer flex-wrap items-center justify-between gap-2 rounded-lg border px-2.5 py-2 text-xs transition ${
                  selectedHospitalId === cand.hospital_id
                    ? 'border-[#d4a64a]/55 bg-[#172236]'
                    : 'border-[#223047] bg-[#0b1322] hover:border-[#2e405e]'
                }`}
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono font-bold text-white">{cand.hospital_id}</span>
                  <StatusBadge state={candidateFreshness(cand)} compact />
                  {cand.plan_a_restricted && (
                    <span className="rounded border border-amber-500/40 bg-amber-500/12 px-1.5 py-0.5 font-mono text-[9px] font-semibold text-amber-300 uppercase">
                      Plan-A Restricted
                    </span>
                  )}
                  <span className="text-[11px] text-slate-300">
                    ETA {formatMinutes(cand.eta_minutes)}m &bull; RA-T2T{' '}
                    {formatMinutes(cand.risk_adjusted_t2t_minutes)}m &bull; Risk (heur.){' '}
                    {cand.readiness_risk_heuristic.toFixed(2)}
                  </span>
                </div>
                <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                  <button
                    type="button"
                    disabled={busyPreAlertHospitalId === cand.hospital_id}
                    onClick={() => onSendPreAlert(cand.hospital_id)}
                    className="rounded border border-amber-500/40 bg-amber-500/10 px-2 py-1 text-[10px] font-medium text-amber-200 transition hover:bg-amber-500/20 disabled:opacity-50"
                  >
                    Ping Confirmation
                  </button>
                  <button
                    type="button"
                    onClick={() => onRequestOverride(cand.hospital_id)}
                    className="rounded border border-[#2e405e] px-2 py-1 text-[10px] font-medium text-slate-300 transition hover:text-white"
                  >
                    Override
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Engine warnings */}
      {recommendation.warnings.length > 0 && (
        <div className="space-y-1 rounded-lg border border-[#223047] bg-[#0b1322] px-3 py-2">
          {recommendation.warnings.map((w, idx) => (
            <p key={idx} className="flex items-start gap-1.5 text-[11px] text-amber-200/90">
              <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-amber-400" aria-hidden="true" />
              <span>{w}</span>
            </p>
          ))}
        </div>
      )}
    </div>
  );
}
