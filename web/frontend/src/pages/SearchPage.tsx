import { useMemo } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import TopBar from "../components/TopBar";
import FilterChips from "../components/FilterChips";
import ChinaMap from "../components/ChinaMap";
import { entries } from "../data";
import { parseSearchState, search, toSearchParams } from "../lib/search";
import { highlight, typeColor } from "../lib/format";
import type { PlacePoint, SearchState } from "../types";

const RECOMMEND = ["兰亭集序", "王羲之", "黄州寒食诗帖", "庐山"];

export default function SearchPage() {
  const [params, setParams] = useSearchParams();
  const nav = useNavigate();
  const state = useMemo(() => parseSearchState(params), [params]);
  const result = useMemo(() => search(state), [state]);
  const q = state.q.trim();

  const onChange = (next: SearchState) => setParams(toSearchParams(next), { replace: true });

  const openPlace = (p: PlacePoint) => {
    const hit = result.items.find((e) => e.name === p.name);
    if (hit) return nav(`/entry/${hit.id}`);
    nav(`/search?q=${encodeURIComponent(p.name)}`);
  };

  return (
    <>
      <TopBar />
      <FilterChips state={state} onChange={onChange} />
      <div className="search-page">
        <div className="search-head">
          <div>
            <div className="hero-kicker">SEARCH / 舆图检索</div>
            <h1>{q ? `检索「${q}」` : "全部词条"}</h1>
            <div className="count">命中 {result.total} 条 · {result.tookMs} ms · 地图上 {result.places.length} 处</div>
          </div>
          <div className="filter-summary">
            {state.focus ? `专注 ${state.focus} · ` : ""}
            {state.block.length ? `屏蔽 ${state.block.join("、")} · ` : ""}
            {state.relation ? "关联一跳" : "直接匹配"}
          </div>
        </div>

        <div className="result-grid">
          <div>
            {result.items.length === 0 ? (
              <div className="empty-state">
                <h3>未有匹配</h3>
                <p>换一个词，或清除筛选；也可以从下面几个入口开始。</p>
                <div className="chips">
                  {RECOMMEND.map((n) => {
                    const e = entries.find((x) => x.name === n);
                    return e ? (
                      <button key={n} className="chip" onClick={() => nav(`/entry/${e.id}`)}>{n}</button>
                    ) : (
                      <button key={n} className="chip" onClick={() => onChange({ ...state, q: n, block: [], focus: "" })}>{n}</button>
                    );
                  })}
                </div>
              </div>
            ) : (
              <div className="result-list">
                {result.items.map((e) => {
                  const from = result.relatedFrom[e.id];
                  return (
                    <article
                      className="result-card"
                      key={e.id}
                      onClick={() => nav(`/entry/${e.id}`)}
                      role="link"
                      tabIndex={0}
                      onKeyDown={(ev) => { if (ev.key === "Enter") nav(`/entry/${e.id}`); }}
                    >
                      <div className="result-title">
                        <span style={{
                          width: 8, height: 8, borderRadius: "50%",
                          background: typeColor(e.type), display: "inline-block", flex: "0 0 8px",
                        }} />
                        <h3>{e.name}</h3>
                        <span className="result-meta">
                          {e.dynasty || "—"} · {e.type}
                          {e.genre ? ` · ${e.genre}` : ""}
                        </span>
                      </div>
                      <div className="result-summary" dangerouslySetInnerHTML={highlight(e.summary || "暂无摘要", q)} />
                      <div className="result-tags">
                        {e.aliases.slice(0, 3).map((a) => <span key={a}>{a}</span>)}
                        {e.places.slice(0, 1).map((p) => <span key={p.name}>{p.name}</span>)}
                        <span>{e.sources.length} 个来源</span>
                      </div>
                      {from && <div className="result-reason">关联自：{from}（沿关系边扩展一跳）</div>}
                    </article>
                  );
                })}
              </div>
            )}
          </div>

          <div className="map-card" style={{ position: "sticky", top: 24 }}>
            <div className="map-head">
              <div>
                <div className="map-title">检索地图</div>
                <div className="map-sub">{q ? `「${q}」命中的地点` : "全部地点"}</div>
              </div>
            </div>
            <ChinaMap places={result.places} onSelect={openPlace} />
          </div>
        </div>
      </div>

      <footer className="footer">
        <div>文脉山河 · 检索结果</div>
        <div>检索只做字面匹配；同义异形请用别名或在词条页查看。</div>
      </footer>
    </>
  );
}
