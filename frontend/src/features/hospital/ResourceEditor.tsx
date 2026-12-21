import { useEffect, useMemo, useState } from 'react';
import { Database, Save, Users } from 'lucide-react';
import { StatusBadge } from '../../components/StatusBadge';
import { formatMinutes, formatShortTime, humanizeKey } from '../../services/format';
import type {
  AppConfigResponse,
  HospitalView,
  ResourceView,
  SourceTier,
} from '../../types/api';

interface ResourceEditorProps {
  config: AppConfigResponse;
  hospital: HospitalView;
  busyResourceId: string | null;
  onSaveResource: (
    resourceId: string,
    value: boolean | number,
    sourceTier: SourceTier,
  ) => Promise<void>;
  onRequestDiversionToggle: (nextActive: boolean) => void;
}

type KindFilter = 'all' | 'flag' | 'consumable' | 'serial';

export function ResourceEditor({
  config,
  hospital,
  busyResourceId,
  onSaveResource,
  onRequestDiversionToggle,
}: ResourceEditorProps) {
  const [filter, setFilter] = useState<KindFilter>('all');
  const [drafts, setDrafts] = useState<Record<string, boolean | number>>({});
  const [sourceTier, setSourceTier] = useState<SourceTier>('TIER_2');

  // Prefill editor drafts whenever hospital snapshot refreshes.
  useEffect(() => {
    const next: Record<string, boolean | number> = {};
    for (const r of hospital.resources) {
      if (r.value !== null) {
        next[r.resource_id] = r.value;
      } else {
        const def = config.resources[r.resource_id];
        next[r.resource_id] =
          def?.value_type === 'boolean' ? (def.available_boolean_value ?? true) : 0;
      }
    }
    setDrafts(next);
  }, [hospital.hospital_id, hospital.resources, config.resources]);

  const orderedResources = useMemo(() => {
    const list = hospital.resources.filter((r) => filter === 'all' || r.kind === filter);
    // Pin diversion_active at the top for immediate operational visibility.
    return [...list].sort((a, b) => {
      if (a.resource_id === 'diversion_active') return -1;
      if (b.resource_id === 'diversion_active') return 1;
      return a.resource_id.localeCompare(b.resource_id);
    });
  }, [hospital.resources, filter]);

  const maxInbound = useMemo(
    () => Math.max(0, ...hospital.resources.map((r) => r.active_inbound_count)),
    [hospital.resources],
  );

  const renderBooleanLabel = (res: ResourceView, val: boolean) => {
    const okVal = res.available_boolean_value ?? true;
    if (res.resource_id === 'diversion_active') {
      return val ? 'Diverting (Active)' : 'Open (No Diversion)';
    }
    return val === okVal ? 'Available' : 'Unavailable';
  };

  return (
    <section
      data-testid="resource-editor"
      className="rounded-xl border border-[#223047] bg-[#131c2e]/90 p-3.5 shadow-lg shadow-black/20"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Database className="h-4 w-4 text-[#f0ca75]" aria-hidden="true" />
          <h2 className="text-xs font-semibold tracking-wider text-white uppercase">
            Dynamic Resource Editor &mdash; {hospital.hospital_id}
          </h2>
          <span className="rounded bg-[#090f1a] px-1.5 py-0.5 font-mono text-[9.5px] text-slate-400">
            GET /api/config ({Object.keys(config.resources).length})
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Observation source tier"
            value={sourceTier}
            onChange={(e) => setSourceTier(e.target.value as SourceTier)}
            className="rounded border border-[#2e405e] bg-[#0b1322] px-2 py-1 font-mono text-[10px] text-slate-200"
          >
            <option value="TIER_2">TIER_2 (Portal)</option>
            <option value="TIER_1">TIER_1 (HMS Sim)</option>
            <option value="TIER_4">TIER_4 (Crew Feedback)</option>
          </select>
          <div className="flex items-center gap-0.5 rounded-lg border border-[#223047] bg-[#090f1a] p-0.5">
            {(['all', 'flag', 'consumable', 'serial'] as KindFilter[]).map((k) => (
              <button
                key={k}
                type="button"
                onClick={() => setFilter(k)}
                className={`rounded px-2 py-1 text-[10px] font-medium uppercase transition ${
                  filter === k
                    ? 'bg-[#172236] text-[#f0ca75]'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {k}
              </button>
            ))}
          </div>
        </div>
      </div>

      {maxInbound > 0 && (
        <div
          data-testid="inbound-ledger-notice"
          className="mb-3 flex items-center gap-2 rounded-lg border border-[#d4a64a]/35 bg-[#d4a64a]/10 px-3 py-2 text-[11px] text-[#f5dda4]"
        >
          <Users className="h-4 w-4 shrink-0 text-[#f0ca75]" aria-hidden="true" />
          <span>
            <strong>{maxInbound} active acknowledged inbound case(s):</strong> Consumable counts
            show post-snapshot uncommitted units; serial resources (e.g., CT) add queue wait
            without subtracting scanners.
          </span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
        {orderedResources.map((res) => {
          const def = config.resources[res.resource_id];
          const draft = drafts[res.resource_id];
          const isDiversion = res.resource_id === 'diversion_active';
          const isBusy = busyResourceId === res.resource_id;

          return (
            <div
              key={res.resource_id}
              data-testid={`resource-row-${res.resource_id}`}
              className={`rounded-lg border p-2.5 ${
                isDiversion && res.value === true
                  ? 'border-rose-500/50 bg-rose-950/30'
                  : 'border-[#223047] bg-[#0b1322]'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-xs font-semibold text-white">
                      {humanizeKey(res.resource_id)}
                    </span>
                    <span className="rounded bg-slate-800/90 px-1.5 py-0.5 font-mono text-[9px] text-slate-400 uppercase">
                      {res.kind}
                    </span>
                  </div>
                  <p className="mt-0.5 line-clamp-1 text-[10px] text-slate-400">
                    {def?.description || res.description}
                  </p>
                </div>
                <StatusBadge state={res.freshness_state} compact />
              </div>

              {/* Metadata line */}
              <div className="mt-1.5 flex flex-wrap items-center justify-between gap-1 text-[10px] text-slate-400 tabular-nums">
                <span>
                  {res.age_minutes !== null
                    ? `${formatMinutes(res.age_minutes)}m old / TTL ${res.ttl_minutes}m`
                    : `No report / TTL ${res.ttl_minutes}m`}
                </span>
                <span className="font-mono">
                  {res.source_tier ?? '—'} &bull;{' '}
                  {res.observed_at ? formatShortTime(res.observed_at) : 'never'}
                </span>
              </div>

              {/* Shared-resource ledger details */}
              {res.kind === 'consumable' && res.uncommitted_count !== null && (
                <p className="mt-1 text-[10px] text-sky-200 tabular-nums">
                  Reported: <strong>{String(res.value)}</strong> &bull; Uncommitted:{' '}
                  <strong
                    className={res.uncommitted_count <= 0 ? 'text-rose-300' : 'text-emerald-300'}
                  >
                    {res.uncommitted_count}
                  </strong>
                </p>
              )}
              {res.kind === 'serial' && (
                <p className="mt-1 text-[10px] text-slate-300 tabular-nums">
                  Service est.: {def?.default_service_minutes ?? 0}m/case
                  {res.serial_queue_minutes > 0 && (
                    <span className="ml-1.5 font-semibold text-amber-300">
                      &bull; Inbound queue +{formatMinutes(res.serial_queue_minutes)}m
                    </span>
                  )}
                </p>
              )}

              {/* Edit controls */}
              <div className="mt-2 flex items-center justify-between gap-2 border-t border-[#1e2c42] pt-2">
                {isDiversion ? (
                  <>
                    <span
                      className={`text-[11px] font-semibold ${
                        res.value === true ? 'text-rose-300' : 'text-emerald-300'
                      }`}
                    >
                      {res.value === true ? 'DIVERTING ACTIVE' : 'Open (Not diverting)'}
                    </span>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => onRequestDiversionToggle(res.value !== true)}
                      className={`rounded px-2.5 py-1 text-[10.5px] font-semibold transition disabled:opacity-50 ${
                        res.value === true
                          ? 'bg-emerald-600 text-white hover:bg-emerald-500'
                          : 'bg-rose-600 text-white hover:bg-rose-500'
                      }`}
                    >
                      {res.value === true ? 'Clear Diversion' : 'Activate Diversion'}
                    </button>
                  </>
                ) : res.value_type === 'boolean' ? (
                  <>
                    <select
                      aria-label={`Set ${humanizeKey(res.resource_id)}`}
                      value={String(Boolean(draft))}
                      onChange={(e) =>
                        setDrafts((prev) => ({
                          ...prev,
                          [res.resource_id]: e.target.value === 'true',
                        }))
                      }
                      className="flex-1 rounded border border-[#2e405e] bg-[#090f1a] px-2 py-1 text-[11px] text-white"
                    >
                      <option value="true">{renderBooleanLabel(res, true)}</option>
                      <option value="false">{renderBooleanLabel(res, false)}</option>
                    </select>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() =>
                        void onSaveResource(res.resource_id, Boolean(draft), sourceTier)
                      }
                      className="inline-flex items-center gap-1 rounded bg-[#d4a64a] px-2.5 py-1 text-[10.5px] font-semibold text-[#090f1a] transition hover:bg-[#e3b960] disabled:opacity-50"
                    >
                      <Save className="h-3 w-3" aria-hidden="true" />
                      {isBusy ? '...' : 'Update'}
                    </button>
                  </>
                ) : (
                  <>
                    <input
                      type="number"
                      min={0}
                      step={1}
                      aria-label={`Set ${humanizeKey(res.resource_id)}`}
                      value={typeof draft === 'number' ? draft : 0}
                      onChange={(e) =>
                        setDrafts((prev) => ({
                          ...prev,
                          [res.resource_id]: Math.max(0, Math.floor(Number(e.target.value) || 0)),
                        }))
                      }
                      className="w-24 rounded border border-[#2e405e] bg-[#090f1a] px-2 py-1 font-mono text-[11px] text-white tabular-nums"
                    />
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() =>
                        void onSaveResource(
                          res.resource_id,
                          Math.max(0, Math.floor(Number(draft) || 0)),
                          sourceTier,
                        )
                      }
                      className="inline-flex items-center gap-1 rounded bg-[#d4a64a] px-2.5 py-1 text-[10.5px] font-semibold text-[#090f1a] transition hover:bg-[#e3b960] disabled:opacity-50"
                    >
                      <Save className="h-3 w-3" aria-hidden="true" />
                      {isBusy ? '...' : 'Update'}
                    </button>
                  </>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
