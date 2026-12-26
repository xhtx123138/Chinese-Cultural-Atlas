import { useEffect, useMemo, useState } from "react";
import type { CSSProperties } from "react";
import { Link } from "react-router-dom";
import TopBar from "../components/TopBar";
import { entries } from "../data";
import type { Entry } from "../types";

function artifactImage(e: Entry): string | undefined {
  return e.media.find((m) => m.local)?.local;
}

export default function ExhibitionPage() {
  const items = useMemo(
    () => entries.filter((e) => e.media.some((m) => m.local)).slice(0, 10),
    []
  );
  const [index, setIndex] = useState(0);
  const [spin, setSpin] = useState(true);
  const selected = items[index] || items[0];
  const angle = items.length ? (360 / items.length) * index : 0;

  useEffect(() => {
    if (!spin || items.length < 2) return;
    const timer = window.setInterval(() => setIndex((i) => (i + 1) % items.length), 3800);
    return () => window.clearInterval(timer);
  }, [spin, items.length]);

  const go = (delta: number) => {
    if (!items.length) return;
    setSpin(false);
    setIndex((i) => (i + delta + items.length) % items.length);
  };

  return (
    <>
      <TopBar />
      <main className="exhibition-page">
        <div className="admin-head">
          <div>
            <div className="hero-kicker">GALLERY · 3D 展厅</div>
            <h1>一卷山河，四面可观</h1>
            <p>
              把人工资料里的书画、碑帖、器物放进一个可旋转的展柜；点击展品看释文与出处。
              当前共 {items.length} 件有图像证据的展品。
            </p>
          </div>
          <div className="curate-links">
            <Link to="/games" className="admin-back">古代文化小游戏 →</Link>
            <Link to="/" className="admin-back">← 返回首页</Link>
          </div>
        </div>

        <div className="exhibition-layout">
          <section className="hall" aria-label="3D 展厅">
            <div
              className="hall-stage"
              style={{ transform: `rotateY(${-angle}deg)` }}
            >
              {items.map((e, i) => {
                const img = artifactImage(e);
                return (
                  <button
                    key={e.id}
                    className={`exhibit-card ${i === index ? "active" : ""}`}
                    style={{
                      "--a": `${(360 / items.length) * i}deg`,
                    } as CSSProperties}
                    onClick={() => { setSpin(false); setIndex(i); }}
                  >
                    {img ? <img src={img} alt={e.name} loading="lazy" /> : <div className="exhibit-fallback">{e.name.slice(0, 2)}</div>}
                    <span className="exhibit-name">{e.name}</span>
                    <span className="exhibit-meta">{e.dynasty} · {e.topic}</span>
                  </button>
                );
              })}
            </div>
            <div className="hall-floor" aria-hidden />
            <div className="hall-controls">
              <button onClick={() => go(-1)}>‹ 上一件</button>
              <button onClick={() => setSpin((s) => !s)}>{spin ? "暂停旋转" : "自动旋转"}</button>
              <button onClick={() => go(1)}>下一件 ›</button>
            </div>
          </section>

          {selected && (
            <aside className="exhibit-info">
              <div className="eyebrow">SELECTED · {selected.id}</div>
              <h2>{selected.name}</h2>
              <div className="exhibit-tags">
                <span>{selected.dynasty || "—"}</span>
                <span>{selected.topic}</span>
                <span>{selected.subtype || selected.type}</span>
              </div>
              <p>{selected.summary || "暂无摘要。"}</p>
              <div className="exhibit-source">
                {selected.sources.slice(0, 2).map((s, i) => (
                  <a key={i} href={s.url} target="_blank" rel="noopener noreferrer">{s.label} ↗</a>
                ))}
              </div>
              <Link to={`/entry/${selected.id}`} className="admin-primary exhibit-enter">进入词条 →</Link>
              <p className="muted">展品图像已获人工数据提供者授权，用于本课程网站/课堂展示。</p>
            </aside>
          )}
        </div>
      </main>
    </>
  );
}
