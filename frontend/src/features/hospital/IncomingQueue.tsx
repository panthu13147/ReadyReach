import { Inbox } from 'lucide-react';
import { formatShortTime } from '../../services/format';
import type { PreAlertSummaryView } from '../../types/api';

interface IncomingQueueProps {
  hospitalId: string;
  prealerts: PreAlertSummaryView[];
  selectedIncidentId: string | null;
  onSelect: (incidentId: string) => void;
}

const STATUS_STYLE: Record<string, string> = {
  SENT: 'border-sky-500/40 bg-sky-500/12 text-sky-300',
  RECEIVED: 'border-cyan-500/40 bg-cyan-500/12 text-cyan-200',
  ACCEPTED: 'border-emerald-500/40 bg-emerald-500/12 text-emerald-300',
  PREPARING: 'border-[#d4a64a]/50 bg-[#d4a64a]/15 text-[#f0ca75]',
  READY: 'border-emerald-400/60 bg-emerald-500/20 text-emerald-200',
  DECLINED: 'border-rose-500/40 bg-rose-500/15 text-rose-300',
  TIMED_OUT: 'border-amber-500/45 bg-amber-500/15 text-amber-300',
};

export function IncomingQueue({
  hospitalId,
  prealerts,
  selectedIncidentId,
  onSelect,
}: IncomingQueueProps) {
  return (
    <section
      data-testid="incoming-queue"
      className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3.5 shadow-lg shadow-black/20"
    >
      <div className="mb-2.5 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Inbox className="h-4 w-4 text-[#f0ca75]" aria-hidden="true" />
          <h2 className="text-xs font-semibold tracking-wider text-white uppercase">
            Incoming Queue ({hospitalId})
          </h2>
        </div>
        <span className="rounded bg-[#090f1a] px-1.5 py-0.5 font-mono text-[10px] text-slate-300 tabular-nums">
          {prealerts.length}
        </span>
      </div>

      {prealerts.length === 0 ? (
        <div className="rounded-lg border border-dashed border-[#2e405e] bg-[#0b1322] px-3 py-5 text-center">
          <p className="text-xs font-medium text-slate-300">No incoming pre-alerts</p>
          <p className="mt-1 text-[11px] text-slate-500">
            Send a pre-alert from Dispatcher Console to {hospitalId} to populate this queue.
          </p>
        </div>
      ) : (
        <div className="space-y-1.5">
          {prealerts.map((pa) => {
            const active = pa.incident_id === selectedIncidentId;
            const card = pa.handover_card ?? {};
            const pathway = String(card.pathway_id ?? 'CASE');
            const etaInterval = card.eta_interval as
              | { low?: number; high?: number; expected?: number }
              | undefined;
            const badgeStyle =
              STATUS_STYLE[pa.status.toUpperCase()] ??
              'border-slate-600 bg-slate-800 text-slate-300';
            return (
              <button
                key={pa.incident_id}
                type="button"
                onClick={() => onSelect(pa.incident_id)}
                className={`w-full rounded-lg border px-3 py-2.5 text-left transition ${
                  active
                    ? 'border-[#d4a64a]/65 bg-[#d4a64a]/10'
                    : 'border-[#223047] bg-[#0b1322] hover:border-[#2e405e] hover:bg-[#172236]'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono text-xs font-bold text-white">
                      {pa.incident_id}
                    </span>
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[9px] font-semibold text-slate-300">
                      {pathway}
                    </span>
                  </div>
                  <span
                    className={`rounded border px-1.5 py-0.5 font-mono text-[9px] font-semibold uppercase ${badgeStyle}`}
                  >
                    {pa.status}
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between text-[10px] text-slate-400 tabular-nums">
                  <span>
                    ETA{' '}
                    {etaInterval?.low !== undefined && etaInterval?.high !== undefined
                      ? `${etaInterval.low}–${etaInterval.high}m`
                      : '—'}
                  </span>
                  <span>{formatShortTime(pa.updated_at)}</span>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}
