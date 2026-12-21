import { Ban, CheckCircle2 } from 'lucide-react';

interface ExcludedPanelProps {
  excluded: Record<string, string[]>;
}

export function ExcludedPanel({ excluded }: ExcludedPanelProps) {
  const entries = Object.entries(excluded);

  return (
    <section
      data-testid="excluded-hospitals-panel"
      className="flex flex-wrap items-center justify-between gap-2 border border-[#1e2a3d] bg-[#0b111b] px-3 py-2"
    >
      <div className="flex items-center gap-2">
        {entries.length === 0 ? (
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[#34b887]" aria-hidden="true" />
        ) : (
          <Ban className="h-3.5 w-3.5 shrink-0 text-[#df5e67]" aria-hidden="true" />
        )}
        <h3 className="ops-section-label text-slate-300">Excluded Hospitals</h3>
        <span className="font-mono text-[10px] text-slate-500 tabular-nums">
          ({entries.length})
        </span>
      </div>

      {entries.length === 0 ? (
        <span className="text-[11px] text-[#5cd6a6]">
          None — all four hospitals currently eligible or in reserve.
        </span>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          {entries.map(([hid, reasons]) => (
            <div
              key={hid}
              className="flex items-center gap-1.5 border-l-2 border-[#df5e67] bg-[#1a1218] px-2 py-0.5 text-[10.5px]"
            >
              <span className="font-mono font-bold text-[#f0838b]">{hid}</span>
              <span className="text-rose-100/90">{reasons.join('; ')}</span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
