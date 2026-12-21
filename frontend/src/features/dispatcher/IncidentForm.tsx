import { useEffect, useMemo, useState } from 'react';
import { AlertCircle, Info, Plus, Send } from 'lucide-react';
import { humanizeKey } from '../../services/format';
import type {
  AppConfigResponse,
  CreateIncidentPayload,
  IncidentSummaryView,
  SeverityLevel,
} from '../../types/api';

interface IncidentFormProps {
  config: AppConfigResponse;
  incidents: IncidentSummaryView[];
  selectedIncidentId: string | null;
  submitting: boolean;
  onSelectIncident: (incidentId: string) => void;
  onCreateIncident: (payload: CreateIncidentPayload) => Promise<void>;
}

const AGE_BANDS = ['0-12', '13-17', '18-34', '35-44', '45-54', '55-64', '65-74', '75+'];

export function IncidentForm({
  config,
  incidents,
  selectedIncidentId,
  submitting,
  onSelectIncident,
  onCreateIncident,
}: IncidentFormProps) {
  const pathwayIds = useMemo(() => Object.keys(config.pathways), [config.pathways]);
  const originIds = useMemo(() => Object.keys(config.demo_origins), [config.demo_origins]);

  const [pathwayId, setPathwayId] = useState<string>(
    pathwayIds.includes('STROKE') ? 'STROKE' : (pathwayIds[0] ?? ''),
  );
  const [originId, setOriginId] = useState<string>(originIds[0] ?? 'ghatkopar_west_corridor');
  const [severity, setSeverity] = useState<SeverityLevel>('CRITICAL');
  const [ageBand, setAgeBand] = useState<string>('55-64');
  const [lkwMinutes, setLkwMinutes] = useState<string>('45');
  const [spo2, setSpo2] = useState<string>('96');
  const [hr, setHr] = useState<string>('92');
  const [bp, setBp] = useState<string>('158/94');
  const [interventions, setInterventions] = useState<string>('IV line placed');
  const [intakeFlags, setIntakeFlags] = useState<Record<string, boolean>>({});
  const [formError, setFormError] = useState<string | null>(null);

  const activePathway = config.pathways[pathwayId];

  // Reset intake flags to backend YAML defaults whenever pathway changes.
  useEffect(() => {
    if (!activePathway) return;
    setIntakeFlags({ ...activePathway.intake_flags });
  }, [activePathway]);

  const conditionalLabelsByFlag = useMemo(() => {
    const map: Record<string, string[]> = {};
    if (!activePathway) return map;
    for (const cond of activePathway.conditional_requirements) {
      map[cond.when_flag] = map[cond.when_flag] ?? [];
      map[cond.when_flag].push(`${cond.type}: ${humanizeKey(cond.key)}`);
    }
    return map;
  }, [activePathway]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (!pathwayId || !originId) {
      setFormError('Select both an emergency pathway and an incident origin.');
      return;
    }
    const parsedLkw = lkwMinutes.trim() === '' ? null : Number(lkwMinutes);
    if (parsedLkw !== null && (Number.isNaN(parsedLkw) || parsedLkw < 0)) {
      setFormError('Last-known-well minutes must be a non-negative number.');
      return;
    }
    try {
      await onCreateIncident({
        pathway_id: pathwayId,
        origin_id: originId,
        severity,
        intake_flags: intakeFlags,
        age_band: ageBand,
        synthetic_vitals: {
          bp: bp.trim() || '120/80',
          hr_bpm: Number(hr) || 0,
          spo2_pct: Number(spo2) || 0,
        },
        last_known_well_minutes_ago: parsedLkw,
        interventions_given: interventions
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
      });
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Failed to create incident.');
    }
  };

  return (
    <div className="space-y-3">
      <section className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3.5 shadow-lg shadow-black/20">
        <div className="mb-3 flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-1.5">
            <Plus className="h-4 w-4 shrink-0 text-[#f0ca75]" aria-hidden="true" />
            <h2 className="truncate text-xs font-semibold tracking-wider text-white uppercase">
              New Incident
            </h2>
          </div>
          <span className="shrink-0 rounded bg-[#090f1a] px-1.5 py-0.5 font-mono text-[9.5px] text-slate-400">
            YAML-driven
          </span>
        </div>

        <form onSubmit={handleSubmit} className="space-y-2.5">
          <div>
            <label
              htmlFor="incident-pathway"
              className="mb-1 block text-[11px] font-medium text-slate-300"
            >
              Emergency Pathway ({pathwayIds.length} configured)
            </label>
            <select
              id="incident-pathway"
              value={pathwayId}
              onChange={(e) => setPathwayId(e.target.value)}
              className="w-full rounded-lg border border-[#2e405e] bg-[#090f1a] px-2.5 py-1.5 text-xs text-white focus:border-[#d4a64a] focus:outline-none focus:ring-1 focus:ring-[#d4a64a]"
            >
              {pathwayIds.map((pid) => (
                <option key={pid} value={pid}>
                  {humanizeKey(pid)} ({pid})
                </option>
              ))}
            </select>
            {activePathway && (
              <p className="mt-1 text-[10px] text-slate-400">
                {activePathway.time_critical ? 'Time-critical' : 'Standard'} &bull; Default prep{' '}
                {activePathway.prep_minutes_default}m &bull; Stale guardrail tolerance{' '}
                <span className="font-mono text-[#f0ca75]">
                  +{activePathway.stale_resource_eta_tolerance_minutes}m
                </span>
              </p>
            )}
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label
                htmlFor="incident-origin"
                className="mb-1 block text-[11px] font-medium text-slate-300"
              >
                Origin (Simulated Pin)
              </label>
              <select
                id="incident-origin"
                value={originId}
                onChange={(e) => setOriginId(e.target.value)}
                className="w-full rounded-lg border border-[#2e405e] bg-[#090f1a] px-2 py-1.5 text-[11px] text-white focus:border-[#d4a64a] focus:outline-none"
              >
                {originIds.map((oid) => (
                  <option key={oid} value={oid}>
                    {config.demo_origins[oid].label.replace(' (SIMULATED pin)', '')}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label
                htmlFor="incident-severity"
                className="mb-1 block text-[11px] font-medium text-slate-300"
              >
                Severity
              </label>
              <select
                id="incident-severity"
                value={severity}
                onChange={(e) => setSeverity(e.target.value as SeverityLevel)}
                className="w-full rounded-lg border border-[#2e405e] bg-[#090f1a] px-2 py-1.5 text-[11px] text-white focus:border-[#d4a64a] focus:outline-none"
              >
                <option value="CRITICAL">CRITICAL</option>
                <option value="HIGH">HIGH</option>
                <option value="MODERATE">MODERATE</option>
              </select>
            </div>
          </div>

          {/* Dynamic intake flags from GET /api/config */}
          {activePathway && Object.keys(activePathway.intake_flags).length > 0 && (
            <fieldset className="rounded-lg border border-[#223047] bg-[#0b1322] p-2.5">
              <legend className="px-1 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
                Conditional Intake Flags
              </legend>
              <div className="space-y-1.5">
                {Object.keys(activePathway.intake_flags).map((flagKey) => {
                  const effects = conditionalLabelsByFlag[flagKey] ?? [];
                  return (
                    <label
                      key={flagKey}
                      className="flex cursor-pointer items-start gap-2 rounded px-1 py-0.5 text-[11px] text-slate-200 hover:bg-[#131c2e]"
                    >
                      <input
                        type="checkbox"
                        checked={Boolean(intakeFlags[flagKey])}
                        onChange={(e) =>
                          setIntakeFlags((prev) => ({ ...prev, [flagKey]: e.target.checked }))
                        }
                        className="mt-0.5 h-3.5 w-3.5 rounded border-slate-600 bg-[#090f1a] accent-[#d4a64a]"
                      />
                      <span className="leading-snug">
                        <span className="font-medium">{humanizeKey(flagKey)}</span>
                        {effects.length > 0 && (
                          <span className="block text-[10px] text-slate-400">
                            Requires: {effects.join(', ')}
                          </span>
                        )}
                      </span>
                    </label>
                  );
                })}
              </div>
            </fieldset>
          )}

          {/* Minimal synthetic clinical fields (no PII) */}
          <div className="rounded-lg border border-[#223047] bg-[#0b1322] p-2.5">
            <p className="mb-2 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
              Synthetic Handover Fields (No PII)
            </p>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="age-band" className="mb-0.5 block text-[10px] text-slate-400">
                  Age Band
                </label>
                <select
                  id="age-band"
                  value={ageBand}
                  onChange={(e) => setAgeBand(e.target.value)}
                  className="w-full rounded border border-[#2e405e] bg-[#090f1a] px-2 py-1 text-[11px] text-white"
                >
                  {AGE_BANDS.map((band) => (
                    <option key={band} value={band}>
                      {band}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="lkw-min" className="mb-0.5 block text-[10px] text-slate-400">
                  LKW (min ago)
                </label>
                <input
                  id="lkw-min"
                  type="number"
                  min={0}
                  value={lkwMinutes}
                  onChange={(e) => setLkwMinutes(e.target.value)}
                  className="w-full rounded border border-[#2e405e] bg-[#090f1a] px-2 py-1 font-mono text-[11px] text-white tabular-nums"
                />
              </div>
            </div>
            <div className="mt-2 grid grid-cols-3 gap-1.5">
              <div>
                <label htmlFor="vital-bp" className="mb-0.5 block text-[10px] text-slate-400">
                  BP
                </label>
                <input
                  id="vital-bp"
                  value={bp}
                  onChange={(e) => setBp(e.target.value)}
                  className="w-full rounded border border-[#2e405e] bg-[#090f1a] px-1.5 py-1 font-mono text-[11px] text-white"
                />
              </div>
              <div>
                <label htmlFor="vital-hr" className="mb-0.5 block text-[10px] text-slate-400">
                  HR
                </label>
                <input
                  id="vital-hr"
                  type="number"
                  value={hr}
                  onChange={(e) => setHr(e.target.value)}
                  className="w-full rounded border border-[#2e405e] bg-[#090f1a] px-1.5 py-1 font-mono text-[11px] text-white tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="vital-spo2" className="mb-0.5 block text-[10px] text-slate-400">
                  SpO₂ %
                </label>
                <input
                  id="vital-spo2"
                  type="number"
                  value={spo2}
                  onChange={(e) => setSpo2(e.target.value)}
                  className="w-full rounded border border-[#2e405e] bg-[#090f1a] px-1.5 py-1 font-mono text-[11px] text-white tabular-nums"
                />
              </div>
            </div>
            <div className="mt-2">
              <label htmlFor="interventions" className="mb-0.5 block text-[10px] text-slate-400">
                Interventions (comma-separated)
              </label>
              <input
                id="interventions"
                value={interventions}
                onChange={(e) => setInterventions(e.target.value)}
                className="w-full rounded border border-[#2e405e] bg-[#090f1a] px-2 py-1 text-[11px] text-white"
              />
            </div>
          </div>

          <p className="flex items-start gap-1.5 text-[10px] leading-snug text-slate-400">
            <Info className="mt-0.5 h-3 w-3 shrink-0 text-[#d4a64a]" aria-hidden="true" />
            <span>
              Illustrative pathway rules only — clinician review required. Advisory ranking; never
              diagnoses or auto-dispatches.
            </span>
          </p>

          {formError && (
            <div className="flex items-start gap-1.5 rounded-md border border-rose-500/40 bg-rose-950/50 px-2.5 py-1.5 text-[11px] text-rose-200">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>{formError}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#d4a64a] px-3 py-2 text-xs font-semibold text-[#090f1a] shadow transition hover:bg-[#e3b960] disabled:opacity-60"
          >
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
            {submitting ? 'Evaluating Hospitals...' : 'Create Incident & Rank'}
          </button>
        </form>
      </section>

      {/* Active incidents list */}
      <section className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3">
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-[11px] font-semibold tracking-wider text-slate-300 uppercase">
            Active Incidents
          </h3>
          <span className="rounded bg-[#090f1a] px-1.5 py-0.5 font-mono text-[10px] text-slate-400 tabular-nums">
            {incidents.length}
          </span>
        </div>
        {incidents.length === 0 ? (
          <p className="py-2 text-center text-[11px] text-slate-500">
            No active incidents yet. Create one above.
          </p>
        ) : (
          <div className="max-h-40 space-y-1.5 overflow-y-auto pr-0.5">
            {incidents.map((inc) => {
              const active = inc.incident_id === selectedIncidentId;
              return (
                <button
                  key={inc.incident_id}
                  type="button"
                  onClick={() => onSelectIncident(inc.incident_id)}
                  className={`flex w-full items-center justify-between rounded-lg border px-2.5 py-2 text-left transition ${
                    active
                      ? 'border-[#d4a64a]/60 bg-[#d4a64a]/10 text-white'
                      : 'border-[#223047] bg-[#0b1322] text-slate-300 hover:border-[#2e405e] hover:bg-[#172236]'
                  }`}
                >
                  <div>
                    <div className="flex items-center gap-1.5">
                      <span className="font-mono text-xs font-semibold text-white">
                        {inc.incident_id}
                      </span>
                      <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[9px] font-medium text-slate-300">
                        {inc.pathway_id}
                      </span>
                    </div>
                    <p className="mt-0.5 text-[10px] text-slate-400">
                      Plan A:{' '}
                      <span className="font-mono text-emerald-300">
                        {inc.plan_a_hospital_id ?? 'NONE'}
                      </span>
                      {inc.selected_destination_id && (
                        <>
                          {' '}
                          &bull; Override:{' '}
                          <span className="font-mono text-[#f0ca75]">
                            {inc.selected_destination_id}
                          </span>
                        </>
                      )}
                    </p>
                  </div>
                  {inc.manual_dispatcher_review_required && (
                    <span className="rounded border border-amber-500/40 bg-amber-500/15 px-1.5 py-0.5 text-[9px] font-semibold text-amber-300">
                      REVIEW
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
