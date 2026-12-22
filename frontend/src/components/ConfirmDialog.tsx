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
      className="fixed inset-0 z-[1200] flex items-center justify-center bg-[#04070c]/80 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
    >
      <form
        onSubmit={submit}
        className={`w-full max-w-lg border border-[#2c3c56] border-t-2 bg-[#0f1623] ${
          tone === 'danger' ? 'border-t-[#df5e67]' : 'border-t-[#cfa048]'
        }`}
      >
        <div className="flex items-start justify-between border-b border-[#1e2a3d] px-4 py-3.5">
          <div className="flex items-start gap-2.5">
            <AlertTriangle
              className={`mt-0.5 h-4 w-4 shrink-0 ${
                tone === 'danger' ? 'text-[#f0838b]' : 'text-[#e8c373]'
              }`}
              aria-hidden="true"
            />
            <div>
              <h2 id="confirm-dialog-title" className="text-sm font-semibold text-white">
                {title}
              </h2>
              <p className="mt-1 text-xs leading-relaxed text-slate-300">{description}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onCancel}
            className="rounded-[3px] p-1 text-slate-400 transition hover:bg-[#1a2437] hover:text-white"
            aria-label="Close dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-3 px-4 py-3.5">
          {children}
          {requireReason && (
            <div>
              <label
                htmlFor="confirm-reason-input"
                className="mb-1 block text-[11px] font-medium text-slate-300"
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
                className="ops-control w-full px-2.5 py-2 text-xs placeholder:text-slate-500"
              />
              {error && <p className="mt-1 text-[11px] text-[#f0838b]">{error}</p>}
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2 border-t border-[#1e2a3d] bg-[#0b111b] px-4 py-2.5">
          <button
            type="button"
            onClick={onCancel}
            disabled={busy}
            className="rounded-[3px] border border-[#2c3c56] bg-transparent px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-[#1a2437] disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={busy}
            className={`rounded-[3px] px-3.5 py-1.5 text-xs font-semibold transition disabled:opacity-50 ${
              tone === 'danger'
                ? 'bg-[#c94a54] text-white hover:bg-[#d85963]'
                : 'bg-[#cfa048] text-[#070b12] hover:bg-[#deb35d]'
            }`}
          >
            {busy ? 'Recording...' : confirmLabel}
          </button>
        </div>
      </form>
    </div>
  );
}
