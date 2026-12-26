import type { EntryType } from "../types";

export const TYPE_COLOR: Record<string, string> = {
  人物: "#A8442F",
  地点: "#4D7A66",
  作品: "#8A6A3A",
  事件: "#3F5A6B",
  体裁: "#7A6BA8",
};

export function typeColor(t: string): string {
  return TYPE_COLOR[t] || "#3F5A6B";
}

export function dynastyColor(d: string): string {
  if (d.includes("唐")) return "#A8442F";
  if (d.includes("宋")) return "#4D7A66";
  if (d.includes("晋") || d.includes("魏")) return "#8A6A3A";
  return "#3F5A6B";
}

export function short(s: string, n = 60): string {
  const t = (s || "").replace(/\s+/g, " ").trim();
  return t.length > n ? t.slice(0, n) + "…" : t;
}

export function statusLabel(s: string): string {
  return s || "待核对";
}

export function confidenceLabel(v: number): string {
  if (v >= 0.85) return "高置信";
  if (v >= 0.6) return "待抽检";
  return "待核对";
}

export function highlight(text: string, q: string): { __html: string } {
  const raw = text || "";
  const query = (q || "").trim();
  if (!query) return { __html: escapeHtml(raw) };
  const parts = raw.split(new RegExp(`(${escapeReg(query)})`, "gi"));
  return {
    __html: parts
      .map((p) => (p.toLowerCase() === query.toLowerCase() ? `<mark>${escapeHtml(p)}</mark>` : escapeHtml(p)))
      .join(""),
  };
}

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c] || c));
}

function escapeReg(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

export function isEntryType(t: string): t is EntryType {
  return ["人物", "地点", "作品", "事件", "体裁"].includes(t);
}
