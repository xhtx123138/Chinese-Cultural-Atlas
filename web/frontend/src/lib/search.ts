import { entries, places, relationById } from "../data";
import type { Entry, PlacePoint, SearchResult, SearchState } from "../types";

export function norm(s: string): string {
  return (s || "")
    .toLowerCase()
    .replace(/[\s\u3000，。；：、！？,.;:!?…—\-–·「」『』〈〉《》〔〕（）()\[\]"'“”‘’]/g, "");
}

export function parseSearchState(params: URLSearchParams): SearchState {
  return {
    q: params.get("q") || "",
    fuzzy: params.get("fuzzy") === "1",
    relation: params.get("relation") === "1",
    block: (params.get("block") || "").split(",").filter(Boolean),
    focus: params.get("focus") || "",
  };
}

export function toSearchParams(s: SearchState): URLSearchParams {
  const p = new URLSearchParams();
  if (s.q) p.set("q", s.q);
  if (s.fuzzy) p.set("fuzzy", "1");
  if (s.relation) p.set("relation", "1");
  if (s.block.length) p.set("block", s.block.join(","));
  if (s.focus) p.set("focus", s.focus);
  return p;
}

function matches(entry: Entry, q: string, fuzzy: boolean): boolean {
  if (!q) return true;
  const nq = norm(q);
  const fields = [entry.name, entry.dynasty, entry.genre, entry.subtype, ...entry.aliases, ...entry.tags];
  if (!fuzzy) {
    return fields.some((f) => norm(f).includes(nq));
  }
  fields.push(entry.summary, entry.topic, ...entry.works.map((w) => w.title));
  return fields.some((f) => norm(f).includes(nq));
}

export function search(s: SearchState): SearchResult {
  const t0 = performance.now();
  const q = s.q.trim();
  let items = entries.filter((e) => matches(e, q, s.fuzzy));

  if (s.focus) {
    if (s.focus === "体裁") items = items.filter((e) => !!e.genre);
    else items = items.filter((e) => e.type === s.focus);
  }
  if (s.block.length) {
    items = items.filter((e) => !s.block.includes(e.dynasty));
  }

  const relatedFrom: Record<string, string> = {};
  if (s.relation && q) {
    const seedIds = new Set(items.map((e) => e.id));
    const extra = new Map<string, Entry>();
    for (const e of items) {
      for (const r of e.relations) {
        const edge = relationById.get(r.id);
        if (!edge) continue;
        const otherId = edge.source === e.id ? edge.target : edge.source;
        if (seedIds.has(otherId)) continue;
        const other = entries.find((x) => x.id === otherId);
        if (!other) continue;
        if (s.block.length && s.block.includes(other.dynasty)) continue;
        if (s.focus && s.focus !== "体裁" && other.type !== s.focus) continue;
        if (!extra.has(otherId)) {
          extra.set(otherId, other);
          relatedFrom[otherId] = e.name;
        }
      }
    }
    items = [...items, ...extra.values()];
  }

  const seen = new Set<string>();
  const placeList: PlacePoint[] = [];
  for (const e of items) {
    for (const p of e.places) {
      const key = p.name;
      if (seen.has(key)) continue;
      seen.add(key);
      const hit = places.find((x) => x.name === p.name);
      if (hit) placeList.push(hit);
    }
  }
  if (!q && !s.focus && !s.block.length) {
    for (const p of places) if (!seen.has(p.name)) placeList.push(p);
  }

  return {
    items,
    places: placeList,
    total: items.length,
    tookMs: Math.max(1, Math.round(performance.now() - t0)),
    relatedFrom,
  };
}

export function placeIndexByTopic() {
  const map = new Map<string, PlacePoint[]>();
  for (const p of places) {
    const arr = map.get(p.topic) || [];
    arr.push(p);
    map.set(p.topic, arr);
  }
  return map;
}
