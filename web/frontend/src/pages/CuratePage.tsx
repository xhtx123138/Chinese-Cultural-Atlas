import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import TopBar from "../components/TopBar";
import { entries as allEntries, relations as allRelations, topics as initialTopics } from "../data";
import type { Entry, RelationEdge } from "../types";

const STATUSES = ["已核对", "待核对", "存疑"];
type Kind = "entries" | "relations";

export default function CuratePage() {
  const [params] = useSearchParams();
  const focus = params.get("focus") || "";
  const [token, setToken] = useState(() => localStorage.getItem("review_token") || localStorage.getItem("import_token") || "");
  const [reviewer, setReviewer] = useState(() => localStorage.getItem("reviewer") || "");
  const [note, setNote] = useState("");
  const [kind, setKind] = useState<Kind>("entries");
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [entries, setEntries] = useState<Entry[]>(() => [...allEntries]);
  const [relations, setRelations] = useState<RelationEdge[]>(() => [...allRelations]);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState("");
  const [geoName, setGeoName] = useState("");
  const [geoTopic, setGeoTopic] = useState(initialTopics[0]?.name || "");
  const [geoLon, setGeoLon] = useState("");
  const [geoLat, setGeoLat] = useState("");
  const [geoModern, setGeoModern] = useState("");
  const [geoAttach, setGeoAttach] = useState(true);
  const [geoMsg, setGeoMsg] = useState("");
  const [geoBusy, setGeoBusy] = useState(false);
  const [topicRows, setTopicRows] = useState(() => [...initialTopics]);
  const [topicName, setTopicName] = useState("");
  const [topicAliases, setTopicAliases] = useState("");
  const [topicSummary, setTopicSummary] = useState("");
  const [topicLon, setTopicLon] = useState("");
  const [topicLat, setTopicLat] = useState("");
  const [topicModern, setTopicModern] = useState("");
  const [topicMsg, setTopicMsg] = useState("");
  const [selected, setSelected] = useState<string[]>([]);

  const filteredEntries = useMemo(() => {
    const nq = q.trim().toLowerCase();
    return entries.filter((e) => {
      if (status && e.status !== status) return false;
      if (!nq) return true;
      return [e.id, e.name, e.topic, e.type, e.dynasty].some((x) => (x || "").toLowerCase().includes(nq));
    });
  }, [entries, q, status]);

  const filteredRelations = useMemo(() => {
    const nq = q.trim().toLowerCase();
    return relations.filter((r) => {
      if (status && r.status !== status) return false;
      if (!nq) return true;
      return [r.id, r.source_name, r.target_name, r.relation, r.topic]
        .some((x) => (x || "").toLowerCase().includes(nq));
    });
  }, [relations, q, status]);

  const change = async (target: Kind, id: string, next: string) => {
    if (!token.trim()) return setMsg("请先填校对口令（服务器 REVIEW_TOKEN）");
    if (!reviewer.trim()) return setMsg("请填校对/复核人");
    setBusy(id);
    setMsg("");
    try {
      const res = await fetch(`/api/ui/${target}/${encodeURIComponent(id)}/status`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Review-Token": token.trim(),
        },
        body: JSON.stringify({ status: next, reviewer: reviewer.trim(), note: note.trim() }),
      });
      const body = await res.json();
      if (!res.ok || body.code !== 0) throw new Error(body.message || `HTTP ${res.status}`);
      localStorage.setItem("review_token", token.trim());
      localStorage.setItem("reviewer", reviewer.trim());
      if (target === "entries") {
        setEntries((prev) => prev.map((e) => e.id === id ? { ...e, status: next } : e));
      } else {
        setRelations((prev) => prev.map((r) => r.id === id ? { ...r, status: next } : r));
      }
      setMsg(`${id} → ${next}`);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy("");
    }
  };

  const lookupGeo = async () => {
    if (!geoName.trim()) return setGeoMsg("先填地名");
    setGeoBusy(true);
    setGeoMsg("查询中…");
    try {
      const res = await fetch(`/api/geo/geocode?name=${encodeURIComponent(geoName.trim())}`);
      const body = await res.json();
      if (!res.ok || body.code !== 0) throw new Error(body.message || `HTTP ${res.status}`);
      if (!body.data.found || !body.data.result) {
        setGeoMsg("本地库/联网都没查到；请手动填经纬度，别硬猜。");
      } else {
        const r = body.data.result;
        setGeoLon(String(r.lon));
        setGeoLat(String(r.lat));
        setGeoModern(r.modern || "");
        setGeoMsg(`来源：${r.source || "geo"}；请人工确认后再保存。`);
      }
    } catch (e) {
      setGeoMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setGeoBusy(false);
    }
  };

  const savePlace = async () => {
    if (!token.trim()) return setGeoMsg("先填校对口令（REVIEW_TOKEN）");
    if (!geoName.trim() || !geoLon || !geoLat) return setGeoMsg("地名、经度、纬度都要填");
    setGeoBusy(true);
    try {
      const res = await fetch("/api/ui/places", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Review-Token": token.trim() },
        body: JSON.stringify({
          name: geoName.trim(), topic: geoTopic || geoName.trim(),
          lon: Number(geoLon), lat: Number(geoLat), modern: geoModern,
          attach_topic: geoAttach, reviewer: reviewer.trim() || "前端补点",
        }),
      });
      const body = await res.json();
      if (!res.ok || body.code !== 0) throw new Error(body.message || `HTTP ${res.status}`);
      setGeoMsg(`已保存地图点，挂接 ${body.data.attached} 条同主题词条；刷新首页看地图。`);
    } catch (e) {
      setGeoMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setGeoBusy(false);
    }
  };

  const lookupTopicGeo = async () => {
    if (!topicName.trim()) return setTopicMsg("先填主题名");
    setTopicMsg("查询中…");
    try {
      const res = await fetch(`/api/geo/geocode?name=${encodeURIComponent(topicName.trim())}`);
      const body = await res.json();
      if (!res.ok || body.code !== 0) throw new Error(body.message || `HTTP ${res.status}`);
      if (!body.data.found || !body.data.result) {
        setTopicMsg("没查到；可手填经纬度，或不建地图点。");
      } else {
        const r = body.data.result;
        setTopicLon(String(r.lon));
        setTopicLat(String(r.lat));
        setTopicModern(r.modern || "");
        setTopicMsg(`来源：${r.source || "geo"}；确认后保存。`);
      }
    } catch (e) {
      setTopicMsg(e instanceof Error ? e.message : String(e));
    }
  };

  const saveTopic = async () => {
    if (!token.trim()) return setTopicMsg("先填校对口令（REVIEW_TOKEN）");
    if (!topicName.trim()) return setTopicMsg("主题名不能为空");
    try {
      const res = await fetch("/api/ui/topics", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Review-Token": token.trim() },
        body: JSON.stringify({
          name: topicName.trim(), aliases: topicAliases,
          summary: topicSummary, lon: topicLon, lat: topicLat, modern: topicModern,
        }),
      });
      const body = await res.json();
      if (!res.ok || body.code !== 0) throw new Error(body.message || `HTTP ${res.status}`);
      const t = body.data;
      setTopicRows((prev) => {
        const i = prev.findIndex((x) => x.name === t.name);
        if (i < 0) return [...prev, t];
        return prev.map((x) => x.name === t.name ? t : x);
      });
      setGeoTopic(t.name);
      setTopicMsg(`已保存主题“${t.name}”；首页主题筛选会刷新`);
    } catch (e) {
      setTopicMsg(e instanceof Error ? e.message : String(e));
    }
  };

  const batchApply = async (next: string) => {
    if (!selected.length) return setMsg("先勾选要批量处理的条目");
    if (!token.trim() || !reviewer.trim()) return setMsg("批量操作也要填校对口令和复核人");
    setBusy("batch");
    try {
      const res = await fetch("/api/ui/batch_status", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Review-Token": token.trim() },
        body: JSON.stringify({ kind, ids: selected, status: next, reviewer: reviewer.trim(), note: note.trim() }),
      });
      const body = await res.json();
      if (!res.ok || body.code !== 0) throw new Error(body.message || `HTTP ${res.status}`);
      if (kind === "entries") {
        setEntries((prev) => prev.map((e) => selected.includes(e.id) ? { ...e, status: next } : e));
      } else {
        setRelations((prev) => prev.map((r) => selected.includes(r.id) ? { ...r, status: next } : r));
      }
      setMsg(`批量 ${body.data.updated} 条 → ${next}`);
      setSelected([]);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy("");
    }
  };

  const changeEntryTopic = async (id: string, next: string) => {
    if (!token.trim()) return setMsg("先填校对口令");
    try {
      const res = await fetch(`/api/ui/entries/${encodeURIComponent(id)}/topic`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Review-Token": token.trim() },
        body: JSON.stringify({ topic: next }),
      });
      const body = await res.json();
      if (!res.ok || body.code !== 0) throw new Error(body.message || `HTTP ${res.status}`);
      setEntries((prev) => prev.map((e) => e.id === id ? { ...e, topic: next } : e));
      setMsg(`${id} 主题 → ${next}`);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    }
  };

  const visibleIds = (kind === "entries" ? filteredEntries : filteredRelations).map((x) => x.id);
  const allVisibleSelected = visibleIds.length > 0 && visibleIds.every((id) => selected.includes(id));
  const toggleAll = () => setSelected(allVisibleSelected ? [] : visibleIds);
  const toggleOne = (id: string) => setSelected((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]);

  return (
    <>
      <TopBar />
      <main className="admin-page">
        <div className="admin-head">
          <div>
            <div className="hero-kicker">CURATE · 数据校对</div>
            <h1>把“待核对”变成有签字的结论</h1>
            <p>
              这里改的是网页数据的 status；保存后写入 <code>data/ui</code> 并立即对首页/搜索生效。
              只有填了校对人和口令才会保存；机器置信度不会自动变成“已核对”。
            </p>
          </div>
          <div className="curate-links">
            <Link to="/admin" className="admin-back">数据导入 →</Link>
            <Link to="/" className="admin-back">← 返回首页</Link>
          </div>
        </div>

        <div className="admin-card">
          <div className="curate-toolbar">
            <label>校对口令
              <input type="password" value={token} onChange={(e) => setToken(e.target.value)} placeholder="REVIEW_TOKEN" />
            </label>
            <label>校对/复核人
              <input value={reviewer} onChange={(e) => setReviewer(e.target.value)} placeholder="真名" />
            </label>
            <label>备注
              <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="依据/说明（可空）" />
            </label>
            <label>状态
              <select value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">全部</option>
                {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </label>
            <label className="curate-search">搜索
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="ID / 名称 / 主题" />
            </label>
          </div>

          <div className="geo-panel">
            <div className="geo-panel-head">
              <b>主题管理</b>
              <span>前端直接新增/修改主题；有经纬度会自动生成地图点</span>
            </div>
            <div className="geo-panel-grid">
              <label>主题名
                <input value={topicName} onChange={(e) => setTopicName(e.target.value)} placeholder="如：苏州 / 扬州 / 西湖" />
              </label>
              <label>别名（逗号分隔）
                <input value={topicAliases} onChange={(e) => setTopicAliases(e.target.value)} placeholder="姑苏,吴门" />
              </label>
              <label>经度
                <input value={topicLon} onChange={(e) => setTopicLon(e.target.value)} placeholder="120.6200" />
              </label>
              <label>纬度
                <input value={topicLat} onChange={(e) => setTopicLat(e.target.value)} placeholder="31.3000" />
              </label>
              <label className="geo-wide">摘要 / 现代地名
                <input value={topicSummary} onChange={(e) => setTopicSummary(e.target.value)} placeholder="主题说明（可空）" />
              </label>
            </div>
            <div className="geo-panel-actions">
              <button className="btn" onClick={lookupTopicGeo}>联网查经纬度</button>
              <button className="admin-primary geo-save" onClick={saveTopic}>保存主题</button>
              {topicMsg && <span className="curate-msg">{topicMsg}</span>}
            </div>
          </div>

          <div className="geo-panel">
            <div className="geo-panel-head">
              <b>地图补点</b>
              <span>没有经纬度的数据：先查地名，人工确认后再挂到地图</span>
            </div>
            <div className="geo-panel-grid">
              <label>地名
                <input value={geoName} onChange={(e) => setGeoName(e.target.value)} placeholder="苏州 / 绍兴兰亭 / 白鹿洞书院" />
              </label>
              <label>挂到主题
                <select value={geoTopic} onChange={(e) => setGeoTopic(e.target.value)}>
                  {topicRows.map((t) => <option key={t.name} value={t.name}>{t.name}</option>)}
                </select>
              </label>
              <label>经度
                <input value={geoLon} onChange={(e) => setGeoLon(e.target.value)} placeholder="120.6200" />
              </label>
              <label>纬度
                <input value={geoLat} onChange={(e) => setGeoLat(e.target.value)} placeholder="31.3000" />
              </label>
              <label className="geo-wide">现代地名/备注
                <input value={geoModern} onChange={(e) => setGeoModern(e.target.value)} placeholder="江苏苏州（可空）" />
              </label>
            </div>
            <div className="geo-panel-actions">
              <button className="btn" onClick={lookupGeo} disabled={geoBusy}>联网查经纬度</button>
              <label className="geo-check">
                <input type="checkbox" checked={geoAttach} onChange={(e) => setGeoAttach(e.target.checked)} />
                把同主题、还没有地图点的词条挂到这个点
              </label>
              <button className="admin-primary geo-save" onClick={savePlace} disabled={geoBusy}>保存地图点</button>
              {geoMsg && <span className="curate-msg">{geoMsg}</span>}
            </div>
          </div>

          <div className="curate-tabs">
            <button className={kind === "entries" ? "active" : ""} onClick={() => { setKind("entries"); setSelected([]); }}>
              词条 {filteredEntries.length}
            </button>
            <button className={kind === "relations" ? "active" : ""} onClick={() => { setKind("relations"); setSelected([]); }}>
              关系 {filteredRelations.length}
            </button>
            {msg && <span className="curate-msg">{msg}</span>}
          </div>

          <div className="batch-bar">
            <label className="geo-check">
              <input type="checkbox" checked={allVisibleSelected} onChange={toggleAll} />
              全选当前 {visibleIds.length} 条
            </label>
            <span>已选 {selected.length} 条</span>
            {STATUSES.map((s) => (
              <button key={s} className="btn tiny" disabled={busy === "batch" || !selected.length}
                onClick={() => batchApply(s)}>批量改为 {s}</button>
            ))}
            {selected.length > 0 && <button className="btn tiny" onClick={() => setSelected([])}>清空选择</button>}
          </div>

          {kind === "entries" ? (
            <div className="table-wrap curate-table-wrap">
              <table className="table curate-table">
                <thead>
                  <tr><th>选</th><th>ID</th><th>名称</th><th>主题 / 类型</th><th>当前状态</th><th>来源</th><th>改为</th></tr>
                </thead>
                <tbody>
                  {filteredEntries.map((e) => (
                    <tr key={e.id} className={focus === e.id ? "focus-row" : ""}>
                      <td><input type="checkbox" checked={selected.includes(e.id)} onChange={() => toggleOne(e.id)} /></td>
                      <td>{e.id}</td>
                      <td><b>{e.name}</b><div className="sub">{e.dynasty}</div></td>
                      <td>
                        <select className="topic-select" value={e.topic} onChange={(ev) => changeEntryTopic(e.id, ev.target.value)}>
                          {topicRows.map((t) => <option key={t.name} value={t.name}>{t.name}</option>)}
                          {!topicRows.some((t) => t.name === e.topic) && <option value={e.topic}>{e.topic}</option>}
                        </select>
                        <div className="sub">{e.type} · {e.subtype}</div>
                      </td>
                      <td><span className={`status-badge ${e.status === "已核对" ? "ok" : "warn"}`}>{e.status}</span></td>
                      <td>{e.sources.length} 个</td>
                      <td className="curate-actions">
                        {STATUSES.map((s) => (
                          <button key={s} disabled={busy === e.id || e.status === s}
                            className={`btn tiny ${s === "已核对" ? "primary" : ""}`}
                            onClick={() => change("entries", e.id, s)}>{s}</button>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!filteredEntries.length && <p className="muted" style={{ padding: 16 }}>没有匹配词条。</p>}
            </div>
          ) : (
            <div className="table-wrap curate-table-wrap">
              <table className="table curate-table">
                <thead>
                  <tr><th>选</th><th>ID</th><th>关系</th><th>主题</th><th>当前状态</th><th>改为</th></tr>
                </thead>
                <tbody>
                  {filteredRelations.map((r) => (
                    <tr key={r.id}>
                      <td><input type="checkbox" checked={selected.includes(r.id)} onChange={() => toggleOne(r.id)} /></td>
                      <td>{r.id}</td>
                      <td><b>{r.source_name}</b> —{r.relation}→ <b>{r.target_name}</b></td>
                      <td>{r.topic}</td>
                      <td><span className={`status-badge ${r.status === "已核对" ? "ok" : "warn"}`}>{r.status}</span></td>
                      <td className="curate-actions">
                        {STATUSES.map((s) => (
                          <button key={s} disabled={busy === r.id || r.status === s}
                            className={`btn tiny ${s === "已核对" ? "primary" : ""}`}
                            onClick={() => change("relations", r.id, s)}>{s}</button>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!filteredRelations.length && <p className="muted" style={{ padding: 16 }}>没有匹配关系。</p>}
            </div>
          )}
          <p className="muted" style={{ marginTop: 12 }}>
            主题分布：{topicRows.map((t) => `${t.name} ${t.node_count}`).join(" · ")}。
            改状态只影响展示与统计，不伪造来源；未查证不要点“已核对”。
          </p>
        </div>
      </main>
    </>
  );
}
