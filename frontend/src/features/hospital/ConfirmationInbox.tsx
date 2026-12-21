import { AlertTriangle, Bell, Check, Clock, X } from 'lucide-react';
import { formatShortTime, humanizeKey } from '../../services/format';
import type { ConfirmationRequestView } from '../../types/api';

interface ConfirmationInboxProps {
  hospitalId: string;
  confirmations: ConfirmationRequestView[];
  busyId: string | null;
  onConfirmAvailable: (req: ConfirmationRequestView) => void;
  onRequestUnavailable: (req: ConfirmationRequestView) => void;
  onTimeout: (req: ConfirmationRequestView) => void;
}

const CONF_BADGE: Record<string, string> = {
  PENDING: 'border-amber-500/45 bg-amber-500/15 text-amber-200',
  CONFIRMED: 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300',
  UNAVAILABLE: 'border-rose-500/40 bg-rose-500/15 text-rose-300',
  TIMED_OUT: 'border-amber-500/50 bg-amber-950/60 text-amber-300',
};

export function ConfirmationInbox({
  hospitalId,
  confirmations,
  busyId,
  onConfirmAvailable,
  onRequestUnavailable,
  onTimeout,
}: ConfirmationInboxProps) {
  const pendingCount = confirmations.filter((c) => c.status === 'PENDING').length;

  return (
    <section
      data-testid="confirmation-inbox"
      className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3.5 shadow-lg shadow-black/20"
    >
      <div className="mb-2.5 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Bell className="h-4 w-4 text-amber-400" aria-hidden="true" />
          <h2 className="text-xs font-semibold tracking-wider text-white uppercase">
            Confirmation Inbox ({hospitalId})
          </h2>
        </div>
        <span
          className={`rounded px-1.5 py-0.5 font-mono text-[10px] tabular-nums ${
            pendingCount > 0
              ? 'border border-amber-500/40 bg-amber-500/15 text-amber-200'
              : 'bg-[#090f1a] text-slate-400'
          }`}
        >
          {pendingCount} pending
        </span>
      </div>

      {confirmations.length === 0 ? (
        <p className="rounded-lg border border-dashed border-[#2e405e] bg-[#0b1322] px-3 py-4 text-center text-[11px] text-slate-500">
          No stale-resource confirmation requests for {hospitalId}.
        </p>
      ) : (
        <div className="space-y-2">
          {confirmations.map((req) => (
            <div
              key={req.request_id}
              className="rounded-lg border border-[#223047] bg-[#0b1322] p-2.5"
            >
              <div className="flex items-center justify-between gap-2">
                <div>
                  <span className="text-xs font-semibold text-white">
                    {humanizeKey(req.resource_id)}
                  </span>
                  <span className="ml-1.5 font-mono text-[10px] text-slate-400">
                    ({req.incident_id})
                  </span>
                </div>
                <span
                  className={`rounded border px-1.5 py-0.5 font-mono text-[9px] font-semibold uppercase ${
                    CONF_BADGE[req.status] ?? 'border-slate-600 text-slate-300'
                  }`}
                >
                  {req.status}
                </span>
              </div>

              <p className="mt-1 text-[10px] text-slate-400">
                Requested {formatShortTime(req.requested_at)}
                {req.responded_at ? ` • Responded ${formatShortTime(req.responded_at)}` : ''}
              </p>

              {req.status === 'TIMED_OUT' && (
                <p className="mt-1.5 flex items-center gap-1 text-[10px] font-medium text-amber-200">
                  <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
                  Manual phone confirmation required — stale state preserved.
                </p>
              )}

              {req.status === 'PENDING' && (
                <div className="mt-2 grid grid-cols-3 gap-1.5">
                  <button
                    type="button"
                    disabled={busyId === req.request_id}
                    onClick={() => onConfirmAvailable(req)}
                    className="inline-flex items-center justify-center gap-1 rounded border border-emerald-500/45 bg-emerald-500/15 px-1.5 py-1 text-[10px] font-semibold text-emerald-200 transition hover:bg-emerald-500/25 disabled:opacity-50"
                  >
                    <Check className="h-3 w-3" aria-hidden="true" />
                    Confirm
                  </button>
                  <button
                    type="button"
                    disabled={busyId === req.request_id}
                    onClick={() => onRequestUnavailable(req)}
                    className="inline-flex items-center justify-center gap-1 rounded border border-rose-500/45 bg-rose-500/15 px-1.5 py-1 text-[10px] font-semibold text-rose-200 transition hover:bg-rose-500/25 disabled:opacity-50"
                  >
                    <X className="h-3 w-3" aria-hidden="true" />
                    Unavail.
                  </button>
                  <button
                    type="button"
                    disabled={busyId === req.request_id}
                    onClick={() => onTimeout(req)}
                    className="inline-flex items-center justify-center gap-1 rounded border border-amber-500/45 bg-amber-500/12 px-1.5 py-1 text-[10px] font-medium text-amber-200 transition hover:bg-amber-500/22 disabled:opacity-50"
                  >
                    <Clock className="h-3 w-3" aria-hidden="true" />
                    No Resp.
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
