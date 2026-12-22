import { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Layers, Navigation, Waves, WifiOff } from 'lucide-react';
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
  plan_a: '#e8c373',
  plan_b: '#34b887',
  plan_c: '#569cd6',
  restricted: '#d99b38',
  excluded: '#df5e67',
};

const TRAFFIC_STYLE: Record<TrafficScenario, string> = {
  normal: 'text-[#5cd6a6] border-[#34b887]/35 bg-[#34b887]/8',
  peak: 'text-[#f0b95a] border-[#d99b38]/40 bg-[#d99b38]/10',
  heavy: 'text-[#f0838b] border-[#df5e67]/45 bg-[#df5e67]/12',
};

const SVG_W = 720;
const SVG_H = 310;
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
  heightClass = 'h-[320px]',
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

  useEffect(() => {
    if (useFallback || !containerRef.current) return;
    if (mapRef.current) return;

    const map = L.map(containerRef.current, {
      zoomControl: true,
      scrollWheelZoom: false,
      attributionControl: true,
    });

    const tiles = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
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

  useEffect(() => {
    const map = mapRef.current;
    const group = overlayGroupRef.current;
    if (useFallback || !map || !group) return;

    group.clearLayers();
    const boundsPts: L.LatLngExpression[] = [];

    for (const feat of recommendation.active_flood_polygons.features) {
      const rings = feat.geometry.coordinates.map((ring) =>
        ring.map(([lon, lat]) => [lat, lon] as L.LatLngTuple),
      );
      const poly = L.polygon(rings, {
        color: '#df5e67',
        weight: 1.8,
        dashArray: '5 3',
        fillColor: '#df5e67',
        fillOpacity: 0.28,
      });
      poly.bindTooltip(
        String(feat.properties.label ?? feat.properties.polygon_id) + ' (SIMULATED)',
        { className: 'ops-leaflet-tooltip', sticky: true },
      );
      poly.addTo(group);
      for (const p of rings[0]) boundsPts.push(p);
    }

    for (const route of Object.values(recommendation.routes)) {
      const role = roleForHospital(route.hospital_id);
      const color = ROLE_COLOR[role];
      const latlngs = route.geometry.coordinates.map(([lon, lat]) => [lat, lon] as L.LatLngTuple);
      const isPlanA = role === 'plan_a';
      const isSelected = route.hospital_id === selectedHospitalId;

      if (isPlanA || isSelected) {
        L.polyline(latlngs, {
          color: '#070b12',
          weight: isPlanA ? 7.5 : 5.5,
          opacity: 0.78,
          interactive: false,
        }).addTo(group);
      }

      const line = L.polyline(latlngs, {
        color,
        weight: isPlanA ? 4.5 : isSelected ? 3.2 : 2,
        opacity: role === 'excluded' ? 0.35 : isPlanA || isSelected ? 0.98 : 0.72,
        dashArray:
          role === 'excluded'
            ? '4 6'
            : route.flooded_avoided
              ? '8 4'
              : role === 'restricted'
                ? '5 4'
                : undefined,
      });
      const etaLabel = `${route.hospital_id}: ${formatMinutes(route.eta_interval.low)}–${formatMinutes(route.eta_interval.high)}m${route.flooded_avoided ? ' (flood detour)' : ''}`;
      line.bindTooltip(etaLabel, { className: 'ops-leaflet-tooltip', sticky: true });

      const mid = latlngs[Math.floor(latlngs.length / 2)];
      if (mid && (role === 'plan_a' || role === 'plan_b' || route.flooded_avoided)) {
        // Offset pill cleanly away from route centerline / nearby AMB & H1 pins.
        const pillOffset =
          route.hospital_id === 'H2'
            ? 'translate(-112%, -50%)'
            : route.hospital_id === 'H3'
              ? 'translate(22%, -95%)'
              : 'translate(20%, -50%)';
        L.marker(mid, {
          interactive: false,
          icon: L.divIcon({
            className: 'ops-eta-divicon',
            iconSize: [0, 0],
            iconAnchor: [0, 0],
            html: `<div style="position:relative;width:max-content;background:#070b12;border:1px solid ${color};color:${color};font-family:JetBrains Mono,monospace;font-size:9.5px;font-weight:700;padding:1px 5px;border-radius:2px;white-space:nowrap;transform:${pillOffset}">${route.hospital_id} ${formatMinutes(route.eta_interval.low)}–${formatMinutes(route.eta_interval.high)}m</div>`,
          }),
        }).addTo(group);
      }

      line.addTo(group);
      if (isPlanA || isSelected || role === 'plan_b') {
        for (const p of latlngs) boundsPts.push(p);
      }
    }

    if (originLocation) {
      const originPt: L.LatLngTuple = [originLocation.lat, originLocation.lon];
      boundsPts.push(originPt);
      L.marker(originPt, {
        icon: L.divIcon({
          className: 'ops-origin-divicon',
          iconSize: [0, 0],
          iconAnchor: [0, 0],
          html: `<div style="position:relative;width:max-content;display:flex;align-items:center;gap:4px;transform:translate(-6px,-50%)"><span style="width:12px;height:12px;border-radius:999px;background:#38bdf8;border:2px solid #f8fafc;flex-shrink:0"></span><span style="background:#070b12;color:#e0f2fe;border:1px solid #569cd6;border-radius:2px;padding:1px 4px;font-family:JetBrains Mono,monospace;font-size:8.5px;font-weight:700;white-space:nowrap">AMB</span></div>`,
        }),
      })
        .bindTooltip('Simulated Ambulance Origin', { className: 'ops-leaflet-tooltip' })
        .addTo(group);
    }

    for (const h of hospitals) {
      const pt: L.LatLngTuple = [h.location.lat, h.location.lon];
      boundsPts.push(pt);
      const role = roleForHospital(h.hospital_id);
      const color = ROLE_COLOR[role];
      const isPlanA = role === 'plan_a';
      const isSelected = h.hospital_id === selectedHospitalId;
      const ring = isPlanA || isSelected ? `box-shadow:0 0 0 3px ${color}45;` : '';

      const marker = L.marker(pt, {
        icon: L.divIcon({
          className: 'ops-hospital-divicon',
          iconSize: [0, 0],
          iconAnchor: [0, 0],
          html: `<div style="position:relative;width:24px;height:24px;border-radius:3px;background:#0a0f18;border:2px solid ${color};color:${color};display:flex;align-items:center;justify-content:center;font-family:JetBrains Mono,monospace;font-size:9.5px;font-weight:800;transform:translate(-50%,-50%);${ring}">${h.hospital_id}</div>`,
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
      map.fitBounds(L.latLngBounds(boundsPts), { padding: [32, 32], maxZoom: 14 });
    }
    const timer = window.setTimeout(() => map.invalidateSize(), 120);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [useFallback, recommendation, hospitals, originLocation, selectedHospitalId]);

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
    const minLon = Math.min(...lons) - 0.005;
    const maxLon = Math.max(...lons) + 0.005;
    const minLat = Math.min(...lats) - 0.005;
    const maxLat = Math.max(...lats) + 0.005;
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
      className="flex flex-col border border-[#1e2a3d] bg-[#0b111b]"
    >
      {/* Compact telemetry strip */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1e2a3d] bg-[#0e1522] px-3 py-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold tracking-[0.07em] text-slate-200 uppercase">
            <Navigation className="h-3 w-3 text-[#cfa048]" aria-hidden="true" />
            Corridor Map
          </span>
          <span
            className={`rounded-[2px] border px-1.5 py-[1px] font-mono text-[9.5px] font-semibold uppercase ${TRAFFIC_STYLE[trafficScenario]}`}
          >
            Traffic: {trafficScenario}
          </span>
          {floodCount > 0 && (
            <span
              data-testid="active-flood-badge"
              className="inline-flex items-center gap-1 rounded-[2px] border border-[#df5e67]/45 bg-[#df5e67]/12 px-1.5 py-[1px] font-mono text-[9.5px] font-semibold text-[#f0838b]"
            >
              <Waves className="h-2.5 w-2.5" aria-hidden="true" />
              {floodCount} flood zone{floodCount > 1 ? 's' : ''}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 text-[10px]">
          {useFallback && (
            <span
              data-testid="map-fallback-badge"
              className="inline-flex items-center gap-1 rounded-[2px] border border-[#d99b38]/40 bg-[#d99b38]/12 px-1.5 py-[1px] font-mono text-[9.5px] text-[#f0b95a]"
            >
              <WifiOff className="h-2.5 w-2.5" aria-hidden="true" />
              Local GeoJSON fallback
            </span>
          )}
          <button
            type="button"
            onClick={() => setForceSvg((v) => !v)}
            className="inline-flex items-center gap-1 rounded-[2px] border border-[#2c3c56] bg-[#080d16] px-2 py-[2px] font-mono text-[9.5px] text-slate-300 transition hover:border-[#cfa048]/60 hover:text-[#e8c373]"
            title="Switch between OpenStreetMap Leaflet tiles and local GeoJSON/SVG fallback"
          >
            <Layers className="h-2.5 w-2.5" aria-hidden="true" />
            {useFallback ? 'Use OSM' : 'SVG Fallback'}
          </button>
          <span className="font-mono text-[9.5px] tracking-wider uppercase text-slate-500">
            {recommendation.routing_provider}
          </span>
        </div>
      </div>

      {/* Map Viewport */}
      <div className={`relative ${heightClass} w-full bg-[#080e18]`}>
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
                    width="7"
                    height="7"
                    patternUnits="userSpaceOnUse"
                    patternTransform="rotate(45)"
                  >
                    <line
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="7"
                      stroke="#df5e67"
                      strokeWidth="2.2"
                      strokeOpacity="0.45"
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
                    ? 'Kurla Flood (sim)'
                    : 'Hindmata Flood (sim)';
                  const pillW = Math.max(82, labelText.length * 5.6 + 12);
                  return (
                    <g
                      key={feat.properties.polygon_id}
                      data-testid={`flood-poly-${feat.properties.polygon_id}`}
                    >
                      <polygon
                        points={pts}
                        fill="url(#opsFloodHatch)"
                        stroke="#df5e67"
                        strokeWidth="1.5"
                        strokeDasharray="4 2"
                      />
                      <rect
                        x={cx - pillW / 2}
                        y={topY - 20}
                        width={pillW}
                        height={15}
                        rx={2}
                        fill="#070b12"
                        stroke="#df5e67"
                        strokeWidth={0.9}
                      />
                      <text
                        x={cx}
                        y={topY - 9.5}
                        textAnchor="middle"
                        fill="#f6a6ac"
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
                  const mid =
                    route.geometry.coordinates[Math.floor(route.geometry.coordinates.length / 2)];
                  const [mx, my] = projected.toXY(mid[0], mid[1]);
                  const etaText = `${formatMinutes(route.eta_interval.low)}–${formatMinutes(route.eta_interval.high)}m`;
                  const pillW = Math.max(48, etaText.length * 5.8 + 10);
                  const [ox, oy] =
                    route.hospital_id === 'H1'
                      ? [0, -16]
                      : route.hospital_id === 'H2'
                        ? [-34, 0]
                        : route.hospital_id === 'H3'
                          ? [46, 2]
                          : [0, 14];
                  return (
                    <g
                      key={route.hospital_id}
                      opacity={role === 'excluded' ? 0.35 : isPlanA || isSelected ? 1 : 0.78}
                    >
                      {(isPlanA || isSelected) && (
                        <path
                          d={d}
                          fill="none"
                          stroke="#070b12"
                          strokeWidth={isPlanA ? 6.5 : 5}
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      )}
                      <path
                        d={d}
                        fill="none"
                        stroke={color}
                        strokeWidth={isPlanA ? 4 : isSelected ? 2.8 : 1.8}
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeDasharray={
                          role === 'excluded'
                            ? '4 5'
                            : route.flooded_avoided
                              ? '7 4'
                              : role === 'restricted'
                                ? '5 4'
                                : undefined
                        }
                      />
                      <rect
                        x={mx + ox - pillW / 2}
                        y={my + oy - 8}
                        width={pillW}
                        height={15}
                        rx={2}
                        fill="#070b12"
                        stroke={color}
                        strokeWidth={0.9}
                      />
                      <text
                        x={mx + ox}
                        y={my + oy + 2.5}
                        textAnchor="middle"
                        fill={color}
                        fontSize="8.3"
                        fontWeight="600"
                        fontFamily="JetBrains Mono, monospace"
                      >
                        {etaText}
                      </text>
                    </g>
                  );
                })}

                {projected.originXY && (
                  <g transform={`translate(${projected.originXY[0]}, ${projected.originXY[1]})`}>
                    <circle r="11" fill="#38bdf8" fillOpacity="0.16" />
                    <circle r="6" fill="#38bdf8" stroke="#f8fafc" strokeWidth="1.8" />
                    <text
                      y="-13"
                      textAnchor="middle"
                      fill="#e0f2fe"
                      fontSize="9"
                      fontWeight="700"
                      fontFamily="JetBrains Mono, monospace"
                    >
                      AMB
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
                        <rect
                          x="-15"
                          y="-15"
                          width="30"
                          height="30"
                          rx="3"
                          fill="none"
                          stroke={color}
                          strokeWidth="1.2"
                          strokeOpacity="0.6"
                        />
                      )}
                      <rect
                        x="-12"
                        y="-12"
                        width="24"
                        height="24"
                        rx="2"
                        fill="#0a0f18"
                        stroke={color}
                        strokeWidth="2"
                      />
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

        {/* Restrained permanent non-interactive SIMULATED watermark */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-[500] flex items-center justify-center overflow-hidden"
        >
          <span className="-rotate-12 select-none font-mono text-4xl font-bold tracking-[0.42em] text-[#e8c373]/[0.13] uppercase sm:text-5xl">
            SIMULATED
          </span>
        </div>
      </div>

      {/* Shape + line-style legend (never color alone) */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#1e2a3d] bg-[#0a0f18] px-3 py-1 text-[9.5px] text-slate-400">
        <div className="flex flex-wrap items-center gap-3 font-mono">
          <span className="inline-flex items-center gap-1.5 text-slate-300">
            <span className="h-[3px] w-3.5 bg-[#e8c373]" /> Plan A
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-300">
            <span className="h-[2.5px] w-3.5 bg-[#34b887]" /> Plan B
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-300">
            <span className="h-[2px] w-3.5 bg-[#569cd6]" /> Plan C
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-300">
            <span className="h-0 w-3.5 border-t-2 border-dashed border-[#d99b38]" /> Restricted
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-300">
            <span className="h-2 w-2 border border-dashed border-[#df5e67] bg-[#df5e67]/25" /> Flood / Excl.
          </span>
        </div>
        <span className="font-mono text-[9px] text-slate-500">
          {useFallback
            ? 'SIMULATED • Local GeoJSON fallback (no tiles)'
            : 'SIMULATED • Offset pins • OSM tiles'}
        </span>
      </div>
    </section>
  );
}
