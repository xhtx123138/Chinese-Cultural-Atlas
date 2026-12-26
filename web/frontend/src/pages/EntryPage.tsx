import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import TopBar from "../components/TopBar";
import ChinaMap from "../components/ChinaMap";
import RelationGraph from "../components/RelationGraph";
import { entryById, placeOfEntry, relatedEntries } from "../data";
import { confidenceLabel, short, statusLabel, typeColor } from "../lib/format";
import type { PlacePoint } from "../types";

const TOPIC_LINE: Record<string, string> = {
  兰亭: "此地有崇山峻岭，茂林修竹",
  黄州: "一蓑烟雨任平生",
  庐山: "不识庐山真面目",
  会稽: "会于会稽山阴之兰亭",
};

export default function EntryPage() {
  const { id } = useParams();
  const nav = useNavigate();
  const entry = id ? entryById.get(id) : undefined;
  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const [toast, setToast] = useState("");
  const [reason, setReason] = useState("");
  const [field, setField] = useState("relation");
  const [newValue, setNewValue] = useState("");

  const related = useMemo(() => (entry ? relatedEntries(entry) : []), [entry]);

  if (!entry) {
    return (
      <>
        <TopBar />
        <div className="notfound">
          <h1>此地无碑</h1>
          <p>这个词条不在当前数据里。可以回舆图，或从兰亭开始。</p>
          <button className="btn primary" onClick={() => nav("/")}>返回舆图</button>
        </div>
      </>
    );
  }

  const place = placeOfEntry(entry);
  const miniPlaces: PlacePoint[] = entry.places.length
    ? entry.places.map((p, i) => ({
        id: `mini-${entry.id}-${i}`, name: p.name, modern: p.modern || "",
        lon: p.lon, lat: p.lat, dynasty: entry.dynasty, count: 1,
        topic_count: 1, figures: [entry.name], topic: entry.topic, summary: p.note || "",
      }))
    : place
      ? [{ ...place, id: "mini-" + place.id, figures: [entry.name] }]
      : [];

  const poems = entry.works.filter((w) => w.line).slice(0, 3);
  const vertical = poems[0]?.line || TOPIC_LINE[entry.topic] || entry.summary;

  const submitFeedback = () => {
    if (reason.trim().length < 5) {
      setToast("理由至少 5 个字，写清依据");
      return;
    }
    const payload = { target_type: "node", target_id: entry.id, field, new_value: newValue, reason, submitter: "匿名（演示）", at: new Date().toISOString() };
    try {
      const old = JSON.parse(localStorage.getItem("wenmai_feedback") || "[]");
      old.push({ ...payload, entry: entry.name });
      localStorage.setItem("wenmai_feedback", JSON.stringify(old.slice(-50)));
    } catch { /* ignore */ }
    // 如果网站后端在，顺手 POST 一次；失败不影响本地记录。
    fetch("/api/corrections", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }).catch(() => undefined);
    setFeedbackOpen(false);
    setReason("");
    setNewValue("");
    setToast("已记录，待审核（演示版存在本地）");
  };

  return (
    <>
      <TopBar />
      <div className="entry-page">
        <div className="entry-bg" aria-hidden>
          <div className="entry-ink" />
          <div className="entry-char">{entry.name.slice(0, 1)}</div>
          <div className="entry-seal">
            {(entry.dynasty || "古").slice(0, 1)}
            <br />
            {entry.type.slice(0, 1)}
          </div>
          <div className="entry-vertical">{vertical}</div>
        </div>

        <div className="entry-inner">
          <div className="brand-rail">文脉山河 · 舆图卷 · 词条</div>
          <div className="breadcrumb">
            <Link to="/">舆图</Link>
            <span>/</span>
            <Link to={`/search?q=${encodeURIComponent(entry.topic)}`}>{entry.topic}</Link>
            <span>/</span>
            <span>{entry.name}</span>
          </div>

          <header className="entry-head">
            <div className="hero-kicker">{entry.topic} · {entry.type} · {entry.status}</div>
            <h1 className="entry-title">{entry.name}</h1>
            <div className="entry-meta">
              {entry.dynasty && <span className="meta-pill red">{entry.dynasty}</span>}
              <span className="meta-pill">{entry.type}{entry.subtype && entry.subtype !== entry.type ? ` · ${entry.subtype}` : ""}</span>
              {entry.years && <span className="meta-pill jade">{entry.years}</span>}
              {entry.genre && <span className="meta-pill">{entry.genre}</span>}
              <span className="meta-pill">{statusLabel(entry.status)} · {confidenceLabel(entry.confidence)} {entry.confidence.toFixed(2)}</span>
            </div>
            {entry.aliases.length > 0 && (
              <div className="entry-aliases">别名：{entry.aliases.join(" / ")}</div>
            )}
            <p className="entry-summary">{entry.summary || "暂无摘要。"}</p>
            <div className="tag-row">
              {entry.tags.map((t) => <span key={t}>{t}</span>)}
              <span>{entry.sources.length} 个来源</span>
            </div>
          </header>

          <div className="entry-grid">
            <div className="entry-main">
              <section className="section">
                <div className="section-title"><h2>生平行迹</h2><span>{entry.timeline.length} 条</span></div>
                {entry.timeline.length ? (
                  <div className="timeline">
                    {entry.timeline.map((t, i) => (
                      <div className="timeline-item" key={`${t.year}-${i}`}>
                        <div className="timeline-year">{t.year || "—"}</div>
                        <div className="timeline-text">
                          {t.text}
                          {t.place && <span className="timeline-place">@{t.place}</span>}
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="hint">暂无系年数据；先按朝代与关系阅读。</p>
                )}
              </section>

              <section className="section">
                <div className="section-title"><h2>{entry.type === "人物" ? "代表作品" : "相关文本"}</h2><span>{entry.works.length} 条</span></div>
                {entry.works.length ? (
                  <div className="work-list">
                    {entry.works.slice(0, 8).map((w, i) => {
                      const target = entryById.get(
                        Array.from(entryById.values()).find((e) => e.name === w.title)?.id || ""
                      );
                      return (
                        <div className="work-item" key={`${w.title}-${i}`}>
                          <div className="work-num">{String(i + 1).padStart(2, "0")}</div>
                          <div>
                            <div className="work-title">
                              {target ? <Link to={`/entry/${target.id}`}>{w.title}</Link> : w.title}
                              {w.relation && w.relation !== "本条目" && <span className="hot-type"> · {w.relation}</span>}
                            </div>
                            {w.line && <div className="work-line">{short(w.line, 80)}</div>}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <p className="hint">暂无关联作品。</p>
                )}
              </section>

              <section className="section">
                <div className="section-title"><h2>关联词条</h2><span>{related.length} 条</span></div>
                {related.length ? (
                  <div className="related-list">
                    {related.map((e) => (
                      <Link className="related-item" to={`/entry/${e.id}`} key={e.id}>
                        <span className="dot" style={{ background: typeColor(e.type) }} />
                        <span className="name">{e.name}</span>
                        <span className="kind">{e.type}</span>
                      </Link>
                    ))}
                  </div>
                ) : (
                  <p className="hint">暂无关联词条。</p>
                )}
              </section>
            </div>

            <aside className="entry-side">
              <RelationGraph entry={entry} onNavigate={(x) => nav(`/entry/${x}`)} />

              <div className="mini-card">
                <div className="relation-head">
                  <h3>地理足迹</h3>
                  <span className="map-note">{miniPlaces.length} 处</span>
                </div>
                {miniPlaces.length ? (
                  <ChinaMap places={miniPlaces} mini showLabels={false} />
                ) : (
                  <p className="hint">暂无坐标；可在数据里补 lon/lat。</p>
                )}
              </div>

              <div className="source-card">
                <div className="relation-head">
                  <h3>出处与依据</h3>
                  <span className="map-note">{entry.sources.length} 个</span>
                </div>
                {entry.sources.length ? (
                  <div className="source-list">
                    {entry.sources.map((s, i) => (
                      <div className="source-item" key={`${s.label}-${i}`}>
                        <span className="num">{String(i + 1).padStart(2, "0")}</span>
                        {s.url ? <a href={s.url} target="_blank" rel="noopener noreferrer">{s.label || s.url}</a> : <span>{s.label}</span>}
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="hint">暂无来源；按项目规则不能标“已核对”。</p>
                )}
                <div className="status-line">
                  <span className={`status-badge ${entry.status === "已核对" ? "ok" : "warn"}`}>{entry.status}</span>
                  <span>口径：没有来源/依据的条目只到“待核对”或“存疑”。</span>
                  <Link to={`/curate?focus=${entry.id}`} className="status-edit">去校对 →</Link>
                </div>
                <button className="btn" style={{ marginTop: 12 }} onClick={() => setFeedbackOpen(true)}>
                  纠错 / 反馈
                </button>
              </div>

              {entry.media.length > 0 && (
                <div className="mini-card">
                  <div className="relation-head">
                    <h3>图像</h3>
                    <span className="map-note">{entry.media.length} 张</span>
                  </div>
                  <div className="media-grid">
                    {entry.media.map((m, i) => (
                      m.local ? (
                        <a key={i} href={m.page_url || m.url} target="_blank" rel="noopener noreferrer" title={`${m.credit || ""} ${m.license || ""}`}>
                          <img src={m.local} alt={m.credit || entry.name} loading="lazy" />
                        </a>
                      ) : (
                        <span key={i} className="hint">{m.credit || "图片待补"}</span>
                      )
                    ))}
                  </div>
                  <p className="map-note">图片已获人工数据提供者授权，用于本课程网站/课堂展示；转载或商用请另行确认。</p>
                </div>
              )}
            </aside>
          </div>
        </div>

        <footer className="footer">
          <div>文脉山河 · {entry.topic} · {entry.name}</div>
          <div>数据与出处仅用于课堂演示；发现错误请点“纠错 / 反馈”。</div>
        </footer>
      </div>

      {feedbackOpen && (
        <div className="modal" role="dialog" aria-modal="true">
          <div className="modal-mask" onClick={() => setFeedbackOpen(false)} />
          <div className="modal-card">
            <h2>纠错 / 反馈</h2>
            <p>提交后是“待审核”，不会立刻改数据；理由至少 5 个字。</p>
            <div className="form-grid">
              <label>要改什么
                <select value={field} onChange={(e) => setField(e.target.value)}>
                  <option value="relation">关系</option>
                  <option value="name">名称</option>
                  <option value="dynasty">朝代</option>
                  <option value="status">状态</option>
                  <option value="source_url">出处链接</option>
                </select>
              </label>
              <label>新值<input value={newValue} onChange={(e) => setNewValue(e.target.value)} placeholder="例如：收藏 / 《宣和画谱》" /></label>
              <label>理由<textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="写清依据，例：《宣和画谱》卷二著录为内府收藏，非临摹" /></label>
              <div style={{ display: "flex", gap: 10 }}>
                <button className="btn primary" onClick={submitFeedback}>提交（待审核）</button>
                <button className="btn ghost" onClick={() => setFeedbackOpen(false)}>取消</button>
              </div>
            </div>
          </div>
        </div>
      )}

      {toast && <div className="toast" onClick={() => setToast("")}>{toast}</div>}
    </>
  );
}
