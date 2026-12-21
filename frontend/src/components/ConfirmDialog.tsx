import { useEffect, useState } from 'react';
import { AlertTriangle, X } from 'lucide-react';

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel: string;
  requireReason?: boolean;
  reasonLabel?: string;
  reasonPlaceholder?: string;
  tone?: 'gold' | 'danger';
  busy?: boolean;
  children?: React.ReactNode;
  onCancel: () => void;
  onConfirm: (reason: string) => void;
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel,
  requireReason = false,
  reasonLabel = 'Justification (required)',
  reasonPlaceholder = 'Enter operational reason (min 3 characters)...',
  tone = 'gold',
  busy = false,
  children,
  onCancel,
  onConfirm,
}: ConfirmDialogProps) {
  const [reason, setReason] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setReason('');
      setError(null);
    }
  }, [open]);

  if (!open) return null;

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = reason.trim();
    if (requireReason && trimmed.length < 3) {
      setError('Please enter at least 3 characters explaining this override.');
      return;
    }
    setError(null);
    onConfirm(trimmed);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
    >
      <form
        onSubmit={submit}
        className="w-full max-w-lg rounded-xl border border-[#2e405e] bg-[#0f172a] shadow-2xl shadow-black/60"
      >
        <div className="flex items-start justify-between border-b border-[#223047] px-5 py-4">
          <div className="flex items-start gap-3">
            <div
              className={`mt-0.5 rounded-lg p-2 ${
                tone === 'danger'
                  ? 'bg-rose-500/15 text-rose-300'
                  : 'bg-[#d4a64a]/15 text-[#f0ca75]'
              }`}
            >
              <AlertTriangle className="h-4 w-4" aria-hidden="true" />
            </div>
            <div>
              <h2 id="confirm-dialog-title" className="text-base font-semibold text-white">
                {title}
              </h2>
              <p className="mt-1 text-xs leading-relaxed text-slate-300">{description}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onCancel}
            className="rounded-md p-1 text-slate-400 transition hover:bg-slate-800 hover:text-white"
            aria-label="Close dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4 px-5 py-4">
          {children}
          {requireReason && (
            <div>
              <label
                htmlFor="confirm-reason-input"
                className="mb-1.5 block text-xs font-medium text-slate-300"
              >
                {reasonLabel}
              </label>
              <textarea
                id="confirm-reason-input"
                rows={3}
                value={reason}
                onChange={(e) => {
                  setReason(e.target.value);
                  if (error) setError(null);
                }}
                placeholder={reasonPlaceholder}
                className="w-full rounded-lg border border-[#2e405e] bg-[#090f1a] px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-[#d4a64a] focus:outline-none focus:ring-1 focus:ring-[#d4a64a]"
              />
              {error && <p className="mt-1.5 text-xs text-rose-300">{error}</p>}
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2.5 border-t border-[#223047] px-5 py-3">
          <button
            type="button"
            onClick={onCancel}
            disabled={busy}
            className="rounded-lg border border-[#2e405e] bg-transparent px-3.5 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-800 disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={busy}
            className={`rounded-lg px-4 py-1.5 text-xs font-semibold transition disabled:opacity-50 ${
              tone === 'danger'
                ? 'bg-rose-600 text-white hover:bg-rose-500'
                : 'bg-[#d4a64a] text-[#090f1a] hover:bg-[#e2b85f]'
            }`}
          >
            {busy ? 'Recording...' : confirmLabel}
          </button>
        </div>
      </form>
    </div>
  );
}
