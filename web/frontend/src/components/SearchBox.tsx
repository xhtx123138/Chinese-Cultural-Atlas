import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { entries } from "../data";
import type { Entry } from "../types";

interface Props {
  initial?: string;
  compact?: boolean;
}

export default function SearchBox({ initial = "" }: Props) {
  const [q, setQ] = useState(initial);
  const [open, setOpen] = useState(false);
  const nav = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => setQ(initial), [initial]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "/" && document.activeElement?.tagName !== "INPUT" && document.activeElement?.tagName !== "TEXTAREA") {
        e.preventDefault();
        inputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const suggestions = useMemo(() => {
    const s = q.trim();
    if (!s) return [];
    const n = s.toLowerCase();
    const seen = new Set<string>();
    const out: Entry[] = [];
    for (const e of entries) {
      const hit = [e.name, ...e.aliases, e.topic].some((x) => x.toLowerCase().includes(n));
      if (!hit || seen.has(e.id)) continue;
      seen.add(e.id);
      out.push(e);
      if (out.length >= 6) break;
    }
    return out;
  }, [q]);

  const go = (value: string) => {
    const v = value.trim();
    if (!v) return;
    setOpen(false);
    nav(`/search?q=${encodeURIComponent(v)}`);
  };

  return (
    <div className="search-wrap">
      <form
        className="search-box"
        onSubmit={(e) => {
          e.preventDefault();
          go(q);
        }}
      >
        <span className="search-icon" aria-hidden>⌕</span>
        <input
          ref={inputRef}
          className="search-input"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => window.setTimeout(() => setOpen(false), 160)}
          placeholder="搜人物、作品、地点，如：王羲之 / 兰亭"
          aria-label="搜索"
        />
        <button className="search-btn" type="submit">检索</button>
      </form>
      {open && suggestions.length > 0 && (
        <div className="search-pop" role="listbox">
          {suggestions.map((e) => (
            <button key={e.id} type="button" onMouseDown={() => go(e.name)}>
              <span>{e.name}</span>
              <span className="muted">{e.dynasty || e.topic} · {e.type}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
