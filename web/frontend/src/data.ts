import entriesJson from "./data/entries.json";
import placesJson from "./data/places.json";
import relationsJson from "./data/relations.json";
import topicsJson from "./data/topics.json";
import facetsJson from "./data/facets.json";
import type { Entry, Facets, PlacePoint, RelationEdge, Topic } from "./types";

export const entries = entriesJson as unknown as Entry[];
export const places = placesJson as unknown as PlacePoint[];
export const relations = relationsJson as unknown as RelationEdge[];
export const topics = topicsJson as unknown as Topic[];
export const facets = facetsJson as unknown as Facets;

export let DATA_SOURCE: "static" | "api" = "static";
export let DATA_ERROR = "";

export const entryById = new Map(entries.map((e) => [e.id, e]));
export const placeById = new Map(places.map((p) => [p.id, p]));
export const relationById = new Map(relations.map((r) => [r.id, r]));

function replaceArray<T>(target: T[], next: T[]): void {
  target.splice(0, target.length, ...next);
}

function rebuildIndexes(): void {
  entryById.clear();
  for (const e of entries) entryById.set(e.id, e);
  placeById.clear();
  for (const p of places) placeById.set(p.id, p);
  relationById.clear();
  for (const r of relations) relationById.set(r.id, r);
}

interface BootstrapPayload {
  entries: Entry[];
  places: PlacePoint[];
  relations: RelationEdge[];
  topics: Topic[];
  facets: Facets;
}

/**
 * 首屏先请求后端全量数据；失败时用打包进 dist 的静态 JSON 兜底。
 * 这样采集台导入后，刷新页面即可看到新词条/新地图点，不需要重新 pnpm build。
 */
export async function loadData(): Promise<{ source: "static" | "api"; error?: string }> {
  const base = String((import.meta as any).env?.VITE_API_BASE || "").replace(/\/+$/, "");
  try {
    const res = await fetch(`${base}/api/ui/bootstrap`, { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const body = await res.json();
    const data: BootstrapPayload = body?.data ?? body;
    if (!Array.isArray(data.entries) || !Array.isArray(data.places) || !Array.isArray(data.relations)) {
      throw new Error("bootstrap 数据不完整");
    }
    if (data.entries.length === 0) throw new Error("bootstrap 没有词条");
    replaceArray(entries, data.entries);
    replaceArray(places, data.places);
    replaceArray(relations, data.relations);
    replaceArray(topics, Array.isArray(data.topics) ? data.topics : []);
    if (data.facets && typeof data.facets === "object") {
      for (const key of Object.keys(facets) as (keyof Facets)[]) delete (facets as any)[key];
      Object.assign(facets, data.facets);
    }
    rebuildIndexes();
    DATA_SOURCE = "api";
    DATA_ERROR = "";
    return { source: "api" };
  } catch (err) {
    DATA_SOURCE = "static";
    DATA_ERROR = err instanceof Error ? err.message : String(err);
    return { source: "static", error: DATA_ERROR };
  }
}


export function getEntry(id: string): Entry | undefined {
  return entryById.get(id);
}

export function entriesOfTopic(topic: string): Entry[] {
  return entries.filter((e) => e.topic === topic);
}

export function placeOfEntry(entry: Entry): PlacePoint | undefined {
  for (const p of entry.places) {
    const hit = places.find((x) => x.name === p.name);
    if (hit) return hit;
  }
  return places.find((x) => x.topic === entry.topic && (x.name === entry.topic || x.name === "绍兴兰亭"));
}

export function relatedEntries(entry: Entry): Entry[] {
  const ids = new Set<string>();
  for (const r of entry.relations) {
    const edge = relationById.get(r.id);
    if (!edge) continue;
    ids.add(edge.source === entry.id ? edge.target : edge.source);
  }
  return entries.filter((e) => ids.has(e.id));
}

export function hotEntries(limit = 6): Entry[] {
  return [...entries]
    .filter((e) => e.type === "人物" || e.type === "作品")
    .sort((a, b) => b.relations.length - a.relations.length || b.confidence - a.confidence)
    .slice(0, limit);
}

export function stats() {
  const types = new Map<string, number>();
  for (const e of entries) types.set(e.type, (types.get(e.type) || 0) + 1);
  return {
    entries: entries.length,
    places: places.length,
    relations: relations.length,
    topics: topics.length,
    types: Object.fromEntries(types),
  };
}
