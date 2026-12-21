import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { SlidersHorizontal } from 'lucide-react';
import { EmptyState, ErrorState, LoadingState } from '../components/EmptyErrorState';
import { DispatcherView } from '../features/dispatcher/DispatcherView';
import { HospitalConsoleView } from '../features/hospital/HospitalView';
import { api } from '../services/api';
import { LiveEventClient, type ConnectionMode } from '../services/ws';
import type {
  AppConfigResponse,
  HealthResponse,
  HospitalView,
  IncidentDetailResponse,
  IncidentSummaryView,
} from '../types/api';
import { Layout, type DemoRole, type WorkspaceTab } from './Layout';

export function App() {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('dispatcher');
  const [demoRole, setDemoRole] = useState<DemoRole>('dispatcher');
  const [lastHospitalId, setLastHospitalId] = useState<string>('H1');

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [config, setConfig] = useState<AppConfigResponse | null>(null);
  const [hospitals, setHospitals] = useState<HospitalView[]>([]);
  const [scopedHospital, setScopedHospital] = useState<HospitalView | null>(null);
  const [hospitalLoading, setHospitalLoading] = useState(false);
  const [hospitalError, setHospitalError] = useState<string | null>(null);

  const [incidents, setIncidents] = useState<IncidentSummaryView[]>([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [detail, setDetail] = useState<IncidentDetailResponse | null>(null);

  const [bootLoading, setBootLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [bootError, setBootError] = useState<string | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [backendReachable, setBackendReachable] = useState(true);
  const [connectionMode, setConnectionMode] = useState<ConnectionMode>('connecting');

  const selectedIncidentRef = useRef<string | null>(null);
  selectedIncidentRef.current = selectedIncidentId;

  const activeHospitalIdRef = useRef<string | null>(null);
  activeHospitalIdRef.current = demoRole !== 'dispatcher' ? demoRole : null;

  const hospitalIds = useMemo(() => hospitals.map((h) => h.hospital_id), [hospitals]);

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
        const [nextHealth, hospRes, incRes] = await Promise.all([
          api.getHealth(),
          api.listHospitals(),
          api.listIncidents(),
        ]);
        setHealth(nextHealth);
        setHospitals(hospRes.hospitals);
        setIncidents(incRes.incidents);
        setBackendReachable(true);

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
        if (!silent) {
          setBootError(err instanceof Error ? err.message : 'Failed to connect to backend.');
        }
      }
    },
    [fetchDetail, fetchScopedHospital],
  );

  const bootstrap = useCallback(async () => {
    setBootLoading(true);
    setBootError(null);
    try {
      const [nextHealth, nextConfig, hospRes, incRes] = await Promise.all([
        api.getHealth(),
        api.getConfig(),
        api.listHospitals(),
        api.listIncidents(),
      ]);
      setHealth(nextHealth);
      setConfig(nextConfig);
      setHospitals(hospRes.hospitals);
      setIncidents(incRes.incidents);
      setBackendReachable(true);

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
    } else {
      setLastHospitalId(nextRole);
      setActiveTab('hospital');
      setScopedHospital(null);
      void fetchScopedHospital(nextRole, false);
    }
  };

  const handleTabChange = (tab: WorkspaceTab) => {
    setActiveTab(tab);
    if (tab === 'hospital' && demoRole === 'dispatcher') {
      const target = lastHospitalId || hospitalIds[0] || 'H1';
      setDemoRole(target);
      setScopedHospital(null);
      void fetchScopedHospital(target, false);
    } else if (tab === 'dispatcher' && demoRole !== 'dispatcher') {
      setDemoRole('dispatcher');
    }
  };

  const handleSelectIncident = (incidentId: string) => {
    setSelectedIncidentId(incidentId);
    void fetchDetail(incidentId, false);
  };

  const handleIncidentCreated = async (newDetail: IncidentDetailResponse) => {
    setSelectedIncidentId(newDetail.incident.incident_id);
    setDetail(newDetail);
    await refreshLive(true);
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
          hospitalId={demoRole !== 'dispatcher' ? demoRole : lastHospitalId}
          hospital={scopedHospital}
          loading={hospitalLoading}
          error={hospitalError}
          simNow={health?.sim_now ?? null}
          onRetry={() => {
            const target = demoRole !== 'dispatcher' ? demoRole : lastHospitalId;
            void fetchScopedHospital(target, false);
          }}
          onStateMutated={() => refreshLive(true)}
        />
      ) : (
        <div className="mx-auto max-w-2xl py-10">
          <EmptyState
            title="Simulation Control & Leaflet Map — Scheduled for Phase 4"
            description="Operator toggles (CT down/up, no-response, diversion, traffic, flood polygons, offline queue, second incident) and full interactive Leaflet map will be implemented in Phase 4."
            action={
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#2e405e] bg-[#131c2e] px-3 py-1.5 text-xs text-slate-300">
                <SlidersHorizontal className="h-3.5 w-3.5 text-[#f0ca75]" aria-hidden="true" />
                Simulation APIs &amp; ground-truth simulator follow in Phases 4–5
              </span>
            }
          />
        </div>
      )}
    </Layout>
  );
}
