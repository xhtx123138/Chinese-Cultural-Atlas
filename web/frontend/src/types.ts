export type EntryType = "人物" | "地点" | "作品" | "事件" | "体裁";

export interface TimelineItem {
  year: string;
  text: string;
  place?: string;
}

export interface WorkItem {
  title: string;
  line: string;
  relation?: string;
}

export interface EntryPlace {
  name: string;
  lon: number;
  lat: number;
  year?: string;
  note?: string;
  modern?: string;
}

export interface RelationItem {
  id: string;
  name: string;
  type: EntryType;
  label: string;
  direction?: "in" | "out";
}

export interface SourceItem {
  label: string;
  url: string;
}

export interface Entry {
  id: string;
  name: string;
  type: EntryType;
  subtype: string;
  topic: string;
  dynasty: string;
  years: string;
  aliases: string[];
  summary: string;
  tags: string[];
  genre: string;
  timeline: TimelineItem[];
  works: WorkItem[];
  places: EntryPlace[];
  relations: RelationItem[];
  sources: SourceItem[];
  confidence: number;
  status: string;
  media: { url: string; page_url?: string; license?: string; credit?: string; local?: string }[];
  legacy: { id: string; type: string; topic: string };
}

export interface PlacePoint {
  id: string;
  name: string;
  modern: string;
  lon: number;
  lat: number;
  dynasty: string;
  count: number;
  topic_count?: number;
  figures: string[];
  topic: string;
  summary: string;
}

export interface RelationEdge {
  id: string;
  topic: string;
  source: string;
  target: string;
  source_name: string;
  target_name: string;
  relation: string;
  label: string;
  confidence: number;
  status: string;
  evidence: string;
}

export interface Topic {
  name: string;
  aliases: string[];
  summary: string;
  node_count: number;
  edge_count: number;
  lon: number;
  lat: number;
  modern: string;
}

export interface Facets {
  types: string[];
  subtypes: string[];
  dynasties: string[];
  genres: string[];
  sources: string[];
  topics: string[];
}

export interface SearchState {
  q: string;
  fuzzy: boolean;
  relation: boolean;
  block: string[];
  focus: string;
}

export interface SearchResult {
  items: Entry[];
  places: PlacePoint[];
  total: number;
  tookMs: number;
  relatedFrom: Record<string, string>;
}
