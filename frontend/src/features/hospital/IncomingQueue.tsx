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
  SENT: 'text-[#86bff0]',
  RECEIVED: 'text-cyan-300',
  ACCEPTED: 'text-[#5cd6a6]',
  PREPARING: 'text-[#e8c373]',
  READY: 'text-[#5cd6a6]',
  DECLINED: 'text-[#f0838b]',
  TIMED_OUT: 'text-[#f0b95a]',
};

export function IncomingQueue({
  hospitalId,
  prealerts,
  selectedIncidentId,
  onSelect,
}: IncomingQueueProps) {
  return (
    <section data-testid="incoming-queue">
      <div className="flex items-center justify-between border-b border-[#1e2a3d] bg-[#0e1522] px-3 py-2">
        <div className="flex items-center gap-1.5">
          <Inbox className="h-3.5 w-3.5 text-[#cfa048]" aria-hidden="true" />
          <h2 className="ops-section-label text-slate-200">Incoming Queue ({hospitalId})</h2>
        </div>
        <span className="font-mono text-[10px] text-slate-400 tabular-nums">
          {prealerts.length}
        </span>
      </div>

      {prealerts.length === 0 ? (
        <div className="px-3 py-6 text-center">
          <p className="text-xs font-medium text-slate-300">No incoming pre-alerts</p>
          <p className="mt-1 text-[10.5px] text-slate-500">
            Send a pre-alert from Dispatcher Console to {hospitalId} to populate this track board.
          </p>
        </div>
      ) : (
        <div className="divide-y divide-[#1a2437]">
          {prealerts.map((pa) => {
            const active = pa.incident_id === selectedIncidentId;
            const card = pa.handover_card ?? {};
            const pathway = String(card.pathway_id ?? 'CASE');
            const severity = String(card.severity ?? '').toUpperCase();
            const isCritical = severity === 'CRITICAL';
            const etaInterval = card.eta_interval as
              | { low?: number; high?: number; expected?: number }
              | undefined;
            const statusTone = STATUS_STYLE[pa.status.toUpperCase()] ?? 'text-slate-300';

            return (
              <button
                key={pa.incident_id}
                type="button"
                onClick={() => onSelect(pa.incident_id)}
                className={`w-full border-l-2 px-3 py-2.5 text-left transition ${
                  active
                    ? 'border-l-[#cfa048] bg-[#141d2d]'
                    : isCritical
                      ? 'border-l-[#df5e67] bg-[#0b111b] hover:bg-[#101827]'
                      : 'border-l-transparent bg-[#0b111b] hover:bg-[#101827]'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono text-xs font-bold text-white">
                      {pa.incident_id}
                    </span>
                    <span className="font-mono text-[9.5px] font-medium text-slate-400">
                      {pathway}
                    </span>
                    {isCritical && (
                      <span className="font-mono text-[8.5px] font-bold text-[#f0838b] uppercase">
                        ▲ CRIT
                      </span>
                    )}
                  </div>
                  <span className={`font-mono text-[9.5px] font-semibold uppercase ${statusTone}`}>
                    {pa.status}
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between font-mono text-[10px] text-slate-400 tabular-nums">
                  <span>
                    ETA{' '}
                    <strong className="text-slate-200">
                      {etaInterval?.low !== undefined && etaInterval?.high !== undefined
                        ? `${etaInterval.low}–${etaInterval.high}m`
                        : '—'}
                    </strong>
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
