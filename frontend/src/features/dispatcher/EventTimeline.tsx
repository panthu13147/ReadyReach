import { History } from 'lucide-react';
import { formatShortTime } from '../../services/format';
import type { OverrideRecord, TimelineEvent } from '../../types/api';

interface EventTimelineProps {
  events: TimelineEvent[];
  overrides: OverrideRecord[];
}

const TYPE_COLOR: Record<string, string> = {
  INCIDENT_CREATED: 'text-sky-300 bg-sky-500/15 border-sky-500/30',
  PREALERT_SENT: 'text-cyan-300 bg-cyan-500/15 border-cyan-500/30',
  HOSPITAL_RESPONSE: 'text-emerald-300 bg-emerald-500/15 border-emerald-500/30',
  CONFIRMATION_RESPONDED: 'text-amber-300 bg-amber-500/15 border-amber-500/30',
  MANUAL_OVERRIDE: 'text-[#f0ca75] bg-[#d4a64a]/15 border-[#d4a64a]/40',
  DIVERSION_UPDATED: 'text-rose-300 bg-rose-500/15 border-rose-500/30',
  PLAN_B_PROMOTED: 'text-[#f0ca75] bg-[#d4a64a]/15 border-[#d4a64a]/45',
};

export function EventTimeline({ events, overrides }: EventTimelineProps) {
  const ordered = [...events].reverse();

  return (
    <section
      data-testid="event-timeline"
      className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3.5 shadow-lg shadow-black/20"
    >
      <div className="mb-2.5 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <History className="h-3.5 w-3.5 text-[#f0ca75]" aria-hidden="true" />
          <h3 className="text-xs font-semibold tracking-wider text-white uppercase">
            Event Timeline &amp; Audit
          </h3>
        </div>
        <span className="rounded bg-[#0b1322] px-1.5 py-0.5 font-mono text-[10px] text-slate-400 tabular-nums">
          {events.length}
        </span>
      </div>

      {overrides.length > 0 && (
        <div className="mb-2.5 rounded-lg border border-[#d4a64a]/35 bg-[#d4a64a]/8 px-2.5 py-2 text-[11px] text-[#f5dda4]">
          <p className="font-semibold">
            Logged Override: {overrides[0].target_hospital_id}{' '}
            <span className="font-normal text-slate-300">
              (engine Plan A was {overrides[0].engine_plan_a_id ?? 'NONE'})
            </span>
          </p>
          <p className="mt-0.5 text-[10px] text-slate-200">&ldquo;{overrides[0].reason}&rdquo;</p>
        </div>
      )}

      {ordered.length === 0 ? (
        <p className="py-3 text-center text-xs text-slate-500">
          No events recorded for this incident yet.
        </p>
      ) : (
        <ol className="max-h-60 space-y-2 overflow-y-auto pr-1">
          {ordered.map((evt) => {
            const pill =
              TYPE_COLOR[evt.event_type] ?? 'text-slate-300 bg-slate-800 border-slate-700';
            return (
              <li
                key={evt.event_id}
                className="rounded-lg border border-[#223047] bg-[#0b1322] px-2.5 py-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <span className={`rounded border px-1.5 py-0.5 font-mono text-[9px] font-semibold ${pill}`}>
                    {evt.event_type}
                  </span>
                  <span className="font-mono text-[10px] text-slate-400 tabular-nums">
                    {formatShortTime(evt.sim_now)}
                  </span>
                </div>
                <p className="mt-1 text-[11px] leading-snug text-slate-200">{evt.summary}</p>
                <p className="mt-0.5 font-mono text-[9.5px] text-slate-500">
                  Actor: {evt.actor_role}
                </p>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
