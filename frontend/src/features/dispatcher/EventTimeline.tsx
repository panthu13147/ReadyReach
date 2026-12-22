import { History } from 'lucide-react';
import { formatShortTime } from '../../services/format';
import type { OverrideRecord, TimelineEvent } from '../../types/api';

interface EventTimelineProps {
  events: TimelineEvent[];
  overrides: OverrideRecord[];
}

const DOT_COLOR: Record<string, string> = {
  INCIDENT_CREATED: 'bg-[#569cd6]',
  PREALERT_SENT: 'bg-cyan-400',
  HOSPITAL_RESPONSE: 'bg-[#34b887]',
  CONFIRMATION_RESPONDED: 'bg-[#d99b38]',
  MANUAL_OVERRIDE: 'bg-[#cfa048]',
  DIVERSION_UPDATED: 'bg-[#df5e67]',
  PLAN_B_PROMOTED: 'bg-[#e8c373]',
  FLOOD_TOGGLED: 'bg-[#df5e67]',
  TRAFFIC_UPDATED: 'bg-[#d99b38]',
};

export function EventTimeline({ events, overrides }: EventTimelineProps) {
  const ordered = [...events].reverse();

  return (
    <section data-testid="event-timeline" className="px-3.5 py-2.5">
      <div className="mb-2 flex items-center justify-between">
        <div className="flex items-center gap-1.5">
          <History className="h-3.5 w-3.5 text-[#cfa048]" aria-hidden="true" />
          <h3 className="ops-section-label text-slate-200">Audit Timeline</h3>
        </div>
        <span className="font-mono text-[10px] text-slate-500 tabular-nums">{events.length}</span>
      </div>

      {overrides.length > 0 && (
        <div className="mb-2 border-l-2 border-[#cfa048] bg-[#14171d] px-2.5 py-1.5 text-[10.5px]">
          <p className="font-medium text-[#e8c373]">
            Override logged: {overrides[0].target_hospital_id}{' '}
            <span className="font-normal text-slate-400">
              (engine Plan A: {overrides[0].engine_plan_a_id ?? 'NONE'})
            </span>
          </p>
          <p className="mt-0.5 text-[10px] text-slate-300">&ldquo;{overrides[0].reason}&rdquo;</p>
        </div>
      )}

      {ordered.length === 0 ? (
        <p className="py-2 text-[11px] text-slate-500">No events recorded yet.</p>
      ) : (
        <ol className="relative max-h-[260px] space-y-2 overflow-y-auto pl-3 pr-1 before:absolute before:top-1 before:bottom-1 before:left-[3px] before:w-px before:bg-[#1e2a3d]">
          {ordered.map((evt) => {
            const dot = DOT_COLOR[evt.event_type] ?? 'bg-slate-500';
            return (
              <li key={evt.event_id} className="relative pb-0.5">
                <span
                  className={`absolute top-1.5 -left-[12px] h-1.5 w-1.5 rounded-full ${dot}`}
                  aria-hidden="true"
                />
                <div className="flex items-baseline justify-between gap-2">
                  <span className="font-mono text-[9.5px] font-semibold tracking-wide text-slate-300">
                    {evt.event_type}
                  </span>
                  <span className="shrink-0 font-mono text-[9.5px] text-slate-400 tabular-nums">
                    {formatShortTime(evt.sim_now)}
                  </span>
                </div>
                <p className="mt-0.5 text-[10.5px] leading-snug text-slate-200">{evt.summary}</p>
                <p className="font-mono text-[9px] text-slate-400">{evt.actor_role}</p>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
