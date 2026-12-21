import { AlertOctagon, Inbox, Loader2, RefreshCw } from 'lucide-react';

export function LoadingState({ label = 'Loading backend state...' }: { label?: string }) {
  return (
    <div
      className="flex items-center justify-center gap-2.5 border border-[#1e2a3d] bg-[#0b111b] px-5 py-8 text-center"
      role="status"
    >
      <Loader2 className="h-4 w-4 animate-spin text-[#cfa048]" aria-hidden="true" />
      <p className="font-mono text-xs text-slate-300">{label}</p>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 border border-dashed border-[#2c3c56] bg-[#0b111b] px-6 py-10 text-center">
      <Inbox className="h-5 w-5 text-slate-500" aria-hidden="true" />
      <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
      <p className="max-w-md text-xs leading-relaxed text-slate-400">{description}</p>
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function ErrorState({
  title = 'Backend Error',
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex items-center justify-between gap-4 border-y border-l-2 border-[#1e2a3d] border-l-[#df5e67] bg-[#1a1218] px-3.5 py-2.5 text-rose-100"
    >
      <div className="flex items-start gap-2.5">
        <AlertOctagon className="mt-0.5 h-4 w-4 shrink-0 text-[#f0838b]" aria-hidden="true" />
        <div>
          <p className="text-xs font-semibold text-white">{title}</p>
          <p className="mt-0.5 text-[11.5px] text-rose-200/90">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-[3px] border border-[#df5e67]/45 bg-[#df5e67]/15 px-2.5 py-1 text-[11px] font-medium text-rose-100 transition hover:bg-[#df5e67]/25"
        >
          <RefreshCw className="h-3 w-3" aria-hidden="true" />
          Retry
        </button>
      )}
    </div>
  );
}
