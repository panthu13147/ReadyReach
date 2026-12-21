import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ErrorState, LoadingState } from '../components/EmptyErrorState';
import { DispatcherView } from '../features/dispatcher/DispatcherView';
import { HospitalConsoleView } from '../features/hospital/HospitalView';
import { SimulationView } from '../features/simulation/SimulationView';
import { api } from '../services/api';
import {
  clearOfflineQueue,
  createOfflineEvent,
  enqueueOfflineEvent,
  loadCachedSnapshot,
  loadOfflineQueue,
  saveCachedSnapshot,
} from '../services/offlineCache';
import { LiveEventClient, type ConnectionMode } from '../services/ws';
import type {
  AppConfigResponse,
  HealthResponse,
  HospitalView,
  IncidentDetailResponse,
  IncidentSummaryView,
  QueuedOfflineEvent,
  SimulationEventType,
  SimulationStateView,
  SyncConflict,
} from '../types/api';
import { Layout, type DemoRole, type WorkspaceTab } from './Layout';

export function App() {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('dispatcher');
  const [demoRole, setDemoRole] = useState<DemoRole>('dispatcher');
  const [lastHospitalId, setLastHospitalId] = useState<string>('H1');

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [config, setConfig] = useState<AppConfigResponse | null>(null);
  const [simState, setSimState] = useState<SimulationStateView | null>(null);
  const [hospitals, setHospitals] = useState<HospitalView[]>([]);
  const [scopedHospital, setScopedHospital] = useState<HospitalView | null>(null);
  const [hospitalLoading, setHospitalLoading] = useState(false);
  const [hospitalError, setHospitalError] = useState<string | null>(null);

  const [incidents, setIncidents] = useState<IncidentSummaryView[]>([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [detail, setDetail] = useState<IncidentDetailResponse | null>(null);

  const [offlineQueue, setOfflineQueue] = useState<QueuedOfflineEvent[]>(() => loadOfflineQueue());
  const [cacheSavedAt, setCacheSavedAt] = useState<string | null>(() => loadCachedSnapshot().savedAt);
  const [lastSyncSummary, setLastSyncSummary] = useState<{
    applied: number;
    deduped: number;
    conflicts: SyncConflict[];
  } | null>(null);

  const [bootLoading, setBootLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [bootError, setBootError] = useState<string | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [backendReachable, setBackendReachable] = useState(true);
  const [connectionMode, setConnectionMode] = useState<ConnectionMode>('connecting');

  const selectedIncidentRef = useRef<string | null>(null);
  selectedIncidentRef.current = selectedIncidentId;

  const activeHospitalIdRef = useRef<string | null>(null);
  activeHospitalIdRef.current =
    demoRole !== 'dispatcher' && demoRole !== 'sim_operator' ? demoRole : null;

  const hospitalIds = useMemo(() => hospitals.map((h) => h.hospital_id), [hospitals]);
  const isUsingCache = !backendReachable || Boolean(simState?.offline_mode);

  const fetchScopedHospital = useCallback(async (hospitalId: string, silent = false) => {
    if (!silent) setHospitalLoading(true);
    setHospitalError(null);
    try {
      const hView = await api.getHospital(hospitalId);
      setScopedHospital(hView);
      setBackendReachable(true);
    } catch (err) {
      setHospitalError(
        err instanceof Error ? err.message : `Unable to fetch Hospital ${hospitalId}.`,
      );
      setBackendReachable(false);
    } finally {
      if (!silent) setHospitalLoading(false);
    }
  }, []);

  const fetchDetail = useCallback(async (incidentId: string, silent = false) => {
    if (!silent) setDetailLoading(true);
    setDetailError(null);
    try {
      const full = await api.getIncident(incidentId);
      setDetail(full);
      setCacheSavedAt(saveCachedSnapshot({ detail: full }));
      setBackendReachable(true);
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Unable to fetch incident detail.');
      setBackendReachable(false);
    } finally {
      if (!silent) setDetailLoading(false);
    }
  }, []);

  const refreshLive = useCallback(
    async (silent = true) => {
      try {
        const [nextHealth, nextSim, hospRes, incRes] = await Promise.all([
          api.getHealth(),
          api.getSimulationState(),
          api.listHospitals(),
          api.listIncidents(),
        ]);
        setHealth(nextHealth);
        setSimState(nextSim);
        setHospitals(hospRes.hospitals);
        setIncidents(incRes.incidents);
        setBackendReachable(true);
        setCacheSavedAt(saveCachedSnapshot({ hospitals: hospRes.hospitals, simState: nextSim }));

        const currentId = selectedIncidentRef.current;
        if (currentId && incRes.incidents.some((i) => i.incident_id === currentId)) {
          await fetchDetail(currentId, silent);
        } else if (!currentId && incRes.incidents.length > 0) {
          const firstId = incRes.incidents[0].incident_id;
          setSelectedIncidentId(firstId);
          await fetchDetail(firstId, silent);
        } else if (currentId && !incRes.incidents.some((i) => i.incident_id === currentId)) {
          setSelectedIncidentId(null);
          setDetail(null);
        }

        const activeHid = activeHospitalIdRef.current;
        if (activeHid) {
          await fetchScopedHospital(activeHid, silent);
        }
      } catch (err) {
        setBackendReachable(false);
        // Hydrate cached snapshot cleanly when backend becomes unreachable.
        const cached = loadCachedSnapshot();
        if (cached.savedAt) setCacheSavedAt(cached.savedAt);
        if (cached.hospitals && hospitals.length === 0) setHospitals(cached.hospitals);
        if (cached.simState && !simState) setSimState(cached.simState);
        if (cached.detail && !detail) setDetail(cached.detail);
        if (!silent) {
          setBootError(err instanceof Error ? err.message : 'Failed to connect to backend.');
        }
      }
    },
    [detail, fetchDetail, fetchScopedHospital, hospitals.length, simState],
  );

  const bootstrap = useCallback(async () => {
    setBootLoading(true);
    setBootError(null);
    try {
      const [nextHealth, nextConfig, nextSim, hospRes, incRes] = await Promise.all([
        api.getHealth(),
        api.getConfig(),
        api.getSimulationState(),
        api.listHospitals(),
        api.listIncidents(),
      ]);
      setHealth(nextHealth);
      setConfig(nextConfig);
      setSimState(nextSim);
      setHospitals(hospRes.hospitals);
      setIncidents(incRes.incidents);
      setBackendReachable(true);
      setCacheSavedAt(saveCachedSnapshot({ hospitals: hospRes.hospitals, simState: nextSim }));

      if (incRes.incidents.length > 0) {
        const target = selectedIncidentRef.current ?? incRes.incidents[0].incident_id;
        setSelectedIncidentId(target);
        await fetchDetail(target, true);
      } else {
        setSelectedIncidentId(null);
        setDetail(null);
      }
      if (hospRes.hospitals.length > 0) {
        setLastHospitalId((prev) =>
          hospRes.hospitals.some((h) => h.hospital_id === prev)
            ? prev
            : hospRes.hospitals[0].hospital_id,
        );
      }
    } catch (err) {
      setBackendReachable(false);
      const cached = loadCachedSnapshot();
      if (cached.hospitals) setHospitals(cached.hospitals);
      if (cached.simState) setSimState(cached.simState);
      if (cached.detail) setDetail(cached.detail);
      if (cached.savedAt) setCacheSavedAt(cached.savedAt);
      setBootError(
        err instanceof Error ? err.message : 'Could not reach the ReadyReach FastAPI backend.',
      );
    } finally {
      setBootLoading(false);
    }
  }, [fetchDetail]);

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

  useEffect(() => {
    const client = new LiveEventClient({
      onEvent: () => {
        void refreshLive(true);
      },
      onPoll: () => {
        void refreshLive(true);
      },
      onStatusChange: (status) => {
        setConnectionMode(status);
      },
      pollIntervalMs: 3000,
      reconnectDelayMs: 3500,
    });
    client.start();
    return () => {
      client.stop();
    };
  }, [refreshLive]);

  const handleRoleChange = (nextRole: DemoRole) => {
    setDemoRole(nextRole);
    if (nextRole === 'dispatcher') {
      setActiveTab('dispatcher');
      setScopedHospital(null);
    } else if (nextRole === 'sim_operator') {
      setActiveTab('simulation');
      setScopedHospital(null);
    } else {
      setLastHospitalId(nextRole);
      setActiveTab('hospital');
      setScopedHospital(null);
      void fetchScopedHospital(nextRole, false);
    }
  };

  const handleTabChange = (tab: WorkspaceTab) => {
    setActiveTab(tab);
    if (tab === 'hospital' && (demoRole === 'dispatcher' || demoRole === 'sim_operator')) {
      const target = lastHospitalId || hospitalIds[0] || 'H1';
      setDemoRole(target);
      setScopedHospital(null);
      void fetchScopedHospital(target, false);
    } else if (tab === 'dispatcher' && demoRole !== 'dispatcher') {
      setDemoRole('dispatcher');
    } else if (tab === 'simulation' && demoRole !== 'sim_operator') {
      setDemoRole('sim_operator');
    }
  };

  const handleSelectIncident = (incidentId: string) => {
    setSelectedIncidentId(incidentId);
    void fetchDetail(incidentId, false);
  };

  const handleIncidentCreated = async (newDetail: IncidentDetailResponse) => {
    setSelectedIncidentId(newDetail.incident.incident_id);
    setDetail(newDetail);
    setCacheSavedAt(saveCachedSnapshot({ detail: newDetail }));
    await refreshLive(true);
  };

  const handleSyncOfflineQueue = useCallback(async () => {
    const queued = loadOfflineQueue();
    if (queued.length === 0) return;
    const res = await api.sendSimulationEvent('SYNC_OFFLINE_QUEUE', {
      events: queued.map((q) => ({
        event_id: q.event_id,
        event_type: q.event_type,
        payload: q.payload,
        base_observed_at: q.base_observed_at,
      })),
    });
    clearOfflineQueue();
    setOfflineQueue([]);
    setLastSyncSummary({
      applied: res.details.applied_ids?.length ?? 0,
      deduped: res.details.deduped_ids?.length ?? 0,
      conflicts: res.details.conflicts ?? [],
    });
    await refreshLive(true);
  }, [refreshLive]);

  const handleDispatchSimEvent = async (
    eventType: SimulationEventType,
    payload: Record<string, unknown>,
    label: string,
    baseObservedAt?: string | null,
  ) => {
    const offlineNow = Boolean(simState?.offline_mode) || !backendReachable;
    if (offlineNow && eventType !== 'SET_OFFLINE') {
      const item = createOfflineEvent(eventType, payload, label, baseObservedAt);
      setOfflineQueue(enqueueOfflineEvent(item));
      return;
    }

    const res = await api.sendSimulationEvent(eventType, payload);
    setSimState(res.simulation_state);
    if (eventType === 'SPAWN_SECOND_INCIDENT' && res.details?.spawned_incident) {
      const spawned = res.details.spawned_incident as { incident_id: string };
      setSelectedIncidentId(spawned.incident_id);
      await fetchDetail(spawned.incident_id, true);
    }
    if (eventType === 'SET_OFFLINE' && payload.offline === false && loadOfflineQueue().length > 0) {
      await handleSyncOfflineQueue();
      return;
    }
    await refreshLive(true);
  };

  const handleResetScenario = async (scenarioId: string) => {
    await api.resetSimulation(scenarioId);
    clearOfflineQueue();
    setOfflineQueue([]);
    setLastSyncSummary(null);
    setSelectedIncidentId(null);
    setDetail(null);
    await refreshLive(true);
  };

  const handleEnsureStrokeIncident = async () => {
    const created = await api.createIncident({
      pathway_id: 'STROKE',
      origin_id: 'ghatkopar_west_corridor',
      severity: 'CRITICAL',
      intake_flags: {},
      age_band: '55-64',
      synthetic_vitals: { bp: '158/94', hr_bpm: 92, spo2_pct: 96 },
      last_known_well_minutes_ago: 45,
      interventions_given: ['IV line placed'],
    });
    const full = await api.getIncident(created.incident.incident_id);
    await handleIncidentCreated(full);
  };

  return (
    <Layout
      activeTab={activeTab}
      onTabChange={handleTabChange}
      demoRole={demoRole}
      hospitalIds={hospitalIds}
      onRoleChange={handleRoleChange}
      health={health}
      connectionMode={connectionMode}
      backendReachable={backendReachable}
      isUsingCache={isUsingCache}
      cacheSavedAt={cacheSavedAt}
    >
      {bootLoading ? (
        <LoadingState label="Connecting to ReadyReach FastAPI backend & loading YAML pathways..." />
      ) : bootError || !config ? (
        <div className="mx-auto max-w-2xl py-8">
          <ErrorState
            title="Unable to initialize ReadyReach Console"
            message={
              bootError ?? 'Start the FastAPI backend at http://127.0.0.1:8000 and retry.'
            }
            onRetry={() => void bootstrap()}
          />
        </div>
      ) : activeTab === 'dispatcher' ? (
        <DispatcherView
          config={config}
          hospitals={hospitals}
          incidents={incidents}
          detail={detail}
          loadingDetail={detailLoading}
          error={detailError}
          trafficScenario={simState?.traffic_scenario ?? 'normal'}
          offlineMode={isUsingCache}
          onRetry={() => {
            if (selectedIncidentId) void fetchDetail(selectedIncidentId, false);
            else void refreshLive(false);
          }}
          onSelectIncident={handleSelectIncident}
          onIncidentCreated={handleIncidentCreated}
          onRefreshAll={() => refreshLive(true)}
        />
      ) : activeTab === 'hospital' ? (
        <HospitalConsoleView
          config={config}
          hospitalId={
            demoRole !== 'dispatcher' && demoRole !== 'sim_operator'
              ? demoRole
              : lastHospitalId
          }
          hospital={scopedHospital}
          loading={hospitalLoading}
          error={hospitalError}
          simNow={health?.sim_now ?? null}
          onRetry={() => {
            const target =
              demoRole !== 'dispatcher' && demoRole !== 'sim_operator'
                ? demoRole
                : lastHospitalId;
            void fetchScopedHospital(target, false);
          }}
          onStateMutated={() => refreshLive(true)}
        />
      ) : (
        <SimulationView
          config={config}
          simState={simState}
          hospitals={hospitals}
          detail={detail}
          offlineQueue={offlineQueue}
          lastSyncSummary={lastSyncSummary}
          cacheSavedAt={cacheSavedAt}
          isUsingCache={isUsingCache}
          onDispatchSimEvent={handleDispatchSimEvent}
          onResetScenario={handleResetScenario}
          onSyncOfflineQueue={handleSyncOfflineQueue}
          onEnsureStrokeIncident={handleEnsureStrokeIncident}
        />
      )}
    </Layout>
  );
}
