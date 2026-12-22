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

  const topIds = new Set(slots.map((s) => s.candidate?.hospital_id).filter(Boolean));
  const extraCandidates = recommendation.ranked_candidates.filter(
    (c) => !topIds.has(c.hospital_id),
  );

  return (
    <div className="space-y-2">
      {/* Manual dispatcher review guardrail */}
      {recommendation.manual_dispatcher_review_required && (
        <div
          role="alert"
          className="flex items-start gap-2 border-y border-l-2 border-[#1e2a3d] border-l-[#d99b38] bg-[#1e170c] px-3 py-2 text-amber-100"
        >
          <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#f0b95a]" aria-hidden="true" />
          <div className="text-[11.5px] leading-snug">
            <strong className="font-semibold text-[#f0b95a]">Manual Dispatcher Review Required:</strong>{' '}
            <span>
              {recommendation.manual_review_reason ??
                'Top candidate has unverified readiness or no verified hospital is eligible.'}
            </span>
          </div>
        </div>
      )}

      {/* Architectural Plan A / B / C horizontal decision matrix */}
      <div className="grid grid-cols-1 divide-y divide-[#1e2a3d] border border-[#1e2a3d] bg-[#0b111b] md:grid-cols-3 md:divide-x md:divide-y-0">
        {slots.map(({ label, key, candidate }) => {
          if (!candidate) {
            return (
              <div
                key={key}
                className="flex min-h-[145px] flex-col items-center justify-center bg-[#090e16] p-3 text-center"
              >
                <span className="font-mono text-[9.5px] font-semibold tracking-wider text-slate-500 uppercase">
                  {label}
                </span>
                <p className="mt-1 text-[11px] text-slate-500">No eligible backup</p>
              </div>
            );
          }

          const freshness = candidateFreshness(candidate);
          const isSelected = selectedHospitalId === candidate.hospital_id;
          const isOverrideTarget = overriddenHospitalId === candidate.hospital_id;
          const isPlanA = key === 'A';

          const accentTop = isPlanA
            ? 'border-t-2 border-t-[#cfa048] bg-[#101827]'
            : isSelected
              ? 'border-t-2 border-t-[#569cd6] bg-[#0e1523]'
              : 'border-t-2 border-t-transparent bg-[#0b111b] hover:bg-[#0f1623]';

          return (
            <article
              key={key}
              data-testid={`plan-${key.toLowerCase()}-card`}
              onClick={() => onSelectCandidate(candidate.hospital_id)}
              className={`flex cursor-pointer flex-col p-3 transition ${accentTop}`}
            >
              {/* Header line */}
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span
                      className={`font-mono text-[9.5px] font-bold tracking-[0.06em] uppercase ${
                        isPlanA ? 'text-[#e8c373]' : 'text-slate-400'
                      }`}
                    >
                      {label}
                    </span>
                    <span className="font-mono text-[14px] font-bold text-white">
                      {candidate.hospital_id}
                    </span>
                    {isOverrideTarget && (
                      <span className="rounded-[2px] border border-[#cfa048]/50 bg-[#cfa048]/12 px-1 py-[1px] font-mono text-[8.5px] font-semibold text-[#e8c373]">
                        OVR
                      </span>
                    )}
                    {candidate.prealert_status && (
                      <span className="rounded-[2px] border border-[#569cd6]/40 bg-[#569cd6]/10 px-1 py-[1px] font-mono text-[8.5px] text-[#86bff0]">
                        {candidate.prealert_status}
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 truncate text-[10.5px] text-slate-400">
                    {candidate.display_name.replace(' (SIMULATED)', '')}
                  </p>
                </div>
                <StatusBadge state={freshness} compact />
              </div>

              {/* Tabular inline metrics — zero nested box soup */}
              <div className="mt-2.5 grid grid-cols-3 divide-x divide-[#1e2a3d] border-y border-[#1e2a3d] py-1.5">
                <div className="pr-2">
                  <span className="block text-[9px] tracking-[0.05em] text-slate-400 uppercase">
                    RA-T2T
                  </span>
                  <span
                    className={`font-mono text-[15px] font-bold tabular-nums ${
                      isPlanA ? 'text-[#e8c373]' : 'text-slate-100'
                    }`}
                  >
                    {formatMinutes(candidate.risk_adjusted_t2t_minutes)}
                    <span className="ml-0.5 text-[9.5px] font-normal text-slate-500">m</span>
                  </span>
                </div>
                <div className="px-2">
                  <span className="block text-[9px] tracking-[0.05em] text-slate-400 uppercase">
                    ETA Range
                  </span>
                  <span className="font-mono text-[12px] font-semibold text-white tabular-nums">
                    {candidate.eta_interval
                      ? `${formatMinutes(candidate.eta_interval.low)}–${formatMinutes(candidate.eta_interval.high)}`
                      : `${formatMinutes(candidate.eta_minutes)}`}
                    <span className="ml-0.5 text-[9.5px] font-normal text-slate-500">m</span>
                  </span>
                </div>
                <div className="pl-2">
                  <span className="block text-[9px] tracking-[0.05em] text-slate-400 uppercase">
                    Risk (h.)
                  </span>
                  <span
                    className={`font-mono text-[12px] font-semibold tabular-nums ${
                      candidate.readiness_risk_heuristic >= 0.3
                        ? 'text-[#f0838b]'
                        : candidate.readiness_risk_heuristic >= 0.16
                          ? 'text-[#f0b95a]'
                          : 'text-[#5cd6a6]'
                    }`}
                  >
                    {candidate.readiness_risk_heuristic.toFixed(2)}
                  </span>
                </div>
              </div>

              {/* Prep / Queue / Explanation */}
              <div className="mt-1.5 flex items-center justify-between font-mono text-[9.5px] text-slate-400 tabular-nums">
                <span className="inline-flex items-center gap-1">
                  <Clock3 className="h-2.5 w-2.5 text-slate-500" aria-hidden="true" />
                  Prep {formatMinutes(candidate.prep_minutes)}m
                  {candidate.serial_queue_minutes > 0 && (
                    <span className="text-[#f0b95a]">
                      (+{formatMinutes(candidate.serial_queue_minutes)}m Q)
                    </span>
                  )}
                </span>
                <span>Redir +{formatMinutes(candidate.redirect_cost_minutes)}m</span>
              </div>

              <p className="mt-1.5 line-clamp-2 flex-1 text-[10.5px] leading-snug text-slate-300">
                {candidate.explanation}
              </p>

              {candidate.manual_confirmation_required && (
                <div className="mt-1.5 flex items-center gap-1 font-mono text-[9.5px] font-medium text-[#f0b95a]">
                  <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
                  Manual confirmation required
                </div>
              )}

              {/* Actions */}
              <div
                className="mt-2.5 flex items-center gap-1.5 pt-1"
                onClick={(e) => e.stopPropagation()}
              >
                <button
                  type="button"
                  disabled={busyPreAlertHospitalId === candidate.hospital_id}
                  onClick={() => onSendPreAlert(candidate.hospital_id)}
                  className={`inline-flex flex-1 items-center justify-center gap-1 rounded-[3px] border px-2 py-1 text-[10.5px] font-semibold transition disabled:opacity-50 ${
                    isPlanA
                      ? 'border-[#cfa048]/60 bg-[#cfa048]/12 text-[#e8c373] hover:bg-[#cfa048]/22'
                      : 'border-[#2c3c56] bg-[#101724] text-slate-200 hover:border-[#cfa048]/50 hover:text-white'
                  }`}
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
                  className="inline-flex items-center justify-center gap-1 rounded-[3px] border border-[#2c3c56] bg-transparent px-2 py-1 text-[10.5px] font-medium text-slate-300 transition hover:border-[#cfa048]/50 hover:text-white"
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

      {/* Reserve / Guardrail-restricted sites (e.g., H1 stale CT) */}
      {extraCandidates.length > 0 && (
        <div className="border border-[#1e2a3d] border-l-2 border-l-[#d99b38] bg-[#12141a]">
          {extraCandidates.map((cand) => (
            <div
              key={cand.hospital_id}
              onClick={() => onSelectCandidate(cand.hospital_id)}
              className={`flex cursor-pointer flex-wrap items-center justify-between gap-2 px-3 py-1.5 text-[11px] transition ${
                selectedHospitalId === cand.hospital_id ? 'bg-[#1a2232]' : 'hover:bg-[#161c28]'
              }`}
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-[9.5px] font-semibold tracking-wider text-[#f0b95a] uppercase">
                  Reserve
                </span>
                <span className="font-mono font-bold text-white">{cand.hospital_id}</span>
                <StatusBadge state={candidateFreshness(cand)} compact />
                {cand.plan_a_restricted && (
                  <span className="font-mono text-[9.5px] font-medium text-[#f0b95a] uppercase">
                    Plan-A Restricted
                  </span>
                )}
                <span className="font-mono text-[10.5px] text-slate-300 tabular-nums">
                  ETA {formatMinutes(cand.eta_minutes)}m &bull; RA-T2T{' '}
                  {formatMinutes(cand.risk_adjusted_t2t_minutes)}m &bull; Risk{' '}
                  {cand.readiness_risk_heuristic.toFixed(2)}
                </span>
              </div>
              <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                <button
                  type="button"
                  disabled={busyPreAlertHospitalId === cand.hospital_id}
                  onClick={() => onSendPreAlert(cand.hospital_id)}
                  title="Sends a pre-alert and stale-resource confirmation ping to this hospital"
                  className="rounded-[2px] border border-[#d99b38]/45 bg-[#d99b38]/12 px-2 py-[2px] text-[10px] font-medium text-[#f0b95a] transition hover:bg-[#d99b38]/22 disabled:opacity-50"
                >
                  Ping Confirm
                </button>
                <button
                  type="button"
                  onClick={() => onRequestOverride(cand.hospital_id)}
                  className="rounded-[2px] border border-[#2c3c56] px-2 py-[2px] text-[10px] font-medium text-slate-300 transition hover:text-white"
                >
                  Override
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Engine advisories */}
      {recommendation.warnings.length > 0 && (
        <div className="border-y border-l-2 border-[#1e2a3d] border-l-[#d99b38] bg-[#1a160e] px-3 py-1.5">
          {recommendation.warnings.map((w, idx) => (
            <p key={idx} className="flex items-start gap-1.5 text-[10.5px] text-amber-100">
              <AlertTriangle
                className="mt-0.5 h-3 w-3 shrink-0 text-[#f0b95a]"
                aria-hidden="true"
              />
              <span>{w}</span>
            </p>
          ))}
        </div>
      )}
    </div>
  );
}
