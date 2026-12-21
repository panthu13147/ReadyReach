import { FlaskConical } from 'lucide-react';

export function SimulatedBadge({ compact = false }: { compact?: boolean }) {
  return (
    <span
      data-testid="simulated-badge"
      className={`inline-flex items-center gap-1.5 rounded-md border border-[#d4a64a]/50 bg-[#d4a64a]/12 font-mono font-semibold tracking-wider text-[#f0ca75] uppercase ${
        compact ? 'px-2 py-0.5 text-[10px]' : 'px-2.5 py-1 text-[11px]'
      }`}
    >
      <FlaskConical className={compact ? 'h-3 w-3' : 'h-3.5 w-3.5'} aria-hidden="true" />
      SIMULATED DATA
    </span>
  );
}
