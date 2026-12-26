import { useMemo } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import TopBar from "../components/TopBar";
import FilterChips from "../components/FilterChips";
import ChinaMap from "../components/ChinaMap";
import { hotEntries, places, stats, topics } from "../data";
import { parseSearchState, search, toSearchParams } from "../lib/search";
import { typeColor } from "../lib/format";
import type { SearchState } from "../types";

export default function Home() {
  const [params, setParams] = useSearchParams();
  const nav = useNavigate();
  const state = useMemo(() => parseSearchState(params), [params]);
  const result = useMemo(() => search(state), [state]);
  const dataStats = stats();
  const hot = hotEntries(6);

  const onChange = (next: SearchState) => setParams(toSearchParams(next), { replace: true });

  const openPlace = (name: string, id: string) => {
    if (id.startsWith("n") || id.startsWith("topic-")) {
      const hit = result.items.find((e) => e.name === name) || result.items.find((e) => e.id === id);
      if (hit) return nav(`/entry/${hit.id}`);
    }
    nav(`/search?q=${encodeURIComponent(name)}`);
  };

  return (
    <>
      <TopBar />
      <FilterChips state={state} onChange={onChange} />
      <div className="home-hero">
        <div>
          <div className="hero-kicker">WENMAI SHANHE · 2026</div>
          <h1 className="hero-title">山河入卷，文脉可寻</h1>
          <p className="hero-sub">
            以人物、作品、地点为节点，沿关系走一条可解释的路；每条线都尽量追到出处。
          </p>
          <div className="home-actions">
            <Link to="/exhibition" className="hero-action primary">进入 3D 展厅</Link>
            <Link to="/games" className="hero-action">玩一局文脉小游戏</Link>
          </div>
        </div>
        <div className="hero-stats">
          <div><b>{dataStats.entries}</b><span>词条</span></div>
          <div><b>{dataStats.places}</b><span>地点</span></div>
          <div><b>{dataStats.relations}</b><span>关系</span></div>
        </div>
      </div>

      <div className="home-grid">
        <div className="map-card">
          <div className="map-head">
            <div>
              <div className="map-title">山河舆图</div>
              <div className="map-sub">唐 · 宋 · 魏晋 · 点击墨点进入词条</div>
            </div>
            <div className="map-stat">
              <b>{result.places.length}</b> 处 · <b>{result.total}</b> 条
            </div>
          </div>
          <ChinaMap
            places={result.places}
            onSelect={(p) => openPlace(p.name, p.id)}
          />
          <div className="map-note">
            地图为课堂演示用简化底图；上线前请替换为自然资源部标准地图并标注审图号。
          </div>
        </div>

        <aside className="side">
          <div className="side-card">
            <div className="side-title">热门条目 <span>按关系数</span></div>
            <div className="hot-list">
              {hot.map((e, i) => (
                <a className="hot-item" key={e.id} href={`/entry/${e.id}`} onClick={(ev) => { ev.preventDefault(); nav(`/entry/${e.id}`); }}>
                  <span className="hot-num">{String(i + 1).padStart(2, "0")}</span>
                  <span className="hot-name">{e.name}</span>
                  <span className="hot-type">{e.dynasty || e.topic} · {e.type}</span>
                </a>
              ))}
            </div>
          </div>

          <div className="side-card">
            <div className="side-title">当前筛选 <span>{result.total} 条</span></div>
            <div className="filter-lines">
              <div>检索词：<b>{state.q || "（未输入）"}</b></div>
              <div>模糊词条：<b>{state.fuzzy ? "开" : "关"}</b></div>
              <div>关联搜索：<b>{state.relation ? "开" : "关"}</b></div>
              <div>屏蔽朝代：<b>{state.block.length ? state.block.join("、") : "无"}</b></div>
              <div>专注范围：<b>{state.focus || "全部"}</b></div>
            </div>
          </div>

          <div className="side-card">
            <div className="side-title">地点索引 <span>{places.length} 项</span></div>
            {topics.map((t) => {
              const list = places.filter((p) => p.topic === t.name).slice(0, 4);
              if (!list.length) return null;
              return (
                <div key={t.name} style={{ marginBottom: 8 }}>
                  <div className="filter-lines" style={{ marginBottom: 4 }}>
                    <div><b>{t.name}</b> · {t.modern}</div>
                  </div>
                  <div className="place-index">
                    {list.map((p) => (
                      <a
                        key={p.id}
                        className="place-item"
                        href={`/search?q=${encodeURIComponent(p.name)}`}
                        onClick={(ev) => { ev.preventDefault(); openPlace(p.name, p.id); }}
                      >
                        <span className="pdot" style={{ background: typeColor("地点") }} />
                        {p.name}
                        <span className="pcount">{p.topic_count || p.count}</span>
                      </a>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </aside>
      </div>

      <footer className="footer">
        <div>文脉山河 · 文化主题关联地图 · 课程作业（2026）</div>
        <div>数据为课堂演示整理；出处见各词条页。 <a href="/search?q=兰亭">从兰亭开始</a></div>
      </footer>
    </>
  );
}
