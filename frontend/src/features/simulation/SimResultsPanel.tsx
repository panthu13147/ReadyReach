import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  BarChart3,
  Download,
  FileSpreadsheet,
  FlaskConical,
  Image as ImageIcon,
  Loader2,
  Play,
  RefreshCw,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ErrorBar,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ErrorState } from '../../components/EmptyErrorState';
import { api } from '../../services/api';
import type { SimulationRunDetail, SimulationRunSummary } from '../../types/api';

const SHORT_NAME = (s: string) =>
  s
    .replace('Baseline A (Nearest)', 'Base A: Nearest')
    .replace('Baseline B (Nearest Static)', 'Base B: Static')
    .replace('Baseline C (Latest Report)', 'Base C: Latest')
    .replace('ReadyReach (Full)', 'ResQPath (Full)')
    .replace('ReadyReach', 'ResQPath');

const TOOLTIP_STYLE = {
  background: '#0a0f18',
  border: '1px solid #2c3c56',
  borderRadius: '2px',
  color: '#e6ecf5',
  fontSize: '11px',
  fontFamily: 'JetBrains Mono, monospace',
};

const PALETTE = {
  gold: '#e8c373',
  emerald: '#34b887',
  blue: '#569cd6',
  amber: '#d99b38',
  rose: '#df5e67',
  grid: '#1e2a3d',
  axis: '#8496b0',
};

export function SimResultsPanel() {
  const [runs, setRuns] = useState<SimulationRunSummary[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [detail, setDetail] = useState<SimulationRunDetail | null>(null);
  const [preset, setPreset] = useState<'quick_demo' | 'full_eval'>('quick_demo');
  const [runAblations, setRunAblations] = useState(true);
  const [runSweeps, setRunSweeps] = useState(true);
  const [selectedSweep, setSelectedSweep] = useState<string>('');
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadRuns = useCallback(async () => {
    try {
      const res = await api.listSimulationResults();
      setRuns(res.runs);
      if (res.runs.length > 0 && !selectedRunId) {
        const preferred = res.runs.find((r) => r.run_id === 'full_eval') ?? res.runs[0];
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

  // Strategy comparison data (Mean with 95% bootstrap CI error bar, Median, P90)
  const stratChartData = useMemo(
    () =>
      (detail?.metrics_by_strategy ?? []).map((r) => ({
        name: SHORT_NAME(r.strategy),
        strategy: r.strategy,
        Mean: r.mean_t2t_min,
        meanErr: [
          Math.max(0, Number((r.mean_t2t_min - r.mean_t2t_ci_low).toFixed(2))),
          Math.max(0, Number((r.mean_t2t_ci_high - r.mean_t2t_min).toFixed(2))),
        ] as [number, number],
        Median: r.median_t2t_min,
        P90: r.p90_t2t_min,
        Redir: r.redirections_per_100,
        ReadyPct: r.pct_ready_at_arrival,
      })),
    [detail?.metrics_by_strategy],
  );

  // Honest dynamic highlights (shows exact winner for each metric without hiding trade-offs)
  const metricLeaders = useMemo(() => {
    const rows = detail?.metrics_by_strategy ?? [];
    if (rows.length === 0) return null;
    const minBy = (fn: (r: (typeof rows)[number]) => number) =>
      rows.reduce((best, r) => (fn(r) < fn(best) ? r : best), rows[0]);
    const maxBy = (fn: (r: (typeof rows)[number]) => number) =>
      rows.reduce((best, r) => (fn(r) > fn(best) ? r : best), rows[0]);
    return {
      bestMean: minBy((r) => r.mean_t2t_min),
      bestP90: minBy((r) => r.p90_t2t_min),
      bestRedir: minBy((r) => r.redirections_per_100),
      bestFresh: maxBy((r) => r.pct_fresh_at_dispatch),
    };
  }, [detail?.metrics_by_strategy]);

  // Normal vs Peak vs Monsoon vs High Demand breakdown
  const regimeChartData = useMemo(() => {
    const rows = detail?.metrics_by_regime ?? [];
    const order = ['normal', 'peak', 'monsoon', 'high_demand'];
    return order
      .filter((reg) => rows.some((r) => r.regime === reg))
      .map((reg) => {
        const entry: Record<string, string | number> = {
          regime: reg.replace('_', ' ').toUpperCase(),
        };
        for (const r of rows) {
          if (r.regime !== reg) continue;
          entry[SHORT_NAME(r.strategy)] = r.mean_t2t_min;
        }
        return entry;
      });
  }, [detail?.metrics_by_regime]);

  // Ablation delta chart (vs ReadyReach Full)
  const ablationDeltaData = useMemo(() => {
    const rows = detail?.ablation_results ?? [];
    if (rows.length === 0) return [];
    const full = rows.find((r) => r.strategy.includes('Full')) ?? rows[0];
    return rows.map((r) => ({
      name: r.strategy,
      deltaT2T: Number((r.mean_t2t_min - full.mean_t2t_min).toFixed(2)),
      deltaRedir: Number((r.redirections_per_100 - full.redirections_per_100).toFixed(1)),
      meanT2T: r.mean_t2t_min,
      isFull: r.strategy.includes('Full'),
    }));
  }, [detail?.ablation_results]);

  // Sensitivity sweep selector & series
  const sweepParams = useMemo(() => {
    const map = new Map<string, string>();
    for (const r of detail?.sensitivity_results ?? []) {
      const key = String(r.parameter ?? '');
      if (key && !map.has(key)) map.set(key, String(r.parameter_label ?? key));
    }
    return [...map.entries()].map(([key, label]) => ({ key, label }));
  }, [detail?.sensitivity_results]);

  const activeSweepKey = selectedSweep && sweepParams.some((p) => p.key === selectedSweep)
    ? selectedSweep
    : (sweepParams[0]?.key ?? '');

  const sweepChartData = useMemo(() => {
    if (!activeSweepKey) return [];
    const byVal = new Map<number, Record<string, number>>();
    for (const r of detail?.sensitivity_results ?? []) {
      if (String(r.parameter) !== activeSweepKey) continue;
      const v = Number(r.value);
      const entry = byVal.get(v) ?? { value: v };
      const strat = String(r.strategy);
      if (strat.includes('ReadyReach')) entry.ReadyReach = Number(r.mean_t2t_min);
      else entry.BaselineC = Number(r.mean_t2t_min);
      byVal.set(v, entry);
    }
    return [...byVal.values()].sort((a, b) => a.value - b.value);
  }, [detail?.sensitivity_results, activeSweepKey]);

  const sweepTableRows = useMemo(
    () =>
      (detail?.sensitivity_results ?? []).filter(
        (r) => String(r.parameter) === activeSweepKey,
      ),
    [detail?.sensitivity_results, activeSweepKey],
  );

  const dataArtifacts = (detail?.artifacts ?? []).filter((a) => !a.filename.endsWith('.png'));
  const chartArtifacts = (detail?.artifacts ?? []).filter((a) => a.filename.endsWith('.png'));

  return (
    <div className="space-y-3" data-testid="sim-results-panel">
      {/* Analytical Report Masthead */}
      <section className="border border-[#1e2a3d] bg-[#0b111b]">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1e2a3d] px-4 py-2.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <BarChart3 className="h-4 w-4 text-[#cfa048]" aria-hidden="true" />
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-[13px] font-semibold tracking-tight text-white">
                  Ground-Truth Simulation Evaluation Report
                </h2>
                <span className="inline-flex items-center gap-1 rounded-[2px] border border-[#cfa048]/45 bg-[#cfa048]/10 px-1.5 py-[1px] font-mono text-[9.5px] font-bold tracking-wider text-[#e8c373] uppercase">
                  <FlaskConical className="h-2.5 w-2.5" aria-hidden="true" />
                  SIMULATED RESULTS
                </span>
              </div>
              <p className="text-[10.5px] text-slate-400">
                Hidden TruthState evaluated independently of lagged, missing, and noisy hospital
                reports across identical scenario tapes.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-[11px]">
            <select
              aria-label="Simulation preset"
              value={preset}
              onChange={(e) => setPreset(e.target.value as 'quick_demo' | 'full_eval')}
              className="ops-control px-2 py-1 text-[11px]"
            >
              <option value="quick_demo" className="bg-[#0b111b]">
                Quick Demo (200 cases)
              </option>
              <option value="full_eval" className="bg-[#0b111b]">
                Full Eval (1,000 cases)
              </option>
            </select>
            <label className="inline-flex items-center gap-1 text-[10.5px] text-slate-300">
              <input
                type="checkbox"
                checked={runAblations}
                onChange={(e) => setRunAblations(e.target.checked)}
                className="accent-[#cfa048]"
              />
              Ablations
            </label>
            <label className="inline-flex items-center gap-1 text-[10.5px] text-slate-300">
              <input
                type="checkbox"
                checked={runSweeps}
                onChange={(e) => setRunSweeps(e.target.checked)}
                className="accent-[#cfa048]"
              />
              Sweeps
            </label>
            <button
              type="button"
              disabled={starting}
              onClick={() => void handleStartRun()}
              className="inline-flex items-center gap-1 rounded-[3px] bg-[#cfa048] px-2.5 py-1 text-[11px] font-semibold text-[#070b12] transition hover:bg-[#deb35d] disabled:opacity-50"
            >
              <Play className="h-3 w-3" aria-hidden="true" />
              {starting ? 'Starting...' : 'Run Evaluation'}
            </button>
            <button
              type="button"
              onClick={() => void loadRuns()}
              className="rounded-[3px] border border-[#2c3c56] bg-[#101724] p-1 text-slate-300 hover:text-white"
              title="Refresh run list"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>

        {/* Saved runs bar */}
        {runs.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 bg-[#090e16] px-4 py-1.5">
            <span className="ops-section-label mr-1">Runs</span>
            {runs.map((r) => (
              <button
                key={r.run_id}
                type="button"
                onClick={() => setSelectedRunId(r.run_id)}
                className={`rounded-[2px] border px-2 py-[2px] font-mono text-[10px] transition ${
                  selectedRunId === r.run_id
                    ? 'border-[#cfa048] bg-[#cfa048]/14 text-[#e8c373]'
                    : 'border-[#1e2a3d] bg-[#0b111b] text-slate-400 hover:text-slate-200'
                }`}
              >
                {r.run_id} (
                {r.status === 'COMPLETED' ? `n=${r.total_held_out_cases}` : `${r.progress_pct}%`})
              </button>
            ))}
          </div>
        )}
      </section>

      {error && <ErrorState message={error} onRetry={() => setError(null)} />}

      {/* Running job status */}
      {detail && (detail.status === 'QUEUED' || detail.status === 'RUNNING') && (
        <div className="border border-[#569cd6]/40 bg-[#0d1624] px-4 py-3">
          <div className="flex items-center justify-between font-mono text-xs text-slate-200">
            <span className="inline-flex items-center gap-2">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-[#569cd6]" aria-hidden="true" />
              {detail.stage}
            </span>
            <span>{detail.progress_pct}%</span>
          </div>
          <div className="mt-2 h-1.5 w-full bg-[#162032]">
            <div
              style={{ width: `${detail.progress_pct}%` }}
              className="h-full bg-[#cfa048] transition-all"
            />
          </div>
        </div>
      )}

      {detail?.status === 'COMPLETED' && detail.metrics_by_strategy && (
        <>
          {/* Compact Metadata + Honest Leader Summary Band */}
          <div className="grid grid-cols-2 divide-x divide-y divide-[#1e2a3d] border border-[#1e2a3d] bg-[#0b111b] lg:grid-cols-8 lg:divide-y-0">
            <div className="px-3 py-2">
              <span className="ops-section-label block">Held-Out Cases</span>
              <span className="font-mono text-sm font-bold text-white tabular-nums">
                {detail.summary?.total_held_out_cases ?? 0}
              </span>
            </div>
            <div className="px-3 py-2">
              <span className="ops-section-label block">Eval Seeds</span>
              <span className="font-mono text-sm font-bold text-[#e8c373] tabular-nums">
                {detail.summary?.eval_seeds_range ?? '—'}
              </span>
            </div>
            <div className="px-3 py-2">
              <span className="ops-section-label block">Train Seeds</span>
              <span className="font-mono text-sm font-bold text-slate-300 tabular-nums">
                {detail.summary?.train_seeds_range ?? '—'}
              </span>
            </div>
            <div className="px-3 py-2">
              <span className="ops-section-label block">Bootstraps</span>
              <span className="font-mono text-sm font-bold text-[#5cd6a6] tabular-nums">
                {detail.summary?.bootstrap_resamples ?? 2000}
              </span>
            </div>
            {metricLeaders && (
              <>
                <div className="px-3 py-2">
                  <span className="ops-section-label block">Lowest Mean T2T</span>
                  <span className="block font-mono text-sm font-bold text-[#e8c373] tabular-nums">
                    {metricLeaders.bestMean.mean_t2t_min.toFixed(2)}m
                  </span>
                  <span className="block truncate text-[9.5px] text-slate-400">
                    {SHORT_NAME(metricLeaders.bestMean.strategy)}
                  </span>
                </div>
                <div className="px-3 py-2">
                  <span className="ops-section-label block">Lowest P90 T2T</span>
                  <span className="block font-mono text-sm font-bold text-[#5cd6a6] tabular-nums">
                    {metricLeaders.bestP90.p90_t2t_min.toFixed(2)}m
                  </span>
                  <span className="block truncate text-[9.5px] text-slate-400">
                    {SHORT_NAME(metricLeaders.bestP90.strategy)}
                  </span>
                </div>
                <div className="px-3 py-2">
                  <span className="ops-section-label block">Lowest Redir/100</span>
                  <span className="block font-mono text-sm font-bold text-[#569cd6] tabular-nums">
                    {metricLeaders.bestRedir.redirections_per_100.toFixed(1)}
                  </span>
                  <span className="block truncate text-[9.5px] text-slate-400">
                    {SHORT_NAME(metricLeaders.bestRedir.strategy)}
                  </span>
                </div>
                <div className="px-3 py-2">
                  <span className="ops-section-label block">Highest Fresh %</span>
                  <span className="block font-mono text-sm font-bold text-[#5cd6a6] tabular-nums">
                    {metricLeaders.bestFresh.pct_fresh_at_dispatch.toFixed(1)}%
                  </span>
                  <span className="block truncate text-[9.5px] text-slate-400">
                    {SHORT_NAME(metricLeaders.bestFresh.strategy)}
                  </span>
                </div>
              </>
            )}
          </div>

          {/* Detailed Strategy Comparison Table */}
          <section className="border border-[#1e2a3d] bg-[#0b111b]">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1e2a3d] bg-[#0e1522] px-4 py-2">
              <h3 className="ops-section-label text-slate-200">
                Strategy Comparison Table &mdash; 95% Cluster Bootstrap CI across Seeds
              </h3>
              <span className="font-mono text-[9.5px] text-[#e8c373]">
                SIMULATED RESULTS &bull; ◆ denotes column leader
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[11px] tabular-nums">
                <thead className="border-b border-[#1e2a3d] bg-[#090e16] font-mono text-[9.5px] tracking-wider text-slate-500 uppercase">
                  <tr>
                    <th className="px-4 py-2 font-medium">Strategy</th>
                    <th className="px-3 py-2 font-medium">Mean T2T (95% CI)</th>
                    <th className="px-3 py-2 text-right font-medium">Median</th>
                    <th className="px-3 py-2 text-right font-medium">P90</th>
                    <th className="px-3 py-2 text-right font-medium">Redir / 100</th>
                    <th className="px-3 py-2 text-right font-medium">2° Delay</th>
                    <th className="px-3 py-2 text-right font-medium">Ready @ Arr.</th>
                    <th className="px-3 py-2 text-right font-medium">Fresh @ Disp.</th>
                    <th className="px-3 py-2 text-right font-medium">No Elig.</th>
                    <th className="px-4 py-2 text-right font-medium">Avg Queue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1a2437]">
                  {detail.metrics_by_strategy.map((r) => {
                    const isRR = r.strategy === 'ReadyReach';
                    const isBestMean = metricLeaders?.bestMean.strategy === r.strategy;
                    const isBestP90 = metricLeaders?.bestP90.strategy === r.strategy;
                    const isBestRedir = metricLeaders?.bestRedir.strategy === r.strategy;
                    const isBestFresh = metricLeaders?.bestFresh.strategy === r.strategy;
                    return (
                      <tr
                        key={r.strategy}
                        className={
                          isRR
                            ? 'border-l-2 border-l-[#cfa048] bg-[#141a24]'
                            : 'border-l-2 border-l-transparent hover:bg-[#0f1623]'
                        }
                      >
                        <td className="px-4 py-2 font-semibold text-white whitespace-nowrap">
                          {r.strategy}
                        </td>
                        <td className="px-3 py-2 font-mono whitespace-nowrap">
                          <span className={isBestMean ? 'font-bold text-[#e8c373]' : 'text-slate-100'}>
                            {isBestMean ? '◆ ' : ''}
                            {r.mean_t2t_min.toFixed(2)}m
                          </span>{' '}
                          <span className="text-[10px] text-slate-400">
                            [{r.mean_t2t_ci_low.toFixed(2)}, {r.mean_t2t_ci_high.toFixed(2)}]
                          </span>
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-slate-200">
                          {r.median_t2t_min.toFixed(2)}m
                        </td>
                        <td
                          className={`px-3 py-2 text-right font-mono ${
                            isBestP90 ? 'font-semibold text-[#5cd6a6]' : 'text-slate-200'
                          }`}
                        >
                          {isBestP90 ? '◆ ' : ''}
                          {r.p90_t2t_min.toFixed(2)}m
                        </td>
                        <td
                          className={`px-3 py-2 text-right font-mono ${
                            isBestRedir ? 'font-semibold text-[#569cd6]' : 'text-slate-200'
                          }`}
                        >
                          {isBestRedir ? '◆ ' : ''}
                          {r.redirections_per_100.toFixed(1)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-slate-300">
                          {r.mean_secondary_delay_min.toFixed(2)}m
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-[#5cd6a6]">
                          {r.pct_ready_at_arrival.toFixed(1)}%
                        </td>
                        <td
                          className={`px-3 py-2 text-right font-mono ${
                            isBestFresh ? 'font-semibold text-[#5cd6a6]' : 'text-[#86bff0]'
                          }`}
                        >
                          {isBestFresh ? '◆ ' : ''}
                          {r.pct_fresh_at_dispatch.toFixed(1)}%
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-slate-300">
                          {r.no_eligible_rate_pct.toFixed(1)}%
                        </td>
                        <td className="px-4 py-2 text-right font-mono text-slate-300">
                          {r.avg_serial_queue_min.toFixed(2)}m
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {/* 2×2 Primary Analytical Charts */}
          <div className="grid grid-cols-1 gap-2.5 xl:grid-cols-2">
            {/* 1. Mean (with 95% CI), Median & P90 T2T */}
            <section className="border border-[#1e2a3d] bg-[#0b111b] p-3">
              <div className="mb-2 flex items-center justify-between gap-2">
                <div>
                  <h3 className="text-xs font-semibold text-white">
                    Realised Time-to-Treatment (Lower is Better)
                  </h3>
                  <p className="text-[10px] text-slate-400">
                    Mean with 95% bootstrap CI error bars, Median, and P90 (minutes)
                  </p>
                </div>
                <span className="font-mono text-[9px] font-semibold text-[#e8c373]">SIMULATED</span>
              </div>
              <div className="h-[245px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stratChartData} margin={{ top: 10, right: 10, left: -8, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke={PALETTE.grid} vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: '#cbd5e1', fontSize: 10 }} axisLine={{ stroke: PALETTE.grid }} tickLine={false} />
                    <YAxis domain={[0, 'auto']} tick={{ fill: PALETTE.axis, fontSize: 10 }} axisLine={false} tickLine={false} unit="m" />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Legend wrapperStyle={{ fontSize: 10 }} />
                    <Bar dataKey="Mean" name="Mean T2T (95% CI)" fill={PALETTE.gold} radius={[2, 2, 0, 0]} isAnimationActive={false}>
                      <ErrorBar dataKey="meanErr" width={5} strokeWidth={1.5} stroke="#f8fafc" direction="y" />
                    </Bar>
                    <Bar dataKey="Median" fill={PALETTE.emerald} radius={[2, 2, 0, 0]} isAnimationActive={false} />
                    <Bar dataKey="P90" fill={PALETTE.rose} radius={[2, 2, 0, 0]} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>

            {/* 2. Redirections per 100 & % Ready at Arrival */}
            <section className="border border-[#1e2a3d] bg-[#0b111b] p-3">
              <div className="mb-2 flex items-center justify-between gap-2">
                <div>
                  <h3 className="text-xs font-semibold text-white">
                    Redirection Rate vs First-Choice Readiness
                  </h3>
                  <p className="text-[10px] text-slate-400">
                    Redirections / 100 cases (lower better) &amp; % ready on arrival (higher better)
                  </p>
                </div>
                <span className="font-mono text-[9px] font-semibold text-[#e8c373]">SIMULATED</span>
              </div>
              <div className="h-[245px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stratChartData} margin={{ top: 10, right: 10, left: -8, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke={PALETTE.grid} vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: '#cbd5e1', fontSize: 10 }} axisLine={{ stroke: PALETTE.grid }} tickLine={false} />
                    <YAxis domain={[0, 100]} tick={{ fill: PALETTE.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Legend wrapperStyle={{ fontSize: 10 }} />
                    <Bar dataKey="Redir" name="Redirections / 100" fill={PALETTE.rose} radius={[2, 2, 0, 0]} isAnimationActive={false} />
                    <Bar dataKey="ReadyPct" name="% Ready @ Arrival" fill={PALETTE.emerald} radius={[2, 2, 0, 0]} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>

            {/* 3. Normal vs Peak vs Monsoon vs High Demand */}
            {regimeChartData.length > 0 && (
              <section className="border border-[#1e2a3d] bg-[#0b111b] p-3">
                <div className="mb-2 flex items-center justify-between gap-2">
                  <div>
                    <h3 className="text-xs font-semibold text-white">
                      Operating Regime Breakdown (Mean T2T)
                    </h3>
                    <p className="text-[10px] text-slate-400">
                      Normal vs Peak vs Monsoon vs High-Demand stress regimes
                    </p>
                  </div>
                  <span className="font-mono text-[9px] font-semibold text-[#e8c373]">SIMULATED</span>
                </div>
                <div className="h-[245px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={regimeChartData} margin={{ top: 10, right: 12, left: -8, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={PALETTE.grid} vertical={false} />
                      <XAxis dataKey="regime" tick={{ fill: '#cbd5e1', fontSize: 10 }} axisLine={{ stroke: PALETTE.grid }} tickLine={false} />
                      <YAxis domain={[0, 'auto']} tick={{ fill: PALETTE.axis, fontSize: 10 }} axisLine={false} tickLine={false} unit="m" />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Legend wrapperStyle={{ fontSize: 10 }} />
                      <Bar dataKey="Base A: Nearest" fill={PALETTE.rose} radius={[2, 2, 0, 0]} isAnimationActive={false} />
                      <Bar dataKey="Base B: Static" fill={PALETTE.amber} radius={[2, 2, 0, 0]} isAnimationActive={false} />
                      <Bar dataKey="Base C: Latest" fill={PALETTE.blue} radius={[2, 2, 0, 0]} isAnimationActive={false} />
                      <Bar dataKey="ReadyReach" name="ResQPath" fill={PALETTE.gold} radius={[2, 2, 0, 0]} isAnimationActive={false} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>
            )}

            {/* 4. Ablation Analysis Delta Chart */}
            {ablationDeltaData.length > 0 && (
              <section className="border border-[#1e2a3d] bg-[#0b111b] p-3">
                <div className="mb-2 flex items-center justify-between gap-2">
                  <div>
                    <h3 className="text-xs font-semibold text-white">
                      Ablation Delta vs Full ResQPath (Δ Mean T2T)
                    </h3>
                    <p className="text-[10px] text-slate-400">
                      Positive (+m) indicates worse T2T when component is disabled
                    </p>
                  </div>
                  <span className="font-mono text-[9px] font-semibold text-[#e8c373]">SIMULATED</span>
                </div>
                <div className="h-[245px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      layout="vertical"
                      data={ablationDeltaData}
                      margin={{ top: 8, right: 28, left: 8, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke={PALETTE.grid} horizontal={false} />
                      <XAxis
                        type="number"
                        domain={[
                          (dataMin: number) => Math.min(-0.5, Math.floor((dataMin - 0.25) * 10) / 10),
                          (dataMax: number) => Math.max(1.0, Math.ceil((dataMax + 0.4) * 10) / 10),
                        ]}
                        tick={{ fill: PALETTE.axis, fontSize: 10 }}
                        axisLine={{ stroke: PALETTE.grid }}
                        tickLine={false}
                        unit="m"
                      />
                      <YAxis
                        type="category"
                        dataKey="name"
                        width={122}
                        tick={{ fill: '#cbd5e1', fontSize: 10 }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <ReferenceLine x={0} stroke="#94a3b8" strokeWidth={1.2} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Bar dataKey="deltaT2T" name="Δ Mean T2T (min)" radius={[0, 2, 2, 0]} isAnimationActive={false}>
                        {ablationDeltaData.map((entry, idx) => (
                          <Cell
                            key={idx}
                            fill={
                              entry.isFull
                                ? PALETTE.gold
                                : entry.deltaT2T > 0
                                  ? PALETTE.rose
                                  : PALETTE.emerald
                            }
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>
            )}
          </div>

          {/* Interactive Sensitivity Analysis Explorer */}
          {sweepParams.length > 0 && (
            <section className="border border-[#1e2a3d] bg-[#0b111b]">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1e2a3d] bg-[#0e1522] px-4 py-2">
                <div>
                  <h3 className="ops-section-label text-slate-200">
                    One-at-a-Time Sensitivity Analysis (Training Seeds &bull; SIMULATED)
                  </h3>
                </div>
                <div className="flex items-center gap-2">
                  <label htmlFor="sweep-param-select" className="text-[10.5px] text-slate-400">
                    Parameter:
                  </label>
                  <select
                    id="sweep-param-select"
                    value={activeSweepKey}
                    onChange={(e) => setSelectedSweep(e.target.value)}
                    className="ops-control px-2.5 py-1 text-[11px]"
                  >
                    {sweepParams.map((sp) => (
                      <option key={sp.key} value={sp.key} className="bg-[#0b111b]">
                        {sp.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 divide-y divide-[#1e2a3d] lg:grid-cols-[minmax(0,1fr)_380px] lg:divide-x lg:divide-y-0">
                <div className="h-[230px] p-3">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={sweepChartData} margin={{ top: 10, right: 16, left: -4, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={PALETTE.grid} vertical={false} />
                      <XAxis dataKey="value" tick={{ fill: '#cbd5e1', fontSize: 10 }} axisLine={{ stroke: PALETTE.grid }} tickLine={false} />
                      <YAxis domain={['auto', 'auto']} tick={{ fill: PALETTE.axis, fontSize: 10 }} axisLine={false} tickLine={false} unit="m" />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Legend wrapperStyle={{ fontSize: 10 }} />
                      <Line
                        type="monotone"
                        dataKey="BaselineC"
                        name="Base C: Latest Report"
                        stroke={PALETTE.blue}
                        strokeWidth={2}
                        dot={{ r: 3.5 }}
                        isAnimationActive={false}
                      />
                      <Line
                        type="monotone"
                        dataKey="ReadyReach"
                        name="ResQPath"
                        stroke={PALETTE.gold}
                        strokeWidth={2.2}
                        dot={{ r: 3.5 }}
                        isAnimationActive={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>

                <div className="max-h-[230px] overflow-auto">
                  <table className="w-full text-left text-[10.5px] tabular-nums">
                    <thead className="sticky top-0 border-b border-[#1e2a3d] bg-[#090e16] font-mono text-[9.5px] text-slate-500 uppercase">
                      <tr>
                        <th className="px-3 py-1.5 font-medium">Val</th>
                        <th className="px-2 py-1.5 font-medium">Strategy</th>
                        <th className="px-2 py-1.5 text-right font-medium">Mean</th>
                        <th className="px-3 py-1.5 text-right font-medium">Redir/100</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#1a2437]">
                      {sweepTableRows.map((r, i) => (
                        <tr key={i} className="hover:bg-[#0f1623]">
                          <td className="px-3 py-1.5 font-mono text-white">{String(r.value)}</td>
                          <td className="px-2 py-1.5 text-slate-300">
                            {SHORT_NAME(String(r.strategy))}
                          </td>
                          <td className="px-2 py-1.5 text-right font-mono text-[#e8c373]">
                            {String(r.mean_t2t_min)}m
                          </td>
                          <td className="px-3 py-1.5 text-right font-mono text-slate-200">
                            {String(r.redirections_per_100)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </section>
          )}

          {/* Methodology Disclosures & Artifact Exports */}
          <div className="grid grid-cols-1 gap-2.5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
            <section className="border border-[#1e2a3d] bg-[#0b111b] p-3.5">
              <h3 className="ops-section-label mb-2 text-slate-200">
                Assumptions &amp; Limitations
              </h3>
              <ul className="list-disc space-y-1 pl-4 text-[11px] leading-relaxed text-slate-300">
                {(detail.summary?.assumptions ?? []).map((a, idx) => (
                  <li key={idx}>{a}</li>
                ))}
              </ul>
            </section>

            <section className="border border-[#1e2a3d] bg-[#0b111b] p-3.5">
              <h3 className="ops-section-label mb-2 text-slate-200">Exportable Artifacts</h3>
              <div className="space-y-2.5">
                {dataArtifacts.length > 0 && (
                  <div>
                    <p className="mb-1 flex items-center gap-1 font-mono text-[9.5px] text-slate-500 uppercase">
                      <FileSpreadsheet className="h-3 w-3" aria-hidden="true" />
                      Structured Data (CSV / JSON / YAML)
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {dataArtifacts.map((art) => (
                        <a
                          key={art.filename}
                          href={art.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded-[2px] border border-[#2c3c56] bg-[#080d16] px-2 py-1 font-mono text-[10px] text-slate-200 transition hover:border-[#cfa048]/60 hover:text-[#e8c373]"
                        >
                          <Download className="h-2.5 w-2.5" aria-hidden="true" />
                          {art.filename}
                        </a>
                      ))}
                    </div>
                  </div>
                )}

                {chartArtifacts.length > 0 && (
                  <div>
                    <p className="mb-1 flex items-center gap-1 font-mono text-[9.5px] text-slate-500 uppercase">
                      <ImageIcon className="h-3 w-3" aria-hidden="true" />
                      Slide-Ready Figures (PNG)
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {chartArtifacts.map((art) => (
                        <a
                          key={art.filename}
                          href={art.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded-[2px] border border-[#2c3c56] bg-[#080d16] px-2 py-1 font-mono text-[10px] text-slate-200 transition hover:border-[#cfa048]/60 hover:text-[#e8c373]"
                        >
                          <Download className="h-2.5 w-2.5" aria-hidden="true" />
                          {art.filename}
                        </a>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
