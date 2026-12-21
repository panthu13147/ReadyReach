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
  { label: string; tone: string; icon: 'wifi' | 'poll' | 'off' }
> = {
  ws: {
    label: 'Live WS',
    tone: 'border-emerald-500/35 bg-emerald-500/10 text-emerald-300',
    icon: 'wifi',
  },
  polling: {
    label: 'Polling fallback',
    tone: 'border-amber-500/40 bg-amber-500/12 text-amber-300',
    icon: 'poll',
  },
  connecting: {
    label: 'Connecting...',
    tone: 'border-slate-600 bg-slate-800/70 text-slate-300',
    icon: 'poll',
  },
  offline: {
    label: 'Disconnected',
    tone: 'border-rose-500/45 bg-rose-500/15 text-rose-300',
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

  const tabs: { id: WorkspaceTab; label: string; icon: React.ReactNode; tag?: string }[] = [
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
    <div className="min-h-screen text-slate-100">
      <header className="sticky top-0 z-30 border-b border-[#223047] bg-[#0b1220]/95 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-2.5 px-4 py-2 lg:px-5">
          {/* Brand */}
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#d4a64a]/45 bg-[#d4a64a]/12 text-[#f0ca75] shadow-inner shadow-[#d4a64a]/10">
              <Activity className="h-4.5 w-4.5" aria-hidden="true" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-sm font-bold tracking-tight text-white">
                  ReadyReach <span className="text-[#f0ca75]">Mumbai</span>
                </h1>
                <SimulatedBadge compact />
              </div>
              <p className="text-[10.5px] text-slate-400">
                Advisory Coordination &bull; Engine v{health?.engine_version ?? '0.4.0'}
              </p>
            </div>
          </div>

          {/* Tabs */}
          <nav
            className="flex items-center gap-1 rounded-lg border border-[#223047] bg-[#090f1a] p-1"
            aria-label="Workspace views"
          >
            {tabs.map((tab) => {
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => onTabChange(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition ${
                    active
                      ? 'bg-[#172236] text-[#f0ca75] ring-1 ring-[#d4a64a]/35'
                      : 'text-slate-400 hover:bg-[#131c2e] hover:text-slate-200'
                  }`}
                >
                  {tab.icon}
                  <span>{tab.label}</span>
                  {tab.tag && (
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[9px] uppercase text-slate-400">
                      {tab.tag}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {/* Role selector + status strip */}
          <div className="flex flex-wrap items-center gap-2">
            <label
              className="inline-flex items-center gap-1.5 rounded-md border border-[#d4a64a]/35 bg-[#131c2e] px-2 py-1 text-[11px]"
              title="Simulated demo role switching — not real authentication"
            >
              <UserCheck className="h-3.5 w-3.5 text-[#f0ca75]" aria-hidden="true" />
              <span className="sr-only">Demo Role (simulated, not auth)</span>
              <select
                aria-label="Demo role selector"
                data-testid="role-selector"
                value={demoRole}
                onChange={(e) => onRoleChange(e.target.value)}
                className="bg-transparent font-medium text-slate-100 focus:outline-none"
              >
                <option value="dispatcher" className="bg-[#0f172a]">
                  Role: Dispatcher
                </option>
                {hospitalIds.map((hid) => (
                  <option key={hid} value={hid} className="bg-[#0f172a]">
                    Role: Hospital {hid}
                  </option>
                ))}
                <option value="sim_operator" className="bg-[#0f172a]">
                  Role: Sim Operator
                </option>
              </select>
            </label>

            {health?.sim_now && (
              <div
                className="inline-flex items-center gap-1.5 rounded-md border border-[#223047] bg-[#131c2e] px-2 py-1 font-mono text-[10.5px] text-slate-200 tabular-nums"
                title={`Simulated UTC: ${health.sim_now}`}
              >
                <Clock className="h-3 w-3 text-[#d4a64a]" aria-hidden="true" />
                {formatSimTime(health.sim_now)}
              </div>
            )}

            <div
              data-testid="connection-indicator"
              className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-[10.5px] font-medium ${connMeta.tone}`}
            >
              {connMeta.icon === 'off' ? (
                <WifiOff className="h-3 w-3" aria-hidden="true" />
              ) : (
                <Wifi className="h-3 w-3" aria-hidden="true" />
              )}
              <span>{connMeta.label}</span>
            </div>
          </div>
        </div>

        {/* Disconnected / cached / fallback notice strip */}
        {(!backendReachable || isUsingCache) && (
          <div
            role="alert"
            data-testid="cached-stale-banner"
            className={`border-t px-4 py-1.5 text-center text-xs font-medium ${
              !backendReachable
                ? 'border-rose-500/40 bg-rose-950/70 text-rose-100'
                : 'border-amber-500/40 bg-amber-950/60 text-amber-100'
            }`}
          >
            <ShieldAlert
              className={`mr-1.5 inline h-3.5 w-3.5 ${!backendReachable ? 'text-rose-300' : 'text-amber-300'}`}
              aria-hidden="true"
            />
            {!backendReachable
              ? 'Connection lost to ReadyReach backend. Showing cached snapshot (may be stale) — live updates paused until reconnected.'
              : 'Simulated Offline Mode active — displayed recommendations & routes are cached and may be stale; new operator actions are queued with UUIDs.'}
            {cacheSavedAt ? ` (Snapshot: ${formatSimTime(cacheSavedAt)})` : ''}
          </div>
        )}
        {backendReachable && health?.routing_fallback_active && (
          <div className="border-t border-amber-500/35 bg-amber-950/50 px-4 py-1.5 text-center text-xs text-amber-200">
            {health.routing_warning ?? 'Routing provider fell back to cached DemoRouteProvider.'}
          </div>
        )}
      </header>

      <main className="mx-auto max-w-[1600px] px-4 py-3 lg:px-5">{children}</main>

      <footer className="mx-auto max-w-[1600px] border-t border-[#1b273b] px-4 py-2.5 text-[11px] text-slate-400 lg:px-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span>
            <strong className="font-semibold text-[#f0ca75]">SIMULATED</strong> &mdash; Advisory
            decision support only. Demo role selector is not real authentication. Acceptance is not
            a guaranteed bed reservation.
          </span>
          <span className="font-mono text-[10px] text-slate-500">
            Hospitals H1–H4 are fictional offset pins &bull; Routing: {health?.routing_provider ?? 'demo_cached'}
          </span>
        </div>
      </footer>
    </div>
  );
}
