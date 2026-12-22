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

const CONF_TONE: Record<string, string> = {
  PENDING: 'text-[#f0b95a]',
  CONFIRMED: 'text-[#5cd6a6]',
  UNAVAILABLE: 'text-[#f0838b]',
  TIMED_OUT: 'text-[#f0b95a]',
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
    <section data-testid="confirmation-inbox">
      <div className="border-b border-[#1e2a3d] bg-[#0e1522] px-3 py-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5">
            <Bell className="h-3.5 w-3.5 text-[#d99b38]" aria-hidden="true" />
            <h2 className="ops-section-label text-slate-200">Confirmations ({hospitalId})</h2>
          </div>
          <span
            className={`font-mono text-[10px] tabular-nums ${
              pendingCount > 0 ? 'font-semibold text-[#f0b95a]' : 'text-slate-400'
            }`}
          >
            {pendingCount} pending
          </span>
        </div>
        <p className="mt-0.5 text-[9.5px] text-slate-400">
          Stale-resource pings only &mdash; separate from patient handover.
        </p>
      </div>

      {confirmations.length === 0 ? (
        <p className="px-3 py-5 text-center text-[11px] text-slate-500">
          No stale-resource confirmation requests.
        </p>
      ) : (
        <div className="divide-y divide-[#1a2437]">
          {confirmations.map((req) => (
            <div
              key={req.request_id}
              className={`border-l-2 px-3 py-2.5 ${
                req.status === 'PENDING' ? 'border-l-[#d99b38] bg-[#14120c]' : 'border-l-transparent'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <span className="text-[11.5px] font-semibold text-white">
                    {humanizeKey(req.resource_id)}
                  </span>
                  <span className="ml-1.5 font-mono text-[9.5px] text-slate-400">
                    {req.incident_id}
                  </span>
                </div>
                <span
                  className={`font-mono text-[9.5px] font-semibold uppercase ${
                    CONF_TONE[req.status] ?? 'text-slate-300'
                  }`}
                >
                  {req.status}
                </span>
              </div>

              <p className="mt-0.5 font-mono text-[9.5px] text-slate-500 tabular-nums">
                Req {formatShortTime(req.requested_at)}
                {req.responded_at ? ` • Resp ${formatShortTime(req.responded_at)}` : ''}
              </p>

              {req.status === 'TIMED_OUT' && (
                <p className="mt-1 flex items-center gap-1 text-[10px] text-[#f0b95a]">
                  <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
                  Manual phone confirmation required — stale state preserved.
                </p>
              )}

              {req.status === 'PENDING' && (
                <div className="mt-2 grid grid-cols-3 gap-1">
                  <button
                    type="button"
                    disabled={busyId === req.request_id}
                    onClick={() => onConfirmAvailable(req)}
                    className="inline-flex items-center justify-center gap-1 rounded-[2px] border border-[#34b887]/45 bg-[#34b887]/12 px-1.5 py-1 text-[10px] font-semibold text-[#5cd6a6] transition hover:bg-[#34b887]/22 disabled:opacity-50"
                  >
                    <Check className="h-3 w-3" aria-hidden="true" />
                    Confirm
                  </button>
                  <button
                    type="button"
                    disabled={busyId === req.request_id}
                    onClick={() => onRequestUnavailable(req)}
                    className="inline-flex items-center justify-center gap-1 rounded-[2px] border border-[#df5e67]/45 bg-[#df5e67]/12 px-1.5 py-1 text-[10px] font-semibold text-[#f0838b] transition hover:bg-[#df5e67]/22 disabled:opacity-50"
                  >
                    <X className="h-3 w-3" aria-hidden="true" />
                    Unavail.
                  </button>
                  <button
                    type="button"
                    disabled={busyId === req.request_id}
                    onClick={() => onTimeout(req)}
                    className="inline-flex items-center justify-center gap-1 rounded-[2px] border border-[#d99b38]/45 bg-[#d99b38]/10 px-1.5 py-1 text-[10px] font-medium text-[#f0b95a] transition hover:bg-[#d99b38]/20 disabled:opacity-50"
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
