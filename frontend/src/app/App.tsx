import { useCallback, useEffect, useRef, useState } from 'react';
import { Building2, SlidersHorizontal } from 'lucide-react';
import { EmptyState, ErrorState, LoadingState } from '../components/EmptyErrorState';
import { DispatcherView } from '../features/dispatcher/DispatcherView';
import { api } from '../services/api';
import { LiveEventClient, type ConnectionMode } from '../services/ws';
import type {
  AppConfigResponse,
  HealthResponse,
  HospitalView,
  IncidentDetailResponse,
  IncidentSummaryView,
} from '../types/api';
import { Layout, type WorkspaceTab } from './Layout';

export function App() {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('dispatcher');
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [config, setConfig] = useState<AppConfigResponse | null>(null);
  const [hospitals, setHospitals] = useState<HospitalView[]>([]);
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

  const refreshLive = useCallback(async (silent = true) => {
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
    } catch (err) {
      setBackendReachable(false);
      if (!silent) {
        setBootError(err instanceof Error ? err.message : 'Failed to connect to backend.');
      }
    }
  }, [fetchDetail]);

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
    } catch (err) {
      setBackendReachable(false);
      setBootError(
        err instanceof Error
          ? err.message
          : 'Could not reach the ReadyReach FastAPI backend.',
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
      onTabChange={setActiveTab}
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
              bootError ??
              'Start the FastAPI backend at http://127.0.0.1:8000 and retry.'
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
        <div className="mx-auto max-w-2xl py-10">
          <EmptyState
            title="Hospital Console — Scheduled for Phase 3"
            description="Incoming case queue, structured handover card, Accept/Decline/PREPARING/READY workflow, resource editor, and stale confirmation inbox will be implemented in Phase 3."
            action={
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#2e405e] bg-[#131c2e] px-3 py-1.5 text-xs text-slate-300">
                <Building2 className="h-3.5 w-3.5 text-[#f0ca75]" aria-hidden="true" />
                Backend hospital APIs are live and ready
              </span>
            }
          />
        </div>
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
