import { useMemo, useState } from "react";
import { entriesOfTopic, entryById, relationById } from "../data";
import type { Entry, EntryType } from "../types";
import { typeColor } from "../lib/format";

interface Props {
  entry: Entry;
  onNavigate: (id: string) => void;
}

interface RNode {
  id: string;
  name: string;
  type: EntryType;
  x: number;
  y: number;
  r: number;
  center?: boolean;
}

interface REdge {
  id: string;
  a: string;
  b: string;
  label: string;
}

const W = 380;
const H = 300;

export default function RelationGraph({ entry, onNavigate }: Props) {
  const [mode, setMode] = useState<"ego" | "full">("ego");
  const [hover, setHover] = useState<string>("");

  const { nodes, edges, truncated } = useMemo(() => {
    if (mode === "ego") {
      const center: RNode = { id: entry.id, name: entry.name, type: entry.type, x: W / 2, y: H / 2, r: 18, center: true };
      const rels = entry.relations.slice(0, 8);
      const ns: RNode[] = [center];
      const es: REdge[] = [];
      rels.forEach((r, i) => {
        const edge = relationById.get(r.id);
        if (!edge) return;
        const otherId = edge.source === entry.id ? edge.target : edge.source;
        const other = entryById.get(otherId);
        if (!other) return;
        const a = (Math.PI * 2 * i) / Math.max(1, rels.length) - Math.PI / 2;
        ns.push({
          id: other.id, name: other.name, type: other.type,
          x: W / 2 + Math.cos(a) * 118, y: H / 2 + Math.sin(a) * 92, r: 10,
        });
        es.push({ id: edge.id, a: entry.id, b: other.id, label: edge.relation });
      });
      return { nodes: ns, edges: es, truncated: entry.relations.length > 8 };
    }

    const all = entriesOfTopic(entry.topic);
    const list = all.slice(0, 20);
    const center: RNode = { id: entry.id, name: entry.name, type: entry.type, x: W / 2, y: H / 2, r: 14, center: true };
    const others = list.filter((e) => e.id !== entry.id);
    const ns: RNode[] = [center, ...others.map((e, i) => {
      const a = (Math.PI * 2 * i) / Math.max(1, others.length) - Math.PI / 2;
      return { id: e.id, name: e.name, type: e.type, x: W / 2 + Math.cos(a) * 126, y: H / 2 + Math.sin(a) * 108, r: 7 };
    })];
    const ids = new Set(ns.map((n) => n.id));
    const es: REdge[] = [];
    for (const e of all) {
      for (const r of e.relations) {
        const edge = relationById.get(r.id);
        if (!edge || !ids.has(edge.source) || !ids.has(edge.target)) continue;
        if (es.some((x) => x.id === edge.id)) continue;
        es.push({ id: edge.id, a: edge.source, b: edge.target, label: edge.relation });
      }
    }
    return { nodes: ns, edges: es, truncated: all.length > 20 };
  }, [entry, mode]);

  const nodeMap = new Map(nodes.map((n) => [n.id, n]));

  return (
    <div className="relation-card">
      <div className="relation-head">
        <h3>关系图谱</h3>
        <div className="seg">
          <button className={mode === "ego" ? "on" : ""} onClick={() => setMode("ego")}>自我中心</button>
          <button className={mode === "full" ? "on" : ""} onClick={() => setMode("full")}>全景网络</button>
        </div>
      </div>
      <svg className="relation-svg" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${entry.name}的关系图谱`}>
        {edges.map((e) => {
          const a = nodeMap.get(e.a);
          const b = nodeMap.get(e.b);
          if (!a || !b) return null;
          const active = hover === e.a || hover === e.b;
          return (
            <g key={e.id}>
              <line
                className="rel-edge"
                x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                stroke={active ? "#A8442F" : "#B9C7D6"}
                strokeWidth={active ? 1.6 : 1}
              />
              {mode === "ego" && (
                <text className="rel-label" x={(a.x + b.x) / 2} y={(a.y + b.y) / 2 - 3} textAnchor="middle">
                  {e.label}
                </text>
              )}
            </g>
          );
        })}
        {nodes.map((n) => (
          <g
            key={n.id}
            className="rel-node"
            transform={`translate(${n.x},${n.y})`}
            onMouseEnter={() => setHover(n.id)}
            onMouseLeave={() => setHover("")}
            onClick={() => n.id !== entry.id && onNavigate(n.id)}
            style={{ cursor: n.id === entry.id ? "default" : "pointer" }}
          >
            <circle
              r={n.r}
              fill={typeColor(n.type)}
              opacity={hover && hover !== n.id ? 0.55 : 1}
              stroke={n.center ? "#A8442F" : "#FFFDF6"}
              strokeWidth={n.center ? 2 : 1.5}
            />
            <text
              y={n.r + 13}
              textAnchor="middle"
              style={{ fontFamily: "KaiTi, STKaiti, serif", fontSize: n.center ? 11 : 9.5, fill: "#3B453C" }}
            >
              {n.name.length > 8 ? n.name.slice(0, 8) + "…" : n.name}
            </text>
          </g>
        ))}
      </svg>
      {truncated && <p className="map-note">只显示前 {mode === "ego" ? 8 : 20} 个节点；完整关系请在词条列表中查看。</p>}
      {mode === "full" && <p className="map-note">全景按同主题词条抽取，节点颜色=类型；点击可跳转。</p>}
    </div>
  );
}
