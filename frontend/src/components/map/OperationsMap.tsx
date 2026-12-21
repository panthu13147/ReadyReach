import { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Layers, MapPin, Waves, WifiOff } from 'lucide-react';
import { formatMinutes } from '../../services/format';
import type {
  HospitalView,
  LocationModel,
  RecommendationResponse,
  TrafficScenario,
} from '../../types/api';

interface OperationsMapProps {
  recommendation: RecommendationResponse;
  hospitals: HospitalView[];
  originLocation: LocationModel | null;
  selectedHospitalId: string | null;
  trafficScenario?: TrafficScenario;
  offlineMode?: boolean;
  heightClass?: string;
  onSelectHospital: (hospitalId: string) => void;
}

type HospitalRole = 'plan_a' | 'plan_b' | 'plan_c' | 'restricted' | 'excluded';

const ROLE_COLOR: Record<HospitalRole, string> = {
  plan_a: '#f0ca75',
  plan_b: '#34d399',
  plan_c: '#60a5fa',
  restricted: '#fbbf24',
  excluded: '#f87171',
};

const TRAFFIC_BADGE: Record<TrafficScenario, string> = {
  normal: 'border-emerald-500/35 bg-emerald-500/12 text-emerald-300',
  peak: 'border-amber-500/40 bg-amber-500/15 text-amber-200',
  heavy: 'border-rose-500/45 bg-rose-500/15 text-rose-200',
};

const SVG_W = 680;
const SVG_H = 300;
const SVG_PAD = 42;

function isJsdomEnvironment(): boolean {
  return typeof navigator !== 'undefined' && /jsdom/i.test(navigator.userAgent);
}

export function OperationsMap({
  recommendation,
  hospitals,
  originLocation,
  selectedHospitalId,
  trafficScenario = 'normal',
  offlineMode = false,
  heightClass = 'h-[310px]',
  onSelectHospital,
}: OperationsMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const overlayGroupRef = useRef<L.LayerGroup | null>(null);
  const [tileErrors, setTileErrors] = useState(0);
  const [tileLoaded, setTileLoaded] = useState(false);
  const [forceSvg, setForceSvg] = useState(false);

  const useFallback =
    forceSvg || offlineMode || isJsdomEnvironment() || (!tileLoaded && tileErrors >= 2);

  const roleForHospital = (hid: string): HospitalRole => {
    if (recommendation.excluded[hid]) return 'excluded';
    if (recommendation.plan_a?.hospital_id === hid) return 'plan_a';
    if (recommendation.plan_b?.hospital_id === hid) return 'plan_b';
    if (recommendation.plan_c?.hospital_id === hid) return 'plan_c';
    const cand = recommendation.ranked_candidates.find((c) => c.hospital_id === hid);
    if (cand?.plan_a_restricted || cand?.stale_essential) return 'restricted';
    return 'plan_c';
  };

  // Initialize Leaflet map once when not using fallback.
  useEffect(() => {
    if (useFallback || !containerRef.current) return;
    if (mapRef.current) return;

    const map = L.map(containerRef.current, {
      zoomControl: true,
      scrollWheelZoom: false,
      attributionControl: true,
    });

    const tiles = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 18,
    });
    tiles.on('tileload', () => setTileLoaded(true));
    tiles.on('tileerror', () => setTileErrors((c) => c + 1));
    tiles.addTo(map);

    overlayGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      overlayGroupRef.current = null;
    };
  }, [useFallback]);

  // Render routes, flood polygons, origin, hospitals, and auto fitBounds on Leaflet.
  useEffect(() => {
    const map = mapRef.current;
    const group = overlayGroupRef.current;
    if (useFallback || !map || !group) return;

    group.clearLayers();
    const boundsPts: L.LatLngExpression[] = [];

    // 1. Flood polygons (GeoJSON [lon, lat] -> Leaflet [lat, lon]).
    for (const feat of recommendation.active_flood_polygons.features) {
      const rings = feat.geometry.coordinates.map((ring) =>
        ring.map(([lon, lat]) => [lat, lon] as L.LatLngTuple),
      );
      const poly = L.polygon(rings, {
        color: '#ef4444',
        weight: 2,
        dashArray: '5 4',
        fillColor: '#ef4444',
        fillOpacity: 0.28,
      });
      poly.bindTooltip(
        String(feat.properties.label ?? feat.properties.polygon_id) + ' (SIMULATED)',
        { className: 'ops-leaflet-tooltip', sticky: true },
      );
      poly.addTo(group);
      for (const p of rings[0]) boundsPts.push(p);
    }

    // 2. Routes (GeoJSON LineString [lon, lat] -> Leaflet [lat, lon]).
    for (const route of Object.values(recommendation.routes)) {
      const role = roleForHospital(route.hospital_id);
      const color = ROLE_COLOR[role];
      const latlngs = route.geometry.coordinates.map(([lon, lat]) => [lat, lon] as L.LatLngTuple);
      const isPlanA = role === 'plan_a';
      const isSelected = route.hospital_id === selectedHospitalId;

      const line = L.polyline(latlngs, {
        color,
        weight: isPlanA ? 5 : isSelected ? 4 : 2.5,
        opacity: role === 'excluded' ? 0.35 : isPlanA || isSelected ? 0.96 : 0.72,
        dashArray:
          role === 'excluded'
            ? '5 7'
            : route.flooded_avoided
              ? '9 5'
              : role === 'restricted'
                ? '6 5'
                : undefined,
      });
      const etaLabel = `${route.hospital_id}: ${formatMinutes(route.eta_interval.low)}–${formatMinutes(route.eta_interval.high)}m${route.flooded_avoided ? ' (flood detour)' : ''}`;
      line.bindTooltip(etaLabel, { className: 'ops-leaflet-tooltip', sticky: true });

      const mid = latlngs[Math.floor(latlngs.length / 2)];
      if (mid && (role === 'plan_a' || role === 'plan_b' || route.flooded_avoided)) {
        const badge = L.marker(mid, {
          interactive: false,
          icon: L.divIcon({
            className: 'ops-eta-divicon',
            html: `<div style="background:rgba(9,15,26,0.92);border:1px solid ${color};color:${color};font-family:JetBrains Mono,monospace;font-size:9.5px;font-weight:700;padding:1px 5px;border-radius:4px;white-space:nowrap;transform:translate(-50%,-50%)">${formatMinutes(route.eta_interval.low)}–${formatMinutes(route.eta_interval.high)}m</div>`,
          }),
        });
        badge.addTo(group);
      }

      line.addTo(group);
      if (isPlanA || isSelected || role === 'plan_b') {
        for (const p of latlngs) boundsPts.push(p);
      }
    }

    // 3. Ambulance origin pin.
    if (originLocation) {
      const originPt: L.LatLngTuple = [originLocation.lat, originLocation.lon];
      boundsPts.push(originPt);
      L.marker(originPt, {
        icon: L.divIcon({
          className: 'ops-origin-divicon',
          html: `<div style="display:flex;align-items:center;gap:4px;transform:translate(-50%,-50%)"><span style="width:14px;height:14px;border-radius:999px;background:#0ea5e9;border:2px solid #f8fafc;box-shadow:0 0 12px rgba(14,165,233,0.8)"></span><span style="background:rgba(9,15,26,0.92);color:#e0f2fe;border:1px solid #38bdf8;border-radius:4px;padding:1px 4px;font-family:JetBrains Mono,monospace;font-size:9px;font-weight:700;white-space:nowrap">AMB</span></div>`,
        }),
      })
        .bindTooltip('Simulated Ambulance Origin', { className: 'ops-leaflet-tooltip' })
        .addTo(group);
    }

    // 4. Fictional hospitals H1–H4.
    for (const h of hospitals) {
      const pt: L.LatLngTuple = [h.location.lat, h.location.lon];
      boundsPts.push(pt);
      const role = roleForHospital(h.hospital_id);
      const color = ROLE_COLOR[role];
      const isPlanA = role === 'plan_a';
      const isSelected = h.hospital_id === selectedHospitalId;
      const ring = isPlanA || isSelected ? `box-shadow:0 0 0 4px ${color}40;` : '';

      const marker = L.marker(pt, {
        icon: L.divIcon({
          className: 'ops-hospital-divicon',
          html: `<div style="width:26px;height:26px;border-radius:999px;background:#0f172a;border:2.5px solid ${color};color:${color};display:flex;align-items:center;justify-content:center;font-family:JetBrains Mono,monospace;font-size:9.5px;font-weight:800;transform:translate(-50%,-50%);${ring}">${h.hospital_id}</div>`,
        }),
      });
      marker.on('click', () => onSelectHospital(h.hospital_id));
      marker.bindTooltip(
        `${h.hospital_id} (${role.replace('_', ' ').toUpperCase()}) • Fictional offset pin — SIMULATED`,
        { className: 'ops-leaflet-tooltip', direction: 'top', offset: [0, -14] },
      );
      marker.addTo(group);
    }

    if (boundsPts.length > 0) {
      map.fitBounds(L.latLngBounds(boundsPts), { padding: [36, 36], maxZoom: 14 });
    }
    // Ensure tiles/layout measure cleanly after tab switches.
    const timer = window.setTimeout(() => map.invalidateSize(), 120);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [useFallback, recommendation, hospitals, originLocation, selectedHospitalId]);

  // Local GeoJSON/SVG fallback projection.
  const projected = useMemo(() => {
    const lons: number[] = [];
    const lats: number[] = [];
    const push = (lon: number, lat: number) => {
      lons.push(lon);
      lats.push(lat);
    };
    if (originLocation) push(originLocation.lon, originLocation.lat);
    for (const h of hospitals) push(h.location.lon, h.location.lat);
    for (const r of Object.values(recommendation.routes)) {
      for (const [lon, lat] of r.geometry.coordinates) push(lon, lat);
    }
    for (const f of recommendation.active_flood_polygons.features) {
      for (const ring of f.geometry.coordinates) {
        for (const [lon, lat] of ring) push(lon, lat);
      }
    }
    if (lons.length === 0) return null;
    const minLon = Math.min(...lons) - 0.004;
    const maxLon = Math.max(...lons) + 0.004;
    const minLat = Math.min(...lats) - 0.004;
    const maxLat = Math.max(...lats) + 0.004;
    const toXY = (lon: number, lat: number): [number, number] => [
      SVG_PAD + ((lon - minLon) / Math.max(0.001, maxLon - minLon)) * (SVG_W - SVG_PAD * 2),
      SVG_H - SVG_PAD - ((lat - minLat) / Math.max(0.001, maxLat - minLat)) * (SVG_H - SVG_PAD * 2),
    ];
    return {
      toXY,
      originXY: originLocation ? toXY(originLocation.lon, originLocation.lat) : null,
    };
  }, [hospitals, originLocation, recommendation]);

  const floodCount = recommendation.active_flood_polygons.features.length;

  return (
    <section
      data-testid="operations-map"
      className="overflow-hidden rounded-xl border border-[#223047] bg-[#131c2e]/95 shadow-lg shadow-black/20"
    >
      {/* Map Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#223047] px-3.5 py-2">
        <div className="flex flex-wrap items-center gap-2">
          <MapPin className="h-3.5 w-3.5 text-[#f0ca75]" aria-hidden="true" />
          <h3 className="text-xs font-semibold tracking-wider text-white uppercase">
            Operations Map
          </h3>
          <span
            className={`rounded border px-1.5 py-0.5 font-mono text-[9px] font-semibold uppercase ${TRAFFIC_BADGE[trafficScenario]}`}
          >
            Traffic: {trafficScenario}
          </span>
          {floodCount > 0 && (
            <span
              data-testid="active-flood-badge"
              className="inline-flex items-center gap-1 rounded border border-rose-500/45 bg-rose-500/15 px-1.5 py-0.5 font-mono text-[9px] font-semibold text-rose-200"
            >
              <Waves className="h-3 w-3" aria-hidden="true" />
              {floodCount} flood zone{floodCount > 1 ? 's' : ''}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 text-[10px]">
          {useFallback && (
            <span
              data-testid="map-fallback-badge"
              className="inline-flex items-center gap-1 rounded border border-amber-500/40 bg-amber-500/12 px-1.5 py-0.5 font-mono text-[9.5px] text-amber-200"
            >
              <WifiOff className="h-2.5 w-2.5" aria-hidden="true" />
              Local GeoJSON fallback
            </span>
          )}
          <button
            type="button"
            onClick={() => setForceSvg((v) => !v)}
            className="inline-flex items-center gap-1 rounded border border-[#2e405e] bg-[#0b1322] px-2 py-0.5 font-mono text-[9.5px] text-slate-300 transition hover:border-[#d4a64a]/50 hover:text-[#f0ca75]"
            title="Switch between OpenStreetMap Leaflet tiles and local GeoJSON/SVG fallback"
          >
            <Layers className="h-2.5 w-2.5" aria-hidden="true" />
            {useFallback ? 'Use OSM Map' : 'SVG Fallback'}
          </button>
          <span className="font-mono text-[9.5px] uppercase text-slate-400">
            {recommendation.routing_provider}
          </span>
        </div>
      </div>

      {/* Map Viewport */}
      <div className={`relative ${heightClass} w-full`}>
        {!useFallback ? (
          <div ref={containerRef} className={`ops-leaflet-map ${heightClass} w-full`} />
        ) : (
          <div className={`ops-map-grid relative ${heightClass} w-full`}>
            {projected && (
              <svg
                viewBox={`0 0 ${SVG_W} ${SVG_H}`}
                className="block h-full w-full select-none"
                role="img"
                aria-label="Local GeoJSON corridor fallback map showing fictional hospitals H1 to H4"
              >
                <defs>
                  <pattern
                    id="opsFloodHatch"
                    width="8"
                    height="8"
                    patternUnits="userSpaceOnUse"
                    patternTransform="rotate(45)"
                  >
                    <line
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="8"
                      stroke="#ef4444"
                      strokeWidth="2.5"
                      strokeOpacity="0.48"
                    />
                  </pattern>
                </defs>

                {recommendation.active_flood_polygons.features.map((feat) => {
                  const xyPts = feat.geometry.coordinates[0].map(([lon, lat]) =>
                    projected.toXY(lon, lat),
                  );
                  const pts = xyPts.map((p) => p.join(',')).join(' ');
                  const cx = xyPts.reduce((s, p) => s + p[0], 0) / xyPts.length;
                  const topY = Math.min(...xyPts.map((p) => p[1]));
                  const labelText = feat.properties.polygon_id.includes('kurla')
                    ? 'Kurla (sim)'
                    : 'Hindmata (sim)';
                  return (
                    <g key={feat.properties.polygon_id} data-testid={`flood-poly-${feat.properties.polygon_id}`}>
                      <polygon
                        points={pts}
                        fill="url(#opsFloodHatch)"
                        stroke="#f87171"
                        strokeWidth="1.6"
                        strokeDasharray="4 2"
                      />
                      <rect
                        x={cx - 34}
                        y={topY - 19}
                        width={68}
                        height={14}
                        rx={3}
                        fill="#090f1a"
                        fillOpacity={0.92}
                        stroke="#f87171"
                        strokeWidth={0.8}
                      />
                      <text
                        x={cx}
                        y={topY - 9.5}
                        textAnchor="middle"
                        fill="#fca5a5"
                        fontSize="8.2"
                        fontWeight="600"
                        fontFamily="JetBrains Mono, monospace"
                      >
                        {labelText}
                      </text>
                    </g>
                  );
                })}

                {Object.values(recommendation.routes).map((route) => {
                  const role = roleForHospital(route.hospital_id);
                  const color = ROLE_COLOR[role];
                  const isPlanA = role === 'plan_a';
                  const isSelected = route.hospital_id === selectedHospitalId;
                  const d = route.geometry.coordinates
                    .map(([lon, lat], i) => {
                      const [x, y] = projected.toXY(lon, lat);
                      return `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
                    })
                    .join(' ');
                  const mid = route.geometry.coordinates[Math.floor(route.geometry.coordinates.length / 2)];
                  const [mx, my] = projected.toXY(mid[0], mid[1]);
                  return (
                    <g
                      key={route.hospital_id}
                      opacity={role === 'excluded' ? 0.35 : isPlanA || isSelected ? 1 : 0.78}
                    >
                      <path
                        d={d}
                        fill="none"
                        stroke={color}
                        strokeWidth={isPlanA ? 3.5 : isSelected ? 3 : 2}
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeDasharray={
                          role === 'excluded'
                            ? '4 5'
                            : route.flooded_avoided
                              ? '8 4'
                              : role === 'restricted'
                                ? '5 4'
                                : undefined
                        }
                      />
                      <rect
                        x={mx - 24}
                        y={my - 9}
                        width={48}
                        height={16}
                        rx={4}
                        fill="#090f1a"
                        fillOpacity={0.94}
                        stroke={color}
                        strokeWidth={0.9}
                      />
                      <text
                        x={mx}
                        y={my + 2.5}
                        textAnchor="middle"
                        fill={color}
                        fontSize="8.5"
                        fontWeight="600"
                        fontFamily="JetBrains Mono, monospace"
                      >
                        {formatMinutes(route.eta_interval.low)}–{formatMinutes(route.eta_interval.high)}m
                      </text>
                    </g>
                  );
                })}

                {projected.originXY && (
                  <g transform={`translate(${projected.originXY[0]}, ${projected.originXY[1]})`}>
                    <circle r="13" fill="#38bdf8" fillOpacity="0.16" />
                    <circle r="7" fill="#0ea5e9" stroke="#f8fafc" strokeWidth="2" />
                    <text
                      y="-14"
                      textAnchor="middle"
                      fill="#e0f2fe"
                      fontSize="9.5"
                      fontWeight="700"
                      fontFamily="JetBrains Mono, monospace"
                    >
                      AMB (Origin)
                    </text>
                  </g>
                )}

                {hospitals.map((h) => {
                  const [x, y] = projected.toXY(h.location.lon, h.location.lat);
                  const role = roleForHospital(h.hospital_id);
                  const color = ROLE_COLOR[role];
                  const isSelected = h.hospital_id === selectedHospitalId;
                  return (
                    <g
                      key={h.hospital_id}
                      data-testid={`map-marker-${h.hospital_id}`}
                      transform={`translate(${x}, ${y})`}
                      onClick={() => onSelectHospital(h.hospital_id)}
                      className="cursor-pointer"
                    >
                      {(role === 'plan_a' || isSelected) && (
                        <circle r="16" fill="none" stroke={color} strokeWidth="1.5" strokeOpacity="0.65" />
                      )}
                      <circle r="11.5" fill="#0f172a" stroke={color} strokeWidth="2.4" />
                      <text
                        y="3.5"
                        textAnchor="middle"
                        fill={color}
                        fontSize="9.5"
                        fontWeight="800"
                        fontFamily="JetBrains Mono, monospace"
                      >
                        {h.hospital_id}
                      </text>
                    </g>
                  );
                })}
              </svg>
            )}
          </div>
        )}

        {/* Permanent non-interactive SIMULATED watermark */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-[500] flex items-center justify-center overflow-hidden"
        >
          <span className="-rotate-12 select-none font-mono text-4xl font-extrabold tracking-[0.4em] text-[#f0ca75]/[0.20] uppercase sm:text-5xl">
            SIMULATED
          </span>
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#223047] bg-[#0b1220]/95 px-3.5 py-1.5 text-[10px] text-slate-300">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-[#f0ca75]" /> Plan A
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-emerald-400" /> Plan B
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-blue-400" /> Plan C
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-amber-400" /> Stale/Restricted
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-rose-400" /> Excluded / Flood
          </span>
        </div>
        <span className="font-mono text-[9.5px] text-slate-400">
          {useFallback
            ? 'SIMULATED • Local GeoJSON fallback (no OSM tiles)'
            : 'SIMULATED • Offset pins • OSM-derived road tiles'}
        </span>
      </div>
    </section>
  );
}
