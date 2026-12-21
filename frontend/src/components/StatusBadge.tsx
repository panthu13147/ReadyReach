import type { FreshnessState } from '../types/api';

const STYLES: Record<FreshnessState, { bg: string; dot: string; label: string }> = {
  VERIFIED: {
    bg: 'bg-emerald-500/12 text-emerald-300 border-emerald-500/35',
    dot: 'bg-emerald-400',
    label: 'Verified',
  },
  STALE: {
    bg: 'bg-amber-500/14 text-amber-300 border-amber-500/40',
    dot: 'bg-amber-400',
    label: 'Stale',
  },
  UNKNOWN: {
    bg: 'bg-amber-500/14 text-amber-200 border-amber-400/40',
    dot: 'bg-amber-300',
    label: 'Unknown',
  },
  UNAVAILABLE: {
    bg: 'bg-rose-500/14 text-rose-300 border-rose-500/40',
    dot: 'bg-rose-400',
    label: 'Unavailable',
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
  const style = STYLES[state];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-medium tracking-wide uppercase ${
        compact ? 'px-2 py-0.5 text-[10px]' : 'px-2.5 py-0.5 text-[11px]'
      } ${style.bg}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} aria-hidden="true" />
      {label ?? style.label}
    </span>
  );
}
