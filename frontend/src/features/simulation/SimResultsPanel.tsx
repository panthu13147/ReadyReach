import { useCallback, useEffect, useMemo, useState } from 'react';
import { BarChart3, Download, FlaskConical, Loader2, Play, RefreshCw } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ErrorState } from '../../components/EmptyErrorState';
import { api } from '../../services/api';
import type { SimulationRunDetail, SimulationRunSummary } from '../../types/api';

export function SimResultsPanel() {
  const [runs, setRuns] = useState<SimulationRunSummary[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [detail, setDetail] = useState<SimulationRunDetail | null>(null);
  const [preset, setPreset] = useState<'quick_demo' | 'full_eval'>('quick_demo');
  const [runAblations, setRunAblations] = useState(true);
  const [runSweeps, setRunSweeps] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadRuns = useCallback(async () => {
    try {
      const res = await api.listSimulationResults();
      setRuns(res.runs);
      if (res.runs.length > 0 && !selectedRunId) {
        const preferred =
          res.runs.find((r) => r.run_id === 'full_eval') ?? res.runs[0];
        setSelectedRunId(preferred.run_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load simulation runs.');
    }
  }, [selectedRunId]);

  const loadDetail = useCallback(async (runId: string) => {
    try {
      const data = await api.getSimulationResult(runId);
      setDetail(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load simulation detail.');
    }
  }, []);

  useEffect(() => {
    void loadRuns();
  }, [loadRuns]);

  useEffect(() => {
    if (!selectedRunId) return;
    void loadDetail(selectedRunId);
  }, [selectedRunId, loadDetail]);

  // Poll while active run is queued or running.
  useEffect(() => {
    if (!detail || (detail.status !== 'QUEUED' && detail.status !== 'RUNNING')) return;
    const timer = window.setInterval(() => {
      void loadDetail(detail.run_id);
      void loadRuns();
    }, 1500);
    return () => window.clearInterval(timer);
  }, [detail, loadDetail, loadRuns]);

  const handleStartRun = async () => {
    setStarting(true);
    setError(null);
    try {
      const job = await api.runSimulationBatch({
        preset,
        cases_per_seed: 20,
        run_ablations: runAblations,
        run_sweeps: runSweeps,
      });
      setSelectedRunId(job.run_id);
      await loadRuns();
      await loadDetail(job.run_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start simulation run.');
    } finally {
      setStarting(false);
    }
  };

  const stratChartData = useMemo(
    () =>
      (detail?.metrics_by_strategy ?? []).map((r) => ({
        name: r.strategy.replace('Baseline ', 'Base ').replace(' (Nearest Static)', ' Static').replace(' (Latest Report)', ' Report').replace(' (Nearest)', ' Near'),
        Mean: r.mean_t2t_min,
        Median: r.median_t2t_min,
        P90: r.p90_t2t_min,
      })),
    [detail?.metrics_by_strategy],
  );

  const ablationChartData = useMemo(
    () =>
      (detail?.ablation_results ?? []).map((r) => ({
        name: r.strategy,
        Mean: r.mean_t2t_min,
        Redir: r.redirections_per_100,
      })),
    [detail?.ablation_results],
  );

  const sensitivityPreview = useMemo(
    () => (detail?.sensitivity_results ?? []).slice(0, 12),
    [detail?.sensitivity_results],
  );

  return (
    <div className="space-y-3" data-testid="sim-results-panel">
      {/* Header + Run Launcher */}
      <section className="rounded-xl border border-[#d4a64a]/35 bg-[#131c2e]/95 p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-[#f0ca75]" aria-hidden="true" />
            <div>
              <h2 className="text-xs font-semibold tracking-wider text-white uppercase">
                Ground-Truth Simulator Results
              </h2>
              <p className="text-[11px] text-slate-400">
                Hidden TruthState evaluated independently of lagged/noisy observations.
              </p>
            </div>
            <span className="inline-flex items-center gap-1 rounded border border-[#d4a64a]/50 bg-[#d4a64a]/12 px-2 py-0.5 font-mono text-[10px] font-bold text-[#f0ca75]">
              <FlaskConical className="h-3 w-3" aria-hidden="true" />
              SIMULATED RESULTS
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              aria-label="Simulation preset"
              value={preset}
              onChange={(e) => setPreset(e.target.value as 'quick_demo' | 'full_eval')}
              className="rounded-lg border border-[#2e405e] bg-[#090f1a] px-2.5 py-1.5 text-xs text-white"
            >
              <option value="quick_demo">Quick Demo (200 held-out cases)</option>
              <option value="full_eval">Full Eval (1,000 held-out cases)</option>
            </select>
            <label className="inline-flex items-center gap-1 text-[11px] text-slate-300">
              <input
                type="checkbox"
                checked={runAblations}
                onChange={(e) => setRunAblations(e.target.checked)}
                className="accent-[#d4a64a]"
              />
              Ablations
            </label>
            <label className="inline-flex items-center gap-1 text-[11px] text-slate-300">
              <input
                type="checkbox"
                checked={runSweeps}
                onChange={(e) => setRunSweeps(e.target.checked)}
                className="accent-[#d4a64a]"
              />
              Sweeps
            </label>
            <button
              type="button"
              disabled={starting}
              onClick={() => void handleStartRun()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#d4a64a] px-3 py-1.5 text-xs font-semibold text-[#090f1a] hover:bg-[#e3b960] disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              {starting ? 'Starting...' : 'Run Evaluation'}
            </button>
            <button
              type="button"
              onClick={() => void loadRuns()}
              className="rounded-lg border border-[#2e405e] bg-[#0b1322] p-1.5 text-slate-300 hover:text-white"
              title="Refresh run list"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>

        {/* Saved / active runs selector */}
        {runs.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-[#223047] pt-2.5">
            <span className="mr-1 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
              Runs:
            </span>
            {runs.map((r) => (
              <button
                key={r.run_id}
                type="button"
                onClick={() => setSelectedRunId(r.run_id)}
                className={`rounded-md border px-2 py-1 font-mono text-[10px] transition ${
                  selectedRunId === r.run_id
                    ? 'border-[#d4a64a] bg-[#d4a64a]/18 text-[#f0ca75]'
                    : 'border-[#2e405e] bg-[#0b1322] text-slate-300 hover:text-white'
                }`}
              >
                {r.run_id} ({r.status === 'COMPLETED' ? `n=${r.total_held_out_cases}` : `${r.progress_pct}%`})
              </button>
            ))}
          </div>
        )}
      </section>

      {error && <ErrorState message={error} onRetry={() => setError(null)} />}

      {/* Running progress bar */}
      {detail && (detail.status === 'QUEUED' || detail.status === 'RUNNING') && (
        <div className="rounded-xl border border-sky-500/35 bg-sky-950/35 p-4">
          <div className="flex items-center justify-between text-xs text-sky-100">
            <span className="inline-flex items-center gap-2 font-medium">
              <Loader2 className="h-4 w-4 animate-spin text-sky-300" aria-hidden="true" />
              {detail.stage}
            </span>
            <span className="font-mono">{detail.progress_pct}%</span>
          </div>
          <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-[#090f1a]">
            <div
              style={{ width: `${detail.progress_pct}%` }}
              className="h-full bg-[#d4a64a] transition-all"
            />
          </div>
        </div>
      )}

      {/* Completed results */}
      {detail?.status === 'COMPLETED' && detail.metrics_by_strategy && (
        <>
          {/* Meta summary */}
          <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
            <div className="rounded-lg border border-[#223047] bg-[#131c2e] p-2.5">
              <span className="block text-[9.5px] tracking-wider text-slate-400 uppercase">
                Held-Out Cases
              </span>
              <span className="font-mono text-base font-bold text-white tabular-nums">
                {detail.summary?.total_held_out_cases ?? 0}
              </span>
            </div>
            <div className="rounded-lg border border-[#223047] bg-[#131c2e] p-2.5">
              <span className="block text-[9.5px] tracking-wider text-slate-400 uppercase">
                Eval Seed Range
              </span>
              <span className="font-mono text-base font-bold text-[#f0ca75] tabular-nums">
                {detail.summary?.eval_seeds_range ?? '—'}
              </span>
            </div>
            <div className="rounded-lg border border-[#223047] bg-[#131c2e] p-2.5">
              <span className="block text-[9.5px] tracking-wider text-slate-400 uppercase">
                Train Seeds (Tuning)
              </span>
              <span className="font-mono text-base font-bold text-slate-200 tabular-nums">
                {detail.summary?.train_seeds_range ?? '—'}
              </span>
            </div>
            <div className="rounded-lg border border-[#223047] bg-[#131c2e] p-2.5">
              <span className="block text-[9.5px] tracking-wider text-slate-400 uppercase">
                Bootstrap Resamples
              </span>
              <span className="font-mono text-base font-bold text-emerald-300 tabular-nums">
                {detail.summary?.bootstrap_resamples ?? 2000}
              </span>
            </div>
          </div>

          {/* Interactive Recharts strategy & ablation charts */}
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
            <section className="rounded-xl border border-[#223047] bg-[#131c2e]/95 p-3">
              <h3 className="mb-2 text-xs font-semibold tracking-wider text-white uppercase">
                Strategy Realised T2T (minutes) — SIMULATED
              </h3>
              <div className="h-[240px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stratChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#223047" />
                    <XAxis dataKey="name" tick={{ fill: '#cbd5e1', fontSize: 10 }} />
                    <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <Tooltip
                      contentStyle={{ background: '#0b1220', border: '1px solid #2e405e', color: '#f8fafc', fontSize: 11 }}
                    />
                    <Legend wrapperStyle={{ fontSize: 10 }} />
                    <Bar dataKey="Mean" fill="#f0ca75" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="Median" fill="#34d399" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="P90" fill="#f87171" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>

            {ablationChartData.length > 0 && (
              <section className="rounded-xl border border-[#223047] bg-[#131c2e]/95 p-3">
                <h3 className="mb-2 text-xs font-semibold tracking-wider text-white uppercase">
                  Ablation Study (T2T &amp; Redir/100) — SIMULATED
                </h3>
                <div className="h-[240px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={ablationChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#223047" />
                      <XAxis dataKey="name" tick={{ fill: '#cbd5e1', fontSize: 9 }} interval={0} angle={-15} textAnchor="end" height={45} />
                      <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                      <Tooltip
                        contentStyle={{ background: '#0b1220', border: '1px solid #2e405e', color: '#f8fafc', fontSize: 11 }}
                      />
                      <Legend wrapperStyle={{ fontSize: 10 }} />
                      <Bar dataKey="Mean" fill="#60a5fa" radius={[3, 3, 0, 0]} />
                      <Bar dataKey="Redir" fill="#fbbf24" radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>
            )}
          </div>

          {/* Detailed strategy table */}
          <section className="overflow-hidden rounded-xl border border-[#223047] bg-[#131c2e]/95">
            <div className="border-b border-[#223047] px-3.5 py-2">
              <h3 className="text-xs font-semibold tracking-wider text-white uppercase">
                Metrics by Strategy (95% Bootstrap CI across seeds) — SIMULATED RESULTS
              </h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[11px] tabular-nums">
                <thead className="bg-[#0b1322] text-[10px] tracking-wider text-slate-400 uppercase">
                  <tr>
                    <th className="px-3 py-2">Strategy</th>
                    <th className="px-3 py-2">Mean T2T (95% CI)</th>
                    <th className="px-3 py-2">Median</th>
                    <th className="px-3 py-2">P90</th>
                    <th className="px-3 py-2">Redir / 100</th>
                    <th className="px-3 py-2">Mean 2° Delay</th>
                    <th className="px-3 py-2">Ready @ Arr.</th>
                    <th className="px-3 py-2">Fresh @ Disp.</th>
                    <th className="px-3 py-2">No Elig.</th>
                    <th className="px-3 py-2">Avg Queue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#223047]">
                  {detail.metrics_by_strategy.map((r) => (
                    <tr
                      key={r.strategy}
                      className={r.strategy === 'ReadyReach' ? 'bg-[#d4a64a]/8' : ''}
                    >
                      <td className="px-3 py-2 font-semibold text-white">{r.strategy}</td>
                      <td className="px-3 py-2 font-mono text-[#f0ca75]">
                        {r.mean_t2t_min.toFixed(2)}m [{r.mean_t2t_ci_low.toFixed(1)}, {r.mean_t2t_ci_high.toFixed(1)}]
                      </td>
                      <td className="px-3 py-2 font-mono text-slate-200">{r.median_t2t_min.toFixed(2)}m</td>
                      <td className="px-3 py-2 font-mono text-slate-200">{r.p90_t2t_min.toFixed(2)}m</td>
                      <td className="px-3 py-2 font-mono text-slate-200">{r.redirections_per_100.toFixed(1)}</td>
                      <td className="px-3 py-2 font-mono text-slate-200">{r.mean_secondary_delay_min.toFixed(2)}m</td>
                      <td className="px-3 py-2 font-mono text-emerald-300">{r.pct_ready_at_arrival.toFixed(1)}%</td>
                      <td className="px-3 py-2 font-mono text-sky-300">{r.pct_fresh_at_dispatch.toFixed(1)}%</td>
                      <td className="px-3 py-2 font-mono text-slate-300">{r.no_eligible_rate_pct.toFixed(1)}%</td>
                      <td className="px-3 py-2 font-mono text-slate-300">{r.avg_serial_queue_min.toFixed(2)}m</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Sensitivity preview + Downloadable PNG/CSV Artifacts */}
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
            {sensitivityPreview.length > 0 && (
              <section className="overflow-hidden rounded-xl border border-[#223047] bg-[#131c2e]/95">
                <div className="border-b border-[#223047] px-3.5 py-2">
                  <h3 className="text-xs font-semibold tracking-wider text-white uppercase">
                    Sensitivity Preview (first 12 of {detail.sensitivity_results?.length ?? 0} rows)
                  </h3>
                </div>
                <div className="max-h-56 overflow-auto">
                  <table className="w-full text-left text-[10.5px] tabular-nums">
                    <thead className="bg-[#0b1322] text-[9.5px] text-slate-400 uppercase">
                      <tr>
                        <th className="px-2.5 py-1.5">Parameter</th>
                        <th className="px-2.5 py-1.5">Val</th>
                        <th className="px-2.5 py-1.5">Strategy</th>
                        <th className="px-2.5 py-1.5">Mean T2T</th>
                        <th className="px-2.5 py-1.5">Redir/100</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#223047]">
                      {sensitivityPreview.map((r, i) => (
                        <tr key={i}>
                          <td className="px-2.5 py-1 text-slate-300">{String(r.parameter_label)}</td>
                          <td className="px-2.5 py-1 font-mono text-white">{String(r.value)}</td>
                          <td className="px-2.5 py-1 text-slate-300">{String(r.strategy)}</td>
                          <td className="px-2.5 py-1 font-mono text-[#f0ca75]">{String(r.mean_t2t_min)}m</td>
                          <td className="px-2.5 py-1 font-mono text-slate-200">{String(r.redirections_per_100)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            )}

            <section className="rounded-xl border border-[#223047] bg-[#131c2e]/95 p-3">
              <h3 className="mb-2 text-xs font-semibold tracking-wider text-white uppercase">
                Downloadable CSV, JSON, YAML &amp; PNG Charts
              </h3>
              <div className="flex flex-wrap gap-1.5">
                {(detail.artifacts ?? []).map((art) => (
                  <a
                    key={art.filename}
                    href={art.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded border border-[#2e405e] bg-[#0b1322] px-2 py-1 font-mono text-[10px] text-slate-200 transition hover:border-[#d4a64a]/50 hover:text-[#f0ca75]"
                  >
                    <Download className="h-3 w-3" aria-hidden="true" />
                    {art.filename}
                  </a>
                ))}
              </div>
              {detail.summary?.assumptions && (
                <ul className="mt-3 list-disc space-y-1 pl-4 text-[10.5px] text-slate-400">
                  {detail.summary.assumptions.map((a, idx) => (
                    <li key={idx}>{a}</li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
