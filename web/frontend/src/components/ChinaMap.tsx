import { useEffect, useMemo, useRef, useState } from "react";
import { geoArea, geoConicEqualArea, geoPath } from "d3-geo";
import china from "../data/china.geo.json";
import type { PlacePoint } from "../types";

const W = 1000;
const H = 780;

function rewindGeometry(geom: any): any {
  if (!geom) return geom;
  const flip = (rings: number[][][]) => rings.map((r) => [...r].reverse());
  if (geom.type === "Polygon") return { ...geom, coordinates: flip(geom.coordinates) };
  if (geom.type === "MultiPolygon") {
    return { ...geom, coordinates: geom.coordinates.map((poly: number[][][]) => flip(poly)) };
  }
  return geom;
}

function normalizeGeo(raw: any) {
  return {
    ...raw,
    features: (raw.features || []).map((f: any) => {
      // DataV 的部分多边形环方向与 d3-geo 相反，会画成“整个地球减去省界”。
      // 面积大于半球（2π）就翻转所有环。
      try {
        if (geoArea(f) > Math.PI * 2) {
          return { ...f, geometry: rewindGeometry(f.geometry) };
        }
      } catch { /* ignore */ }
      return f;
    }),
  };
}

const TOPIC_COLOR: Record<string, string> = {
  兰亭: "#A8442F",
  黄州: "#4D7A66",
  庐山: "#8A6A3A",
  会稽: "#3F5A6B",
};

function dynastyColor(d: string): string {
  if (d.includes("唐")) return "#A8442F";
  if (d.includes("宋")) return "#4D7A66";
  if (d.includes("晋") || d.includes("魏")) return "#8A6A3A";
  return "#3F5A6B";
}

interface Props {
  places: PlacePoint[];
  selectedId?: string;
  onSelect?: (p: PlacePoint) => void;
  mini?: boolean;
  showLabels?: boolean;
}

export default function ChinaMap({ places, selectedId, onSelect, mini = false, showLabels = true }: Props) {
  const [tip, setTip] = useState<{ x: number; y: number; p: PlacePoint } | null>(null);
  const [view, setView] = useState({ k: 1, x: 0, y: 0 });
  const drag = useRef<{ x: number; y: number; ox: number; oy: number } | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const geo = useMemo(() => normalizeGeo(china), []);

  const { paths, projection, vb } = useMemo(() => {
    const proj = geoConicEqualArea()
      .parallels([25, 47])
      .rotate([-105, 0])
      .center([0, 35])
      .fitExtent([[16, 16], [W - 16, H - 16]], geo as any);
    const gen = geoPath(proj);
    const bounds = gen.bounds(geo as any);
    const padX = 42;
    const padY = 20;
    const box = [
      bounds[0][0] - padX,
      bounds[0][1] - padY,
      bounds[1][0] - bounds[0][0] + padX * 2,
      bounds[1][1] - bounds[0][1] + padY * 2,
    ];
    return {
      projection: proj,
      vb: box,
      paths: geo.features.map((f: any, i: number) => ({ d: gen(f) || "", key: f.properties?.adcode || i, name: f.properties?.name || "" })),
    };
  }, [geo]);

  const points = places
    .map((p) => {
      const xy = projection([p.lon, p.lat]);
      return xy ? { p, x: xy[0], y: xy[1] } : null;
    })
    .filter(Boolean) as { p: PlacePoint; x: number; y: number }[];

  // 同一坐标的地点（黄州/承天寺/赤壁等）做小角度散开，避免墨点与标签完全重叠。
  const offsets = new Map<string, { dx: number; dy: number }>();
  const groups = new Map<string, typeof points>();
  for (const pt of points) {
    const key = `${pt.p.lon.toFixed(2)},${pt.p.lat.toFixed(2)}`;
    const arr = groups.get(key) || [];
    arr.push(pt);
    groups.set(key, arr);
  }
  for (const arr of groups.values()) {
    if (arr.length === 1) {
      offsets.set(arr[0].p.id, { dx: 0, dy: 0 });
      continue;
    }
    arr.forEach((pt, i) => {
      const a = (Math.PI * 2 * i) / arr.length - Math.PI / 2;
      offsets.set(pt.p.id, { dx: Math.cos(a) * 15, dy: Math.sin(a) * 11 });
    });
  }

  const clampView = (k: number, x: number, y: number) => {
    const kk = Math.max(1, Math.min(6, k));
    // 放大后允许拖动，但不让地图被拖出视口太远
    const maxX = vb[2] * (kk - 1) + vb[2] * 0.15;
    const maxY = vb[3] * (kk - 1) + vb[3] * 0.15;
    return { k: kk, x: Math.max(-maxX, Math.min(maxX, x)), y: Math.max(-maxY, Math.min(maxY, y)) };
  };

  const zoomAt = (factor: number, px?: number, py?: number) => {
    if (mini) return;
    const p = {
      x: px ?? vb[0] + vb[2] / 2,
      y: py ?? vb[1] + vb[3] / 2,
    };
    setView((v) => {
      const k2 = Math.max(1, Math.min(6, v.k * factor));
      const x2 = p.x - k2 * ((p.x - v.x) / v.k);
      const y2 = p.y - k2 * ((p.y - v.y) / v.k);
      return clampView(k2, x2, y2);
    });
  };

  const wheelRef = useRef<(clientX: number, clientY: number, deltaY: number) => void>(() => {});
  wheelRef.current = (clientX, clientY, deltaY) => {
    if (mini) return;
    const rect = svgRef.current?.getBoundingClientRect();
    if (!rect) return;
    const px = vb[0] + ((clientX - rect.left) / rect.width) * vb[2];
    const py = vb[1] + ((clientY - rect.top) / rect.height) * vb[3];
    zoomAt(deltaY < 0 ? 1.18 : 1 / 1.18, px, py);
  };

  // React 的 wheel 监听可能是 passive，preventDefault 不生效，页面会跟着滚动。
  // 用原生 non-passive 监听，滚轮只缩放地图。
  useEffect(() => {
    const el = svgRef.current;
    if (!el || mini) return;
    const handler = (e: WheelEvent) => {
      e.preventDefault();
      e.stopPropagation();
      wheelRef.current(e.clientX, e.clientY, e.deltaY);
    };
    el.addEventListener("wheel", handler, { passive: false });
    return () => el.removeEventListener("wheel", handler);
  }, [mini]);

  const onPointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    if (mini || e.button !== 0) return;
    drag.current = { x: e.clientX, y: e.clientY, ox: view.x, oy: view.y };
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const onPointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!drag.current) return;
    const rect = svgRef.current?.getBoundingClientRect();
    if (!rect) return;
    const sx = vb[2] / rect.width;
    const sy = vb[3] / rect.height;
    const next = clampView(view.k,
      drag.current.ox + (e.clientX - drag.current.x) * sx,
      drag.current.oy + (e.clientY - drag.current.y) * sy);
    setView(next);
  };

  const onPointerUp = () => { drag.current = null; };

  return (
    <div className={`map-wrap ${mini ? "mini" : ""}`}>
      <svg
        ref={svgRef}
        className={`map-svg ${mini ? "mini-map" : ""} ${drag.current ? "dragging" : ""}`}
        viewBox={`${vb[0]} ${vb[1]} ${vb[2]} ${vb[3]}`}
        role="img"
        aria-label="中国地图与词条地点分布，可滚轮缩放、拖动平移"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
        onDoubleClick={() => !mini && setView({ k: 1, x: 0, y: 0 })}
        style={{ touchAction: "none", overscrollBehavior: "contain", cursor: mini ? "default" : drag.current ? "grabbing" : "grab" }}
      >
        <g transform={`translate(${view.x},${view.y}) scale(${view.k})`}>
          <g>
            {paths.map((f: { d: string; key: any; name: string }) => (
              <g key={f.key} className={`province ${f.name ? "" : "south-sea"}`}>
                <path d={f.d} />
              </g>
            ))}
          </g>

          {!mini && (
            <text x={vb[0] + vb[2] * 0.82} y={vb[1] + vb[3] - 8} textAnchor="middle" fill="#9AA294" fontSize="11" fontFamily="KaiTi, STKaiti, serif">
              南海诸岛
            </text>
          )}

          {points.map(({ p, x, y }) => {
            const r = mini ? 4 : Math.min(14, 5 + Math.sqrt(p.topic_count || p.count || 1) * 1.15);
            const show = showLabels && !mini && ["绍兴兰亭", "黄州", "庐山", "昭陵", "会稽"].includes(p.name);
            const label = p.name === "绍兴兰亭" ? "兰亭" : p.name;
            const labelDy = p.name === "黄州" ? -15 : p.name === "庐山" ? 19 : 4;
            const labelDx = p.name === "黄州" ? -8 : p.name === "庐山" ? 8 : 0;
            const labelX = p.name === "绍兴兰亭" ? -(r + 5) : r + 5 + labelDx;
            const labelAnchor = p.name === "绍兴兰亭" ? "end" : "start";
            const color = TOPIC_COLOR[p.topic] || dynastyColor(p.dynasty);
            const off = offsets.get(p.id) || { dx: 0, dy: 0 };
            return (
              <g
                key={p.id}
                className={`place-marker ${selectedId === p.id ? "selected" : ""} ${p.count <= 1 ? "small" : ""}`}
                transform={`translate(${x + off.dx},${y + off.dy})`}
                onMouseEnter={() => setTip({ x: x + off.dx, y: y + off.dy, p })}
                onMouseLeave={() => setTip(null)}
                onClick={() => onSelect?.(p)}
                tabIndex={0}
                role="button"
                aria-label={`${p.name}，${p.modern}，${p.topic_count || p.count} 条词条`}
                onKeyDown={(e) => { if (e.key === "Enter") onSelect?.(p); }}
              >
                <circle r={r} fill={color} />
                {show && (
                  <text x={labelX} y={labelDy} textAnchor={labelAnchor}>
                    {label}
                  </text>
                )}
              </g>
            );
          })}
        </g>
      </svg>

      {!mini && (
        <div className="map-controls" aria-label="地图缩放">
          <button type="button" onClick={() => zoomAt(1.25)} title="放大">＋</button>
          <button type="button" onClick={() => zoomAt(0.8)} title="缩小">−</button>
          <button type="button" onClick={() => setView({ k: 1, x: 0, y: 0 })} title="重置">重置</button>
        </div>
      )}

      {tip && (() => {
        const sx = view.x + view.k * tip.x;
        const sy = view.y + view.k * tip.y;
        return (
          <div
            className="map-tooltip"
            style={{
              left: `${((sx - vb[0]) / vb[2]) * 100}%`,
              top: `${((sy - vb[1]) / vb[3]) * 100}%`,
              transform: "translate(12px, -110%)",
            }}
          >
            <b>{tip.p.name}</b>
            <div className="muted">{tip.p.modern} · {tip.p.topic} · {tip.p.topic_count || tip.p.count} 条</div>
            {tip.p.figures.length > 0 && <div className="muted">代表：{tip.p.figures.slice(0, 4).join("、")}</div>}
          </div>
        );
      })()}

      {!mini && (
        <div className="map-legend">
          <span><i className="legend-dot" style={{ background: "#A8442F" }} />兰亭</span>
          <span><i className="legend-dot" style={{ background: "#4D7A66" }} />黄州</span>
          <span><i className="legend-dot" style={{ background: "#8A6A3A" }} />庐山</span>
          <span><i className="legend-dot" style={{ background: "#3F5A6B" }} />会稽</span>
          <span style={{ marginLeft: "auto" }}>滚轮缩放 · 拖动平移 · 双击还原</span>
        </div>
      )}
    </div>
  );
}
