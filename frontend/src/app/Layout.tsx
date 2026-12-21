import {
  Activity,
  Building2,
  Clock,
  Radio,
  ShieldAlert,
  SlidersHorizontal,
  UserCheck,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { SimulatedBadge } from '../components/SimulatedBanner';
import { formatSimTime } from '../services/format';
import type { ConnectionMode } from '../services/ws';
import type { HealthResponse } from '../types/api';

export type WorkspaceTab = 'dispatcher' | 'hospital' | 'simulation';
export type DemoRole = 'dispatcher' | string; // 'dispatcher' or hospital_id ('H1'..'H4')

interface LayoutProps {
  activeTab: WorkspaceTab;
  onTabChange: (tab: WorkspaceTab) => void;
  demoRole: DemoRole;
  hospitalIds: string[];
  onRoleChange: (role: DemoRole) => void;
  health: HealthResponse | null;
  connectionMode: ConnectionMode;
  backendReachable: boolean;
  isUsingCache?: boolean;
  cacheSavedAt?: string | null;
  children: React.ReactNode;
}

const CONNECTION_DISPLAY: Record<
  ConnectionMode,
  { label: string; text: string; dot: string; icon: 'wifi' | 'poll' | 'off' }
> = {
  ws: {
    label: 'Live WS',
    text: 'text-[#5cd6a6]',
    dot: 'bg-[#34b887]',
    icon: 'wifi',
  },
  polling: {
    label: 'Polling',
    text: 'text-[#f0b95a]',
    dot: 'bg-[#d99b38]',
    icon: 'poll',
  },
  connecting: {
    label: 'Linking',
    text: 'text-slate-400',
    dot: 'bg-slate-500',
    icon: 'poll',
  },
  offline: {
    label: 'Offline',
    text: 'text-[#f0838b]',
    dot: 'bg-[#df5e67]',
    icon: 'off',
  },
};

export function Layout({
  activeTab,
  onTabChange,
  demoRole,
  hospitalIds,
  onRoleChange,
  health,
  connectionMode,
  backendReachable,
  isUsingCache = false,
  cacheSavedAt = null,
  children,
}: LayoutProps) {
  const effectiveConn: ConnectionMode = !backendReachable ? 'offline' : connectionMode;
  const connMeta = CONNECTION_DISPLAY[effectiveConn];

  const tabs: { id: WorkspaceTab; label: string; icon: React.ReactNode }[] = [
    {
      id: 'dispatcher',
      label: 'Dispatcher Console',
      icon: <Radio className="h-3.5 w-3.5" aria-hidden="true" />,
    },
    {
      id: 'hospital',
      label: 'Hospital Console',
      icon: <Building2 className="h-3.5 w-3.5" aria-hidden="true" />,
    },
    {
      id: 'simulation',
      label: 'Simulation Control',
      icon: <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />,
    },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-[#070b12] text-[#e6ecf5]">
      <header className="sticky top-0 z-30 border-b border-[#1e2a3d] bg-[#0a0f18]">
        <div className="flex h-12 w-full items-center justify-between gap-2 px-3 lg:px-4">
          {/* Left: Brand identity */}
          <div className="flex shrink-0 items-center gap-2.5">
            <div className="flex h-7 w-7 items-center justify-center border border-[#cfa048]/55 bg-[#cfa048]/10 text-[#e8c373]">
              <Activity className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="flex items-center gap-2">
              <div className="leading-none">
                <h1 className="text-[13px] font-semibold tracking-tight text-white whitespace-nowrap">
                  ReadyReach <span className="text-[#e8c373]">Mumbai</span>
                </h1>
                <p className="mt-0.5 font-mono text-[9px] tracking-[0.06em] text-slate-500 uppercase whitespace-nowrap">
                  Advisory Dispatch &bull; v{health?.engine_version ?? '0.4.0'}
                </p>
              </div>
              <SimulatedBadge compact />
            </div>
          </div>

          {/* Center: Underline navigation tabs */}
          <nav
            className="flex h-full items-stretch gap-1 overflow-x-auto"
            aria-label="Workspace views"
          >
            {tabs.map((tab) => {
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => onTabChange(tab.id)}
                  className={`relative inline-flex shrink-0 items-center gap-1.5 border-b-2 px-3 text-[11.5px] font-medium whitespace-nowrap transition ${
                    active
                      ? 'border-[#cfa048] bg-[#101724] text-[#e8c373]'
                      : 'border-transparent text-slate-400 hover:bg-[#0e1521] hover:text-slate-200'
                  }`}
                >
                  {tab.icon}
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Right: Telemetry & simulated role switcher */}
          <div className="flex shrink-0 items-center divide-x divide-[#1e2a3d] border border-[#1e2a3d] bg-[#0b111b]">
            <label
              className="flex h-7 items-center gap-1.5 px-2 text-[11px]"
              title="Simulated demo role switching — not real authentication"
            >
              <UserCheck className="h-3 w-3 shrink-0 text-[#cfa048]" aria-hidden="true" />
              <span className="sr-only">Demo Role (simulated, not auth)</span>
              <select
                aria-label="Demo role selector"
                data-testid="role-selector"
                value={demoRole}
                onChange={(e) => onRoleChange(e.target.value)}
                className="bg-transparent font-medium text-slate-200 focus:outline-none"
              >
                <option value="dispatcher" className="bg-[#0b111b]">
                  Role: Dispatcher
                </option>
                {hospitalIds.map((hid) => (
                  <option key={hid} value={hid} className="bg-[#0b111b]">
                    Role: Hospital {hid}
                  </option>
                ))}
                <option value="sim_operator" className="bg-[#0b111b]">
                  Role: Sim Operator
                </option>
              </select>
            </label>

            {health?.sim_now && (
              <div
                className="hidden h-7 items-center gap-1.5 px-2 font-mono text-[10px] text-slate-300 tabular-nums whitespace-nowrap xl:flex"
                title={`Simulated UTC: ${health.sim_now}`}
              >
                <Clock className="h-3 w-3 text-[#cfa048]" aria-hidden="true" />
                {formatSimTime(health.sim_now)}
              </div>
            )}

            <div
              data-testid="connection-indicator"
              className={`flex h-7 items-center gap-1.5 px-2 font-mono text-[10px] font-medium whitespace-nowrap ${connMeta.text}`}
              title={`Connection transport: ${connMeta.label}`}
            >
              {connMeta.icon === 'off' ? (
                <WifiOff className="h-3 w-3" aria-hidden="true" />
              ) : (
                <Wifi className="h-3 w-3" aria-hidden="true" />
              )}
              <span className={`h-1.5 w-1.5 rounded-full ${connMeta.dot}`} aria-hidden="true" />
              <span>{connMeta.label}</span>
            </div>
          </div>
        </div>

        {/* Disconnected / cached / fallback notice strip */}
        {(!backendReachable || isUsingCache) && (
          <div
            role="alert"
            data-testid="cached-stale-banner"
            className={`border-t px-4 py-1 text-center font-mono text-[10.5px] font-medium ${
              !backendReachable
                ? 'border-[#df5e67]/45 bg-[#221217] text-rose-100'
                : 'border-[#d99b38]/45 bg-[#221b0f] text-amber-100'
            }`}
          >
            <ShieldAlert
              className={`mr-1.5 inline h-3 w-3 ${!backendReachable ? 'text-[#f0838b]' : 'text-[#f0b95a]'}`}
              aria-hidden="true"
            />
            {!backendReachable
              ? 'Backend unreachable — displaying cached snapshot (may be stale); live updates paused.'
              : 'Simulated Offline Mode — displayed routes & readiness are cached; operator actions queued with UUIDs.'}
            {cacheSavedAt ? ` [Snapshot: ${formatSimTime(cacheSavedAt)}]` : ''}
          </div>
        )}
        {backendReachable && health?.routing_fallback_active && (
          <div className="border-t border-[#d99b38]/35 bg-[#1e180e] px-4 py-1 text-center font-mono text-[10.5px] text-amber-200">
            {health.routing_warning ?? 'Routing provider fell back to cached DemoRouteProvider.'}
          </div>
        )}
      </header>

      <main className="w-full flex-1 px-3 py-2.5 lg:px-4">{children}</main>

      <footer className="border-t border-[#1e2a3d] bg-[#0a0f18] px-3 py-1.5 text-[10.5px] text-slate-500 lg:px-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span>
            <strong className="font-mono font-semibold text-[#e8c373]">SIMULATED</strong> &mdash;
            Advisory decision support only. Demo role selector is not real authentication.
            Acceptance is not a guaranteed bed reservation.
          </span>
          <span className="font-mono text-[9.5px] text-slate-500 tabular-nums">
            Fictional offset pins H1–H4 &bull; Routing: {health?.routing_provider ?? 'demo_cached'}
          </span>
        </div>
      </footer>
    </div>
  );
}
