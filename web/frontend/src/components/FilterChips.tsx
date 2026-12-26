import { useEffect, useRef, useState } from "react";
import { facets } from "../data";
import type { SearchState } from "../types";

interface Props {
  state: SearchState;
  onChange: (s: SearchState) => void;
}

export default function FilterChips({ state, onChange }: Props) {
  const [blockOpen, setBlockOpen] = useState(false);
  const [focusOpen, setFocusOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) {
        setBlockOpen(false);
        setFocusOpen(false);
      }
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  const toggle = (key: "fuzzy" | "relation") => onChange({ ...state, [key]: !state[key] });
  const toggleBlock = (d: string) => {
    const has = state.block.includes(d);
    onChange({ ...state, block: has ? state.block.filter((x) => x !== d) : [...state.block, d] });
  };
  const setFocus = (f: string) => {
    onChange({ ...state, focus: f });
    setFocusOpen(false);
  };

  const summary = [
    state.fuzzy ? "模糊匹配" : "",
    state.relation ? "关联一跳" : "",
    state.block.length ? `屏蔽 ${state.block.join("、")}` : "",
    state.focus ? `专注 ${state.focus}` : "",
  ].filter(Boolean).join(" · ");

  return (
    <div className="filterbar">
      <div className="chips" ref={rootRef}>
        <button
          className={`chip ${state.fuzzy ? "active" : ""}`}
          onClick={() => toggle("fuzzy")}
          aria-pressed={state.fuzzy}
          title="允许别名、近似词、错字"
        >
          模糊词条
        </button>
        <button
          className={`chip ${state.relation ? "active" : ""}`}
          onClick={() => toggle("relation")}
          aria-pressed={state.relation}
          title="沿关系边扩展一跳"
        >
          关联搜索
        </button>

        <div className="chip-wrap">
          <button
            className={`chip ${state.block.length ? "active" : ""}`}
            onClick={() => { setBlockOpen((v) => !v); setFocusOpen(false); }}
            aria-expanded={blockOpen}
          >
            屏蔽朝代 {state.block.length > 0 && <span className="dot" />}
            <span className="caret">▾</span>
          </button>
          {blockOpen && (
            <div className="popover">
              <h4>屏蔽朝代</h4>
              <p>从地图、结果和图谱中排除所选朝代；可多选。</p>
              <div className="dyn-grid">
                {facets.dynasties.filter((d) => d !== "不详").map((d) => (
                  <button
                    key={d}
                    className={`dyn-chip ${state.block.includes(d) ? "on" : ""}`}
                    onClick={() => toggleBlock(d)}
                  >
                    {d}
                  </button>
                ))}
              </div>
              {state.block.length > 0 && (
                <button className="clear" onClick={() => onChange({ ...state, block: [] })}>
                  全部清除（已屏蔽：{state.block.join("、")}）
                </button>
              )}
            </div>
          )}
        </div>

        <div className="chip-wrap">
          <button
            className={`chip ${state.focus ? "active" : ""}`}
            onClick={() => { setFocusOpen((v) => !v); setBlockOpen(false); }}
            aria-expanded={focusOpen}
          >
            专注搜索 {state.focus && `· ${state.focus}`}
            <span className="caret">▾</span>
          </button>
          {focusOpen && (
            <div className="popover">
              <h4>专注搜索</h4>
              <p>限定实体类型；可与屏蔽朝代、模糊、关联组合。</p>
              <div className="dyn-grid">
                {["", "人物", "地点", "作品", "事件", "体裁"].map((f) => (
                  <button
                    key={f || "all"}
                    className={`dyn-chip ${state.focus === f ? "on" : ""}`}
                    onClick={() => setFocus(f)}
                  >
                    {f || "全部"}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
      <div className="filter-summary">
        {summary ? `已启用 ${summary}` : "未启用限定 · 地图显示全部词条"}
      </div>
    </div>
  );
}
