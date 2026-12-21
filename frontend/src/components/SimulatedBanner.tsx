import { FlaskConical } from 'lucide-react';

export function SimulatedBadge({ compact = false }: { compact?: boolean }) {
  return (
    <span
      data-testid="simulated-badge"
      className={`inline-flex shrink-0 items-center gap-1 rounded-[3px] border border-[#cfa048]/45 bg-[#cfa048]/10 font-mono font-semibold tracking-[0.06em] text-[#e8c373] uppercase whitespace-nowrap ${
        compact ? 'px-1.5 py-[2px] text-[9.5px]' : 'px-2 py-0.5 text-[10.5px]'
      }`}
    >
      <FlaskConical className={compact ? 'h-2.5 w-2.5' : 'h-3 w-3'} aria-hidden="true" />
      <span>SIMULATED DATA</span>
    </span>
  );
}
