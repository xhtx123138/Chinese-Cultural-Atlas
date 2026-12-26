import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import TopBar from "../components/TopBar";
import { entries, places, relations, topics } from "../data";

interface ImportResult {
  inserted?: Record<string, number>;
  updated?: Record<string, number>;
  skipped?: number;
  errors?: string[];
  remap?: Record<string, string>;
}

export default function AdminPage() {
  const [file, setFile] = useState<File | null>(null);
  const [token, setToken] = useState(() => localStorage.getItem("import_token") || "");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState("");
  const [drag, setDrag] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const pick = (f: File | null) => {
    setError("");
    setResult(null);
    if (f && !f.name.toLowerCase().endsWith(".zip")) {
      setError("请选择采集台导出的 .zip 数据包");
      setFile(null);
      return;
    }
    setFile(f);
  };

  const doImport = async () => {
    if (!file) return setError("请先选择 zip");
    if (!token.trim()) return setError("请填写 IMPORT_TOKEN（与服务器环境变量一致）");
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const res = await fetch("/api/import/package", {
        method: "POST",
        headers: {
          "Content-Type": "application/zip",
          "X-Import-Token": token.trim(),
        },
        body: file,
      });
      const body = await res.json();
      if (!res.ok || body.code !== 0) throw new Error(body.message || `HTTP ${res.status}`);
      localStorage.setItem("import_token", token.trim());
      setResult(body.data || {});
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar />
      <main className="admin-page">
        <div className="admin-head">
          <div>
            <div className="hero-kicker">DATA INTAKE · 数据导入</div>
            <h1>把采集台的成果，接进山河</h1>
            <p>
              上传采集台导出的 zip；后端会重映射 ID、校验字段、把新词条挂到主题地图点上。
              新数据默认“待核对”，导入后刷新首页即可搜索、看地图。
            </p>
          </div>
          <Link to="/" className="admin-back">← 返回首页</Link>
        </div>

        <div className="admin-grid">
          <section className="admin-card">
            <div className="admin-card-head">
              <h2>上传数据包</h2>
              <span className="admin-tag">POST /api/import/package</span>
            </div>

            <label
              className={"drop-zone" + (drag ? " drag" : "")}
              onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
              onDragLeave={() => setDrag(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDrag(false);
                pick(e.dataTransfer.files?.[0] || null);
              }}
            >
              <input
                ref={inputRef}
                type="file"
                accept=".zip,application/zip"
                onChange={(e) => pick(e.target.files?.[0] || null)}
              />
              <span className="drop-icon">↓</span>
              <strong>{file ? file.name : "点击选择，或把 zip 拖到这里"}</strong>
              <span className="muted">
                {file ? `${(file.size / 1024 / 1024).toFixed(2)} MB` : "采集台 → 导出 / 导入 → 生成数据包"}
              </span>
            </label>

            <div className="admin-field">
              <label htmlFor="import-token">IMPORT_TOKEN</label>
              <input
                id="import-token"
                type="password"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="服务器环境变量里的口令"
                autoComplete="off"
              />
            </div>

            <button className="admin-primary" onClick={doImport} disabled={busy || !file}>
              {busy ? "导入中…" : "导入并扩充网页"}
            </button>

            {error && <div className="admin-error">{error}</div>}
            {result && (
              <div className="admin-result">
                <strong>导入完成</strong>
                <pre>{JSON.stringify(result, null, 2)}</pre>
                <button className="admin-secondary" onClick={() => { window.location.href = "/"; }}>
                  刷新首页，查看新词条 / 地图
                </button>
              </div>
            )}
          </section>

          <aside className="admin-side">
            <div className="admin-card">
              <h2>当前数据</h2>
              <div className="admin-stats">
                <div><b>{entries.length}</b><span>词条</span></div>
                <div><b>{places.length}</b><span>地点</span></div>
                <div><b>{relations.length}</b><span>关系</span></div>
                <div><b>{topics.length}</b><span>主题</span></div>
              </div>
              <p className="muted">
                导入后这里不会实时变；刷新首页后，前端从 <code>/api/ui/bootstrap</code> 重新取全量数据。
              </p>
            </div>

            <div className="admin-card">
              <h2>导入规则</h2>
              <ul className="admin-list">
                <li>必须带正确的 <code>X-Import-Token</code>；默认口令务必改。</li>
                <li>采集包的 <code>n9xxx/e9xxx</code> 会重映射到下一个 4 位 ID。</li>
                <li>同主题同名会复用，不重复造词条；自环/非法边跳过。</li>
                <li>新词条按主题挂到已有地图点（如兰亭 → 绍兴兰亭），地图计数会增加。</li>
                <li>导入数据一律“待核对”；不会自动变成“已核对”。</li>
                <li>zip 上限默认 50MB，可在服务器用 <code>MAX_UPLOAD_MB</code> 调。</li>
              </ul>
            </div>
          </aside>
        </div>
      </main>
    </>
  );
}
