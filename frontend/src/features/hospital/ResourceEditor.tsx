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
      className="border border-[#1e2a3d] bg-[#0b111b]"
    >
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1e2a3d] bg-[#0e1522] px-3.5 py-2">
        <div className="flex items-center gap-2">
          <Database className="h-3.5 w-3.5 text-[#cfa048]" aria-hidden="true" />
          <h2 className="ops-section-label text-slate-200">
            Resource Availability Ledger &mdash; {hospital.hospital_id}
          </h2>
          <span className="font-mono text-[9.5px] text-slate-400">
            ({Object.keys(config.resources).length} YAML definitions)
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Observation source tier"
            value={sourceTier}
            onChange={(e) => setSourceTier(e.target.value as SourceTier)}
            className="ops-control px-2 py-0.5 font-mono text-[10px]"
          >
            <option value="TIER_2" className="bg-[#0b111b]">TIER_2 (Portal)</option>
            <option value="TIER_1" className="bg-[#0b111b]">TIER_1 (HMS Sim)</option>
            <option value="TIER_4" className="bg-[#0b111b]">TIER_4 (Crew)</option>
          </select>

          <div className="flex items-center divide-x divide-[#1e2a3d] border border-[#2c3c56] bg-[#080d16]">
            {(['all', 'flag', 'consumable', 'serial'] as KindFilter[]).map((k) => (
              <button
                key={k}
                type="button"
                onClick={() => setFilter(k)}
                className={`px-2 py-0.5 font-mono text-[9.5px] uppercase transition ${
                  filter === k
                    ? 'bg-[#1a2437] text-[#e8c373]'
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
          className="flex items-center gap-2 border-b border-l-2 border-[#1e2a3d] border-l-[#cfa048] bg-[#14171d] px-3.5 py-1.5 text-[11px] text-[#f0d8a0]"
        >
          <Users className="h-3.5 w-3.5 shrink-0 text-[#e8c373]" aria-hidden="true" />
          <span>
            <strong>{maxInbound} active acknowledged inbound case(s):</strong> Consumable counts
            show post-snapshot uncommitted units; serial resources (e.g., CT) add queue wait
            without subtracting scanners.
          </span>
        </div>
      )}

      {/* Structured ED Resource Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-[11px]">
          <thead className="border-b border-[#1e2a3d] bg-[#090e16] font-mono text-[9.5px] tracking-wider text-slate-400 uppercase">
            <tr>
              <th className="px-3.5 py-2 font-medium">Resource / Type</th>
              <th className="px-2 py-2 font-medium">Freshness</th>
              <th className="px-2 py-2 font-medium">Age / TTL</th>
              <th className="px-2 py-2 font-medium">Inbound / Ledger</th>
              <th className="px-2 py-2 font-medium">Source</th>
              <th className="px-3.5 py-2 text-right font-medium">Update Value</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1a2437] tabular-nums">
            {orderedResources.map((res) => {
              const def = config.resources[res.resource_id];
              const draft = drafts[res.resource_id];
              const isDiversion = res.resource_id === 'diversion_active';
              const isBusy = busyResourceId === res.resource_id;

              return (
                <tr
                  key={res.resource_id}
                  data-testid={`resource-row-${res.resource_id}`}
                  className={
                    isDiversion && res.value === true
                      ? 'bg-[#221217]'
                      : 'hover:bg-[#0f1623]'
                  }
                >
                  <td className="px-3.5 py-2">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-white">
                        {humanizeKey(res.resource_id)}
                      </span>
                      <span className="font-mono text-[9.5px] text-slate-400 uppercase">
                        {res.kind}
                      </span>
                    </div>
                  </td>

                  <td className="px-2 py-2">
                    <StatusBadge state={res.freshness_state} compact />
                  </td>

                  <td className="px-2 py-2 font-mono text-[10px] text-slate-300">
                    {res.age_minutes !== null
                      ? `${formatMinutes(res.age_minutes)}m / ${res.ttl_minutes}m`
                      : `No report / ${res.ttl_minutes}m`}
                  </td>

                  <td className="px-2 py-2 text-[10.5px]">
                    {res.kind === 'consumable' && res.uncommitted_count !== null ? (
                      <span className="font-mono text-slate-300">
                        Rep {String(res.value)} &bull;{' '}
                        <strong
                          className={
                            res.uncommitted_count <= 0 ? 'text-[#f0838b]' : 'text-[#5cd6a6]'
                          }
                        >
                          Uncommitted: {res.uncommitted_count}
                        </strong>
                      </span>
                    ) : res.kind === 'serial' ? (
                      <span className="font-mono text-slate-300">
                        {def?.default_service_minutes ?? 0}m/case
                        {res.serial_queue_minutes > 0 && (
                          <strong className="ml-1 text-[#f0b95a]">
                            Inbound queue +{formatMinutes(res.serial_queue_minutes)}m
                          </strong>
                        )}
                      </span>
                    ) : (
                      <span className="font-mono text-[10px] text-slate-500">—</span>
                    )}
                  </td>

                  <td className="px-2 py-2 font-mono text-[10px] text-slate-300">
                    {res.source_tier ?? '—'}{' '}
                    <span className="text-slate-500">&bull;</span>{' '}
                    {res.observed_at ? formatShortTime(res.observed_at) : 'never'}
                  </td>

                  <td className="px-3.5 py-2 text-right">
                    <div className="inline-flex items-center justify-end gap-1.5">
                      {isDiversion ? (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => onRequestDiversionToggle(res.value !== true)}
                          className={`rounded-[3px] px-2.5 py-1 text-[10.5px] font-semibold transition disabled:opacity-50 ${
                            res.value === true
                              ? 'bg-[#2a936b] text-white hover:bg-[#34b887]'
                              : 'bg-[#c94a54] text-white hover:bg-[#d85963]'
                          }`}
                        >
                          {res.value === true ? 'Clear Diversion' : 'Activate Diversion'}
                        </button>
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
                            className="ops-control px-2 py-1 text-[10.5px]"
                          >
                            <option value="true" className="bg-[#0b111b]">
                              {renderBooleanLabel(res, true)}
                            </option>
                            <option value="false" className="bg-[#0b111b]">
                              {renderBooleanLabel(res, false)}
                            </option>
                          </select>
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() =>
                              void onSaveResource(res.resource_id, Boolean(draft), sourceTier)
                            }
                            className="inline-flex items-center gap-1 rounded-[3px] border border-[#2c3c56] bg-[#101724] px-2 py-1 text-[10.5px] font-medium text-slate-200 transition hover:border-[#cfa048]/70 hover:text-[#e8c373] disabled:opacity-50"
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
                                [res.resource_id]: Math.max(
                                  0,
                                  Math.floor(Number(e.target.value) || 0),
                                ),
                              }))
                            }
                            className="ops-control w-16 px-2 py-1 font-mono text-[10.5px] tabular-nums"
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
                            className="inline-flex items-center gap-1 rounded-[3px] border border-[#2c3c56] bg-[#101724] px-2 py-1 text-[10.5px] font-medium text-slate-200 transition hover:border-[#cfa048]/70 hover:text-[#e8c373] disabled:opacity-50"
                          >
                            <Save className="h-3 w-3" aria-hidden="true" />
                            {isBusy ? '...' : 'Update'}
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
