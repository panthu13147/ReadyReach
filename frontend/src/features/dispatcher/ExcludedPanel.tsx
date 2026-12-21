import { Ban, CheckCircle2 } from 'lucide-react';

interface ExcludedPanelProps {
  excluded: Record<string, string[]>;
}

export function ExcludedPanel({ excluded }: ExcludedPanelProps) {
  const entries = Object.entries(excluded);

  return (
    <section
      data-testid="excluded-hospitals-panel"
      className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3.5 shadow-lg shadow-black/20"
    >
      <div className="mb-2 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Ban className="h-3.5 w-3.5 text-rose-400" aria-hidden="true" />
          <h3 className="text-xs font-semibold tracking-wider text-white uppercase">
            Excluded Hospitals
          </h3>
        </div>
        <span className="rounded bg-[#0b1322] px-1.5 py-0.5 font-mono text-[10px] text-slate-300 tabular-nums">
          {entries.length}
        </span>
      </div>

      {entries.length === 0 ? (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-500/25 bg-emerald-500/8 px-3 py-2 text-xs text-emerald-200">
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" aria-hidden="true" />
          <span>No hospitals currently excluded for this incident.</span>
        </div>
      ) : (
        <div className="space-y-1.5">
          {entries.map(([hid, reasons]) => (
            <div
              key={hid}
              className="rounded-lg border border-rose-500/35 bg-rose-950/25 px-3 py-2"
            >
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs font-bold text-rose-300">{hid}</span>
                <span className="rounded bg-rose-500/15 px-1.5 py-0.5 text-[9px] font-semibold tracking-wider text-rose-200 uppercase">
                  Excluded
                </span>
              </div>
              <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[11px] text-rose-100/90">
                {reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
