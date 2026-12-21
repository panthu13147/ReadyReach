import { AlertTriangle, CheckCircle2, HelpCircle, XCircle } from 'lucide-react';
import type { FreshnessState } from '../types/api';

const STYLES: Record<
  FreshnessState,
  { text: string; bg: string; border: string; label: string; Icon: typeof CheckCircle2 }
> = {
  VERIFIED: {
    text: 'text-[#5cd6a6]',
    bg: 'bg-[#34b887]/10',
    border: 'border-[#34b887]/35',
    label: 'Verified',
    Icon: CheckCircle2,
  },
  STALE: {
    text: 'text-[#f0b95a]',
    bg: 'bg-[#d99b38]/12',
    border: 'border-[#d99b38]/40',
    label: 'Stale',
    Icon: AlertTriangle,
  },
  UNKNOWN: {
    text: 'text-[#e8c373]',
    bg: 'bg-[#d99b38]/10',
    border: 'border-[#d99b38]/35',
    label: 'Unknown',
    Icon: HelpCircle,
  },
  UNAVAILABLE: {
    text: 'text-[#f0838b]',
    bg: 'bg-[#df5e67]/12',
    border: 'border-[#df5e67]/40',
    label: 'Unavailable',
    Icon: XCircle,
  },
};

export function StatusBadge({
  state,
  label,
  compact = false,
}: {
  state: FreshnessState;
  label?: string;
  compact?: boolean;
}) {
  const { text, bg, border, label: defaultLabel, Icon } = STYLES[state];
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1 rounded-[3px] border font-mono font-medium tracking-[0.04em] uppercase whitespace-nowrap ${
        compact ? 'px-1.5 py-[2px] text-[9.5px]' : 'px-2 py-0.5 text-[10.5px]'
      } ${text} ${bg} ${border}`}
    >
      <Icon className={compact ? 'h-2.5 w-2.5' : 'h-3 w-3'} aria-hidden="true" />
      <span>{label ?? defaultLabel}</span>
    </span>
  );
}
