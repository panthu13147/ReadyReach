import { useMemo } from 'react';
import { MapPin, Waves } from 'lucide-react';
import type { HospitalView, LocationModel, RecommendationResponse } from '../../types/api';

interface RoutePreviewMapProps {
  recommendation: RecommendationResponse;
  hospitals: HospitalView[];
  originLocation: LocationModel | null;
  selectedHospitalId: string | null;
  onSelectHospital: (hospitalId: string) => void;
}

const WIDTH = 680;
const HEIGHT = 265;
const PAD = 38;

export function RoutePreviewMap({
  recommendation,
  hospitals,
  originLocation,
  selectedHospitalId,
  onSelectHospital,
}: RoutePreviewMapProps) {
  const projected = useMemo(() => {
    const lons: number[] = [];
    const lats: number[] = [];

    const pushCoord = (lon: number, lat: number) => {
      lons.push(lon);
      lats.push(lat);
    };

    if (originLocation) pushCoord(originLocation.lon, originLocation.lat);
    for (const h of hospitals) pushCoord(h.location.lon, h.location.lat);
    for (const r of Object.values(recommendation.routes)) {
      for (const [lon, lat] of r.geometry.coordinates) pushCoord(lon, lat);
    }
    for (const f of recommendation.active_flood_polygons.features) {
      for (const ring of f.geometry.coordinates) {
        for (const [lon, lat] of ring) pushCoord(lon, lat);
      }
    }

    if (lons.length === 0) return null;
    const minLon = Math.min(...lons) - 0.004;
    const maxLon = Math.max(...lons) + 0.004;
    const minLat = Math.min(...lats) - 0.004;
    const maxLat = Math.max(...lats) + 0.004;
    const lonSpan = Math.max(0.001, maxLon - minLon);
    const latSpan = Math.max(0.001, maxLat - minLat);

    const toXY = (lon: number, lat: number): [number, number] => [
      PAD + ((lon - minLon) / lonSpan) * (WIDTH - PAD * 2),
      HEIGHT - PAD - ((lat - minLat) / latSpan) * (HEIGHT - PAD * 2),
    ];

    const originXY = originLocation ? toXY(originLocation.lon, originLocation.lat) : null;
    return { toXY, originXY };
  }, [hospitals, originLocation, recommendation]);

  const roleForHospital = (hid: string): 'plan_a' | 'plan_b' | 'plan_c' | 'restricted' | 'excluded' => {
    if (recommendation.excluded[hid]) return 'excluded';
    if (recommendation.plan_a?.hospital_id === hid) return 'plan_a';
    if (recommendation.plan_b?.hospital_id === hid) return 'plan_b';
    if (recommendation.plan_c?.hospital_id === hid) return 'plan_c';
    const cand = recommendation.ranked_candidates.find((c) => c.hospital_id === hid);
    if (cand?.plan_a_restricted || cand?.stale_essential) return 'restricted';
    return 'plan_c';
  };

  const ROLE_COLOR = {
    plan_a: '#f0ca75',
    plan_b: '#34d399',
    plan_c: '#60a5fa',
    restricted: '#fbbf24',
    excluded: '#f87171',
  };

  const floodCount = recommendation.active_flood_polygons.features.length;

  return (
    <section className="overflow-hidden rounded-xl border border-[#223047] bg-[#131c2e]/90 shadow-lg shadow-black/20">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#223047] px-3.5 py-2">
        <div className="flex items-center gap-2">
          <MapPin className="h-3.5 w-3.5 text-[#f0ca75]" aria-hidden="true" />
          <h3 className="text-xs font-semibold tracking-wider text-white uppercase">
            Corridor Route Preview
          </h3>
          <span className="rounded border border-[#2e405e] bg-[#0b1322] px-1.5 py-0.5 font-mono text-[9px] text-slate-300">
            Placeholder &bull; Leaflet in Phase 4
          </span>
        </div>
        <div className="flex items-center gap-3 text-[10px] text-slate-400">
          {floodCount > 0 && (
            <span className="inline-flex items-center gap-1 rounded border border-rose-500/40 bg-rose-500/15 px-1.5 py-0.5 text-rose-200">
              <Waves className="h-3 w-3" aria-hidden="true" />
              {floodCount} flood polygon{floodCount > 1 ? 's' : ''} active
            </span>
          )}
          <span className="font-mono uppercase text-slate-400">
            Provider: {recommendation.routing_provider}
          </span>
        </div>
      </div>

      <div className="ops-map-grid relative">
        {projected ? (
          <svg
            viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
            className="block h-[240px] w-full select-none"
            role="img"
            aria-label="Simulated corridor route preview showing fictional hospitals H1 to H4"
          >
            <defs>
              <pattern
                id="floodHatch"
                width="8"
                height="8"
                patternUnits="userSpaceOnUse"
                patternTransform="rotate(45)"
              >
                <line x1="0" y1="0" x2="0" y2="8" stroke="#ef4444" strokeWidth="2.5" strokeOpacity="0.45" />
              </pattern>
            </defs>

            {/* Watermark */}
            <text
              x={WIDTH / 2}
              y={HEIGHT / 2 + 8}
              textAnchor="middle"
              transform={`rotate(-14 ${WIDTH / 2} ${HEIGHT / 2})`}
              fill="#d4a64a"
              fillOpacity="0.065"
              fontSize="44"
              fontWeight="800"
              letterSpacing="12"
              fontFamily="JetBrains Mono, monospace"
            >
              SIMULATED
            </text>

            {/* Flood polygons from backend GeoJSON */}
            {recommendation.active_flood_polygons.features.map((feat) => {
              const pts = feat.geometry.coordinates[0]
                .map(([lon, lat]) => projected.toXY(lon, lat).join(','))
                .join(' ');
              return (
                <polygon
                  key={feat.properties.polygon_id}
                  points={pts}
                  fill="url(#floodHatch)"
                  stroke="#f87171"
                  strokeWidth="1.6"
                  strokeDasharray="4 2"
                />
              );
            })}

            {/* Route polylines */}
            {Object.values(recommendation.routes).map((route) => {
              const role = roleForHospital(route.hospital_id);
              const color = ROLE_COLOR[role];
              const isSelected = route.hospital_id === selectedHospitalId;
              const isPlanA = role === 'plan_a';
              const d = route.geometry.coordinates
                .map(([lon, lat], i) => {
                  const [x, y] = projected.toXY(lon, lat);
                  return `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
                })
                .join(' ');

              const midIdx = Math.floor(route.geometry.coordinates.length / 2);
              const midCoord = route.geometry.coordinates[midIdx];
              const [mx, my] = projected.toXY(midCoord[0], midCoord[1]);

              return (
                <g key={route.hospital_id} opacity={role === 'excluded' ? 0.35 : isPlanA || isSelected ? 1 : 0.72}>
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
                    x={mx - 20}
                    y={my - 9}
                    width={40}
                    height={16}
                    rx={4}
                    fill="#090f1a"
                    fillOpacity={0.92}
                    stroke={color}
                    strokeWidth={0.9}
                  />
                  <text
                    x={mx}
                    y={my + 3}
                    textAnchor="middle"
                    fill={color}
                    fontSize="9"
                    fontWeight="600"
                    fontFamily="JetBrains Mono, monospace"
                  >
                    {route.eta_interval.expected}m
                  </text>
                </g>
              );
            })}

            {/* Ambulance Origin marker */}
            {projected.originXY && (
              <g transform={`translate(${projected.originXY[0]}, ${projected.originXY[1]})`}>
                <circle r="13" fill="#38bdf8" fillOpacity="0.16" />
                <circle r="7" fill="#0ea5e9" stroke="#f8fafc" strokeWidth="2" />
                <text
                  y="-14"
                  textAnchor="middle"
                  fill="#e0f2fe"
                  fontSize="10"
                  fontWeight="700"
                  fontFamily="JetBrains Mono, monospace"
                >
                  AMB (Origin)
                </text>
              </g>
            )}

            {/* Fictional hospital nodes */}
            {hospitals.map((h) => {
              const [x, y] = projected.toXY(h.location.lon, h.location.lat);
              const role = roleForHospital(h.hospital_id);
              const color = ROLE_COLOR[role];
              const isSelected = h.hospital_id === selectedHospitalId;
              return (
                <g
                  key={h.hospital_id}
                  transform={`translate(${x}, ${y})`}
                  onClick={() => onSelectHospital(h.hospital_id)}
                  className="cursor-pointer"
                >
                  {(role === 'plan_a' || isSelected) && (
                    <circle r="16" fill="none" stroke={color} strokeWidth="1.4" strokeOpacity="0.6" />
                  )}
                  <circle r="11" fill="#0f172a" stroke={color} strokeWidth="2.4" />
                  <text
                    y="3.5"
                    textAnchor="middle"
                    fill={color}
                    fontSize="9.5"
                    fontWeight="700"
                    fontFamily="JetBrains Mono, monospace"
                  >
                    {h.hospital_id}
                  </text>
                </g>
              );
            })}
          </svg>
        ) : (
          <div className="flex h-[240px] items-center justify-center text-xs text-slate-400">
            No route coordinates returned from backend.
          </div>
        )}

        {/* Corner legend */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#223047] bg-[#0b1220]/90 px-3.5 py-1.5 text-[10px] text-slate-300">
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
              <span className="h-2 w-2 rounded-full bg-rose-400" /> Excluded
            </span>
          </div>
          <span className="font-mono text-[9.5px] text-slate-400">
            SIMULATED &bull; Offset fictional pins (no real hospital coordinates)
          </span>
        </div>
      </div>
    </section>
  );
}
