(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const S = {
    sources: [], candidate: null, jobTimer: null, jobId: "", crawlMode: "auto",
    settings: null, defaultsApplied: false, selected: new Set(),
    candidateSort: { key: "id", dir: "asc" },
    thresholds: { auto_pass: 0.6, high: 0.85 },
  };

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));

  async function api(path, opts = {}) {
    const init = { method: opts.method || "GET", headers: {} };
    if (opts.body !== undefined) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(opts.body);
    }
    const res = await fetch(path, init);
    const text = await res.text();
    let data;
    try { data = JSON.parse(text); } catch (e) { throw new Error(text.slice(0, 240) || ("HTTP " + res.status)); }
    if (!res.ok || data.ok === false) throw new Error(data.error || ("HTTP " + res.status));
    return data;
  }

  function toast(msg, type = "") {
    const el = $("#toast");
    el.textContent = msg;
    el.className = "toast show " + type;
    clearTimeout(el._t);
    el._t = setTimeout(() => { el.className = "toast"; }, 2800);
  }

  // ---------- theme ----------
  const ICON_SUN = '<path d="M12 4V2M12 22v-2M4 12H2M22 12h-2M5.6 5.6 4.2 4.2M19.8 19.8l-1.4-1.4M18.4 5.6l1.4-1.4M4.2 19.8l1.4-1.4" stroke-width="1.8" stroke-linecap="round"/><circle cx="12" cy="12" r="4" stroke-width="1.8"/>';
  const ICON_MOON = '<path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5 8.5 8.5 0 1 0 20.5 14.2Z" stroke-width="1.8" stroke-linejoin="round"/>';

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("wm-theme", theme); } catch (e) {}
    const label = $("#theme-label");
    const icon = $("#theme-icon");
    if (label) label.textContent = theme === "dark" ? "浅色模式" : "深色模式";
    if (icon) icon.innerHTML = theme === "dark" ? ICON_SUN : ICON_MOON;
  }

  // ---------- views ----------
  const VIEWS = {
    crawl: ["采集", "按主题/关键词自动搜索，或指定链接抓取文字与图片。"],
    candidates: ["候选", "查看置信度、来源与引文；点开可编辑。"],
    review: ["复核", "低置信度必须人工；通过后才会写“已核对”。"],
    export: ["导出 / 导入", "打包 zip，导入网站后端。"],
    settings: ["设置", "运行状态、DeepSeek、诊断信息。"],
  };

  function switchView(name) {
    $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
    $$(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + name));
    const meta = VIEWS[name] || VIEWS.crawl;
    $("#page-title").textContent = meta[0];
    $("#page-sub").textContent = meta[1];
    closeSidebar();
    if (name === "candidates") loadCandidates();
    if (name === "review") { updateThresholdCopy(); loadReview(); }
    if (name === "export") loadExports();
    if (name === "settings") loadSettings();
    if (name === "crawl") loadStats();
  }

  function openSidebar() { $("#sidebar").classList.add("open"); $("#sidebar-backdrop").classList.add("show"); }
  function closeSidebar() { $("#sidebar").classList.remove("open"); $("#sidebar-backdrop").classList.remove("show"); }

  // ---------- sources ----------
  async function loadSources() {
    try {
      const d = await api("/api/sources");
      S.sources = d.sources || [];
      const sel = $("#source");
      sel.innerHTML = S.sources.map((s) => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join("");
      $("#source-table").innerHTML = S.sources.map((s) => `
        <tr><td><strong>${esc(s.name)}</strong></td>
        <td>${s.search ? "关键词搜索 + " : ""}${s.images ? "文字 / 图片" : "文字"}</td>
        <td class="sub">${esc(s.note)}</td></tr>`).join("");
      updateSourceNote();
    } catch (e) { toast("来源加载失败：" + e.message, "error"); }
  }

  function updateSourceNote() {
    const s = S.sources.find((x) => x.id === $("#source").value) || {};
    $("#source-note").textContent = s.note || "";
    const kw = $("#keyword");
    kw.disabled = false;
    kw.placeholder = s.search ? "留空则用主题；例如：兰亭集序 / 苏轼 寒食帖" : "该来源不支持自动搜索，请切到“指定 URL”";
    const hint = $("#auto-hint");
    if (hint) {
      if (S.crawlMode === "auto" && !s.search) {
        hint.textContent = "这个来源不支持自动搜索：请换“自动 / 维基文库 / 搜韵 / 共享资源”，或切到“指定 URL”。";
        hint.style.color = "var(--danger)";
      } else {
        hint.textContent = "只填主题/关键词即可，程序会自动搜索并抓取前 N 条；不用手动找 URL。";
        hint.style.color = "";
      }
    }
  }

  function setMode(mode) {
    S.crawlMode = mode === "url" ? "url" : "auto";
    $("#mode-auto").classList.toggle("active", S.crawlMode === "auto");
    $("#mode-url").classList.toggle("active", S.crawlMode === "url");
    $("#url-field").classList.toggle("hidden", S.crawlMode === "auto");
    $("#btn-start-crawl").textContent = S.crawlMode === "auto" ? "开始自动采集" : "开始采集";
    updateSourceNote();
  }

  // ---------- stats / llm ----------
  function thresholds() {
    return {
      auto_pass: Number(S.thresholds.auto_pass ?? 0.6),
      high: Number(S.thresholds.high ?? 0.85),
    };
  }

  function updateThresholdCopy() {
    const t = thresholds();
    const notice = $("#review-notice");
    if (notice) {
      notice.textContent =
        `机器通过阈值 ≥ ${t.auto_pass.toFixed(2)}；低于 ${t.auto_pass.toFixed(2)} 必须人工。` +
        `高置信阈值 ≥ ${t.high.toFixed(2)}（仅优先抽检，不等于已核对）。` +
        `人工点“通过”才会把数据状态写成“已核对”，机器不会替你签字。`;
    }
  }

  async function loadStats() {
    try {
      const d = await api("/api/stats");
      const s = d.stats || {};
      const t = thresholds();
      $("#chip-stats").textContent = `候选 ${s.candidates || 0} · 待复核 ${s.needs_human || 0}`;
      $("#review-count").textContent = s.needs_human || 0;
      const box = $("#cand-stats");
      if (box) {
        box.innerHTML = [
          ["全部候选", s.candidates || 0, "所有抓取/手动候选"],
          ["待人工", s.needs_human || 0, `置信度 < ${t.auto_pass.toFixed(2)}`],
          ["机器通过", s.auto_pass || 0, `≥ ${t.auto_pass.toFixed(2)}，待抽检`],
          ["已通过", s.approved || 0, "人工签字"],
        ].map(([k, v, hint]) => `<div class="stat-card"><b>${v}</b><span>${k}</span><div class="sub">${hint}</div></div>`).join("");
      }
    } catch (e) { /* 静默 */ }
  }

  async function loadSettings() {
    try {
      const [d, h] = await Promise.all([api("/api/settings"), api("/api/health")]);
      const l = d.llm || {};
      const s = d.settings || {};
      S.settings = s;
      S.thresholds = {
        auto_pass: Number(d.thresholds?.auto_pass ?? s.auto_pass ?? 0.6),
        high: Number(d.thresholds?.high ?? s.high ?? 0.85),
      };
      const t = S.thresholds;
      const llmLabel = l.enabled ? `LLM 已启用 · ${l.model}` : (l.has_key ? "LLM 已配置未启用" : "LLM 未配置");
      $("#llm-label").textContent = llmLabel;
      $("#llm-dot").className = "status-dot " + (l.enabled ? "ok" : "warn");
      $("#chip-db").textContent = `本地运行 · :${h.port || "—"}`;
      $("#llm-tag").textContent = l.enabled ? "已启用" : "默认关闭";

      const sel = $("#set-default-source");
      if (sel && !sel.options.length) {
        sel.innerHTML = S.sources.map((x) => `<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("");
      }
      if (sel) sel.value = s.default_source || "auto";
      $("#set-api-key").value = "";
      $("#set-api-key").placeholder = s.has_key ? "已保存，留空表示不修改" : "sk-...（保存到本机，不回传）";
      $("#set-key-hint").textContent = s.has_key
        ? `已保存：${s.api_key_masked || "已配置"}；保存位置 ${s.settings_path || "本地"}`
        : "未保存 key；也可以继续用环境变量 DEEPSEEK_API_KEY";
      $("#set-llm-enabled").checked = !!s.llm_enabled;
      $("#set-model").value = s.llm_model || "deepseek-chat";
      $("#set-daily-limit").value = s.llm_daily_limit || 50;
      $("#set-default-limit").value = s.default_limit || 3;
      $("#set-auto-images").checked = s.auto_images !== false;
      $("#set-robots").checked = !!s.respect_robots;
      $("#set-rate").value = s.rate_limit || 1;
      $("#set-auto-pass").value = t.auto_pass;
      $("#set-high").value = t.high;
      $("#set-proxy").value = s.proxy || "";
      $("#set-port").value = h.port || s.port || 5100;
      $("#set-open-browser").checked = s.open_browser !== false;
      updateThresholdCopy();

      if (!S.defaultsApplied) {
        S.defaultsApplied = true;
        if (s.default_source) $("#source").value = s.default_source;
        if (s.default_limit) $("#limit").value = s.default_limit;
        $("#include-images").checked = s.auto_images !== false;
        updateSourceNote();
      }

      const rows = [
        ["版本", h.version || "2.0"],
        ["程序目录", h.app_home || "—"],
        ["数据目录", h.data_home || "—"],
        ["数据库", h.db || "—"],
        ["设置文件", s.settings_path || "—"],
        ["静态资源", h.static_ok ? "正常" : "缺失"],
        ["LLM", l.enabled ? `启用（${l.model}）` : "未启用"],
        ["今日 AI 调用", `${l.used_today || 0} / ${l.daily_limit || 0}`],
        ["自动通过阈值", d.thresholds?.auto_pass ?? 0.6],
        ["高置信阈值", d.thresholds?.high ?? 0.85],
      ];
      $("#settings-body").innerHTML = rows.map(([k, v]) => `<tr><th style="width:120px">${esc(k)}</th><td>${esc(v)}</td></tr>`).join("");
      await loadStats();
      await loadCandidates();
      await loadReview();
    } catch (e) { toast("设置加载失败：" + e.message, "error"); }
  }

  function settingsPatch() {
    return {
      llm_enabled: $("#set-llm-enabled").checked,
      llm_model: $("#set-model").value.trim() || "deepseek-chat",
      llm_daily_limit: Number($("#set-daily-limit").value || 50),
      default_source: $("#set-default-source").value,
      default_limit: Number($("#set-default-limit").value || 3),
      auto_images: $("#set-auto-images").checked,
      respect_robots: $("#set-robots").checked,
      rate_limit: Number($("#set-rate").value || 1),
      auto_pass: Number($("#set-auto-pass").value || 0.6),
      high: Number($("#set-high").value || 0.85),
      proxy: $("#set-proxy").value.trim(),
      port: Number($("#set-port").value || 5100),
      open_browser: $("#set-open-browser").checked,
    };
  }

  async function saveSettings(extra = {}) {
    const btn = $("#btn-save-settings");
    if (btn) btn.disabled = true;
    try {
      const key = $("#set-api-key").value.trim();
      const patch = { ...settingsPatch(), ...extra };
      if (key) patch.llm_api_key = key;
      const d = await api("/api/settings", { method: "POST", body: patch });
      $("#settings-msg").textContent = d.message + (d.restart_required ? " 端口已改，重启后生效。" : "");
      toast("设置已保存", "ok");
      await loadSettings();
      await loadStats();
      await loadCandidates();
      await loadReview();
    } catch (e) {
      $("#settings-msg").textContent = e.message;
      toast(e.message, "error");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function testLLM() {
    const box = $("#settings-test");
    box.classList.remove("hidden");
    box.textContent = "调用中…";
    try {
      const d = await api("/api/settings/test_llm", { method: "POST", body: {} });
      box.textContent = JSON.stringify(d.result, null, 2);
      toast("AI 测试成功", "ok");
    } catch (e) {
      box.textContent = "失败：" + e.message;
      toast(e.message, "error");
    }
  }

  async function testNetwork() {
    const box = $("#network-result");
    box.classList.remove("hidden");
    box.textContent = "测试中…";
    try {
      const d = await api("/api/settings/test_network", { method: "POST", body: {} });
      box.textContent = `HTTP ${d.status} · ${d.bytes} bytes · ${d.elapsed}s`;
      toast("网络正常", "ok");
    } catch (e) {
      box.textContent = "失败：" + e.message;
      toast(e.message, "error");
    }
  }

  // ---------- crawl ----------
  function renderJob(job) {
    if (!job) return;
    $("#job-empty").classList.add("hidden");
    $("#job-box").classList.remove("hidden");
    $("#job-id").textContent = job.id;
    $("#job-meta").textContent = `${job.topic || "未命名主题"} · ${job.source_id || ""}`;
    const st = $("#job-status");
    st.textContent = job.status;
    st.className = "badge " + job.status;
    const tag = $("#job-tag");
    tag.textContent = job.status === "done" ? "完成" : job.status === "error" ? "失败" : "运行中";
    $("#job-progress").style.width = Math.max(2, Number(job.progress || 0)) + "%";
    $("#job-log").textContent = job.log || "";
    $("#job-log").scrollTop = $("#job-log").scrollHeight;
  }

  function pollJob(id) {
    clearInterval(S.jobTimer);
    S.jobId = id;
    const tick = async () => {
      try {
        const d = await api("/api/jobs/" + encodeURIComponent(id));
        renderJob(d.job);
        if (d.job.status === "done" || d.job.status === "error") {
          clearInterval(S.jobTimer);
          loadStats(); loadCandidates(); loadReview();
          toast(d.job.status === "done" ? "采集完成，去看候选" : "任务失败：" + (d.job.error || ""), d.job.status === "done" ? "ok" : "error");
        }
      } catch (e) {
        clearInterval(S.jobTimer);
        toast("任务状态读取失败：" + e.message, "error");
      }
    };
    tick();
    S.jobTimer = setInterval(tick, 1200);
  }

  async function startCrawl(ev) {
    ev.preventDefault();
    const btn = ev.submitter || $("#btn-start-crawl");
    if (btn) btn.disabled = true;
    try {
      const source = $("#source").value;
      const src = S.sources.find((x) => x.id === source) || {};
      const topic = $("#topic").value.trim();
      const url = $("#url").value.trim();
      const keywordInput = $("#keyword").value.trim();
      const auto = S.crawlMode === "auto";
      if (auto) {
        if (!src.search) throw new Error("这个来源不支持自动搜索：请换“自动 / 维基文库 / 搜韵 / 共享资源”，或切到“指定 URL”");
        if (!topic && !keywordInput) throw new Error("请填主题或关键词；只填主题也可以");
      } else if (!url) {
        throw new Error("请填条目页 URL，或切回“自动搜索”");
      }
      const body = {
        source,
        topic,
        url: auto ? "" : url,
        keyword: keywordInput || (auto ? topic : ""),
        limit: Number($("#limit").value || 3),
        include_images: $("#include-images").checked,
        use_ai: $("#use-ai").checked,
        subject: $("#subject").value.trim(),
        relation: $("#relation").value,
        object: $("#object").value.trim(),
        auto,
      };
      const d = await api("/api/crawl", { method: "POST", body });
      toast(auto ? "自动采集已开始：" + (body.keyword || body.topic) : "任务已开始：" + d.job_id);
      pollJob(d.job_id);
    } catch (e) {
      toast(e.message, "error");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  // ---------- manual ----------
  function openManual() {
    $("#manual-modal").classList.remove("hidden");
    $("#m-topic").value = $("#topic").value;
    $("#m-title").focus();
  }
  function closeManual() { $("#manual-modal").classList.add("hidden"); }

  async function saveManual() {
    const text = $("#m-text").value.trim();
    if (!text) return toast("请粘贴正文", "error");
    try {
      await api("/api/manual", {
        method: "POST",
        body: {
          source: "custom",
          topic: $("#m-topic").value.trim(),
          title: $("#m-title").value.trim() || "手动录入",
          author: $("#m-author").value.trim(),
          dynasty: $("#m-dynasty").value.trim(),
          url: $("#m-url").value.trim(),
          text,
          keyword: $("#m-title").value.trim(),
        },
      });
      closeManual();
      toast("已生成候选", "ok");
      switchView("candidates");
    } catch (e) { toast(e.message, "error"); }
  }

  // ---------- candidates ----------
  function statusBadge(s) {
    const map = {
      auto_pass: ["机器通过", "auto_pass"],
      needs_human: ["待人工", "needs_human"],
      approved: ["已通过", "approved"],
      rejected: ["已驳回", "rejected"],
    };
    const [label, cls] = map[s] || [s || "—", ""];
    return `<span class="badge ${cls}">${esc(label)}</span>`;
  }

  function confHtml(c) {
    const v = Number(c.confidence || 0);
    const auto = Number(S.thresholds.auto_pass ?? 0.6);
    const high = Number(S.thresholds.high ?? 0.85);
    const cls = v >= high ? "high" : v >= auto ? "mid" : "low";
    const label = v >= high ? "高置信" : v >= auto ? "机器通过" : "必须人工";
    return `<div class="conf ${cls}">
      <div class="num">${v.toFixed(2)} <span class="sub">${label}</span></div>
      <div class="bar"><i style="width:${Math.max(2, Math.round(v * 100))}%"></i></div>
    </div>`;
  }

  const collator = new Intl.Collator("zh-Hans-CN", { numeric: true, sensitivity: "base" });

  function candidateName(c) {
    if (c.kind === "edge") return `${c.subject || ""}${c.relation || ""}${c.object || ""}`;
    return c.name || c.source_title || "";
  }

  function candidateSortValue(c, key) {
    if (key === "id") return Number(String(c.id).replace(/\D/g, "")) || 0;
    if (key === "confidence") return Number(c.confidence || 0);
    if (key === "name") return candidateName(c);
    if (key === "type") return c.type || c.relation || c.kind || "";
    if (key === "status") return c.status || "";
    if (key === "source") return c.source_name || "";
    return "";
  }

  function sortCandidates(rows) {
    const { key, dir } = S.candidateSort;
    const sign = dir === "asc" ? 1 : -1;
    return [...rows].sort((a, b) => {
      const av = candidateSortValue(a, key);
      const bv = candidateSortValue(b, key);
      let cmp;
      if (typeof av === "number" && typeof bv === "number") cmp = av - bv;
      else cmp = collator.compare(String(av), String(bv));
      return cmp * sign;
    });
  }

  function updateSortHeaders() {
    $$(".table.candidates .sort").forEach((btn) => {
      const span = btn.querySelector("span");
      const active = btn.dataset.key === S.candidateSort.key;
      btn.classList.toggle("active", active);
      if (span) span.textContent = active ? (S.candidateSort.dir === "asc" ? "↑" : "↓") : "";
      btn.closest("th")?.setAttribute("aria-sort", active ? (S.candidateSort.dir === "asc" ? "ascending" : "descending") : "none");
    });
  }

  function selectedIds() {
    return Array.from(S.selected);
  }

  function updateBatchBar() {
    const n = S.selected.size;
    const bar = $("#batch-bar");
    if (!bar) return;
    bar.classList.toggle("hidden", n === 0);
    $("#batch-count").textContent = `已选 ${n} 条`;
    const all = $("#select-all");
    if (all) {
      const boxes = $$("#cand-body input[data-select]");
      all.checked = n > 0 && n === boxes.length;
      all.indeterminate = n > 0 && n < boxes.length;
    }
  }

  async function batchReview(action) {
    const ids = selectedIds();
    if (!ids.length) return toast("请先勾选候选", "error");
    const reviewer = ($("#batch-reviewer").value || $("#reviewer").value || localStorage.getItem("reviewer") || "").trim();
    const note = ($("#batch-note").value || "").trim();
    if (!reviewer) return toast("请填写复核人（真名）", "error");
    if (action === "reject" && !note) return toast("批量驳回必须写原因", "error");
    localStorage.setItem("reviewer", reviewer);
    try {
      const d = await api("/api/candidates/batch_review", { method: "POST", body: { ids, action, reviewer, note } });
      toast(`已处理 ${d.updated} 条${d.skipped ? `，跳过 ${d.skipped} 条` : ""}`, "ok");
      S.selected.clear();
      await loadCandidates();
      await loadStats();
      await loadReview();
    } catch (e) { toast(e.message, "error"); }
  }

  async function loadCandidates() {
    try {
      const q = new URLSearchParams();
      if ($("#filter-status").value) q.set("status", $("#filter-status").value);
      if ($("#filter-topic").value.trim()) q.set("topic", $("#filter-topic").value.trim());
      const d = await api("/api/candidates?" + q.toString());
      renderCandidates(d.candidates || []);
      loadStats();
    } catch (e) { toast("候选加载失败：" + e.message, "error"); }
  }

  function renderCandidates(rows) {
    $("#cand-empty").classList.toggle("hidden", rows.length > 0);
    const sorted = sortCandidates(rows);
    S.selected = new Set(selectedIds().filter((id) => sorted.some((c) => String(c.id) === id)));
    $("#cand-body").innerHTML = sorted.map((c) => {
      const title = c.kind === "edge"
        ? `${esc(c.subject || "")} <span class="sub">—${esc(c.relation || "")}→</span> ${esc(c.object || "")}`
        : `<strong>${esc(c.name || "未命名")}</strong>`;
      return `<tr>
        <td class="check-col"><input type="checkbox" data-select="${c.id}" ${S.selected.has(String(c.id)) ? "checked" : ""} aria-label="选择 ${c.id}"></td>
        <td>${c.id}</td>
        <td>${esc(c.kind)}<div class="sub">${esc(c.type || c.subtype || "")}</div></td>
        <td>${title}<div class="sub">${esc(c.topic || "")}</div></td>
        <td>${confHtml(c)}</td>
        <td>${statusBadge(c.status)}<div class="sub">${esc(c.data_status || "")}</div></td>
        <td>${esc(c.source_name || "")}<div class="sub">${esc((c.source_title || "").slice(0, 24))}</div></td>
        <td class="quote-cell"><span>${esc(c.quote || "（无引文）")}</span></td>
        <td><button class="btn small" data-open="${c.id}">复核</button></td>
      </tr>`;
    }).join("");
    updateSortHeaders();
    updateBatchBar();
  }

  // ---------- drawer ----------
  const TYPE_OPTS = ["", "文献", "书法作品", "临本", "人物", "地点", "事件"];
  const REL_OPTS = ["", "创作", "临摹", "记载", "交游", "收藏", "题跋"];
  const QT_OPTS = ["原文", "著录", "图版", "推断"];
  const KIND_OPTS = [["node", "节点"], ["evidence", "证据"], ["edge", "关系"], ["media", "图片"]];

  const opts = (arr, v, blank = "（不指定）") => arr.map((x) => {
    const val = Array.isArray(x) ? x[0] : x;
    const label = Array.isArray(x) ? x[1] : (x || blank);
    return `<option value="${esc(val)}" ${val === (v || "") ? "selected" : ""}>${esc(label)}</option>`;
  }).join("");

  function mediaHtml(media) {
    if (!media || !media.length) return "<p class='hint'>没有下载到图片。</p>";
    return `<div class="media-grid">` + media.map((m) => {
      const name = (m.local_path || "").split(/[\\/]/).pop();
      const src = name ? "/media/" + encodeURIComponent(name) : "";
      return m.status === "downloaded" && src
        ? `<a href="${esc(m.url)}" target="_blank" rel="noopener"><img src="${src}" alt="${esc(m.credit || "")}" loading="lazy"></a>`
        : `<div class="hint">图片失败：${esc((m.url || "").slice(0, 60))}</div>`;
    }).join("") + `</div>`;
  }

  function drawerHtml(c) {
    const rule = (c.edited_json && c.edited_json.rule) || {};
    const ai = c.ai_score == null ? "—" : Number(c.ai_score).toFixed(2);
    const page = c.page || {};
    return `
      <div class="notice">状态：${statusBadge(c.status)} ${esc(c.data_status || "待核对")} · 综合置信度 <b>${Number(c.confidence || 0).toFixed(2)}</b></div>
      <div class="grid-fields">
        <div class="field"><label for="f-kind">候选类型</label><select id="f-kind">${opts(KIND_OPTS, c.kind)}</select></div>
        <div class="field"><label for="f-data-status">数据状态</label><input id="f-data-status" value="${esc(c.data_status || "待核对")}" readonly></div>
        <div class="field"><label for="f-name">名称</label><input id="f-name" value="${esc(c.name || "")}"></div>
        <div class="field"><label for="f-type">类型</label><select id="f-type">${opts(TYPE_OPTS, c.type)}</select></div>
        <div class="field"><label for="f-subtype">子类型</label><input id="f-subtype" value="${esc(c.subtype || "")}"></div>
        <div class="field"><label for="f-dynasty">朝代</label><input id="f-dynasty" value="${esc(c.dynasty || "")}"></div>
        <div class="field"><label for="f-author">作者</label><input id="f-author" value="${esc(c.author || "")}"></div>
        <div class="field"><label for="f-relation">关系</label><select id="f-relation">${opts(REL_OPTS, c.relation)}</select></div>
        <div class="field"><label for="f-subject">主体</label><input id="f-subject" value="${esc(c.subject || "")}"></div>
        <div class="field"><label for="f-object">客体</label><input id="f-object" value="${esc(c.object || "")}"></div>
        <div class="field full">
          <label for="f-place-name">地名（地图落点）</label>
          <div class="url-row">
            <input id="f-place-name" value="${esc(c.place_name || "")}" placeholder="如：苏州 / 绍兴兰亭">
            <button class="btn small" type="button" id="btn-geocode">联网查经纬度</button>
          </div>
          <div class="geo-row">
            <input id="f-place-lon" type="number" step="0.0001" placeholder="经度 lon" value="${c.place_lon ?? ""}">
            <input id="f-place-lat" type="number" step="0.0001" placeholder="纬度 lat" value="${c.place_lat ?? ""}">
          </div>
          <p class="hint" id="geo-hint">${esc(c.geo_status === "suggested" ? `已建议：${c.geo_source || "geo"}；请人工确认` : (c.geo_status === "missing" ? "未查到；可手动填经纬度" : "可手填，也可点“联网查经纬度”"))}</p>
        </div>
        <div class="field full"><label for="f-source-title">出处名称</label><input id="f-source-title" value="${esc(c.source_title || "")}"></div>
        <div class="field full">
          <label for="f-source-url">出处 URL</label>
          <div class="url-row">
            <input id="f-source-url" value="${esc(c.source_url || "")}">
            <a class="btn small" id="open-source" href="${esc(c.source_url || "#")}" target="_blank" rel="noopener">打开 ↗</a>
          </div>
        </div>
        <div class="field"><label for="f-locator">位置（卷/页/句）</label><input id="f-locator" value="${esc(c.locator || "")}"></div>
        <div class="field"><label for="f-quote-type">引文类型</label><select id="f-quote-type">${opts(QT_OPTS, c.quote_type)}</select></div>
        <div class="field full"><label for="f-quote">原文 / 引文</label><textarea id="f-quote" rows="5">${esc(c.quote || "")}</textarea></div>
        <div class="field"><label for="f-reviewer">复核人（真名）</label><input id="f-reviewer" value="${esc(localStorage.getItem("reviewer") || "")}" placeholder="签字用"></div>
        <div class="field full"><label for="f-note">复核备注</label><textarea id="f-note" rows="2" placeholder="通过/驳回理由">${esc(c.review_note || "")}</textarea></div>
      </div>

      <div class="split">
        <div>
          <h3 class="subhead">规则置信度</h3>
          <p class="hint">来源 ${rule.source ?? "—"} / 引文 ${rule.quote ?? "—"}（${esc(rule.quote_state || "—")}）/
          元数据 ${rule.meta ?? "—"} / 交叉 ${rule.cross ?? "—"} / 图片 ${rule.image ?? "—"}</p>
          <p class="hint">规则分 <b>${Number(c.rule_score || 0).toFixed(2)}</b> · AI 分 <b>${ai}</b> · 综合 <b>${Number(c.confidence || 0).toFixed(2)}</b></p>
        </div>
        <div>
          <h3 class="subhead">页面信息</h3>
          <div class="page-box">${esc((page.title || "") + "\n" + (page.site || "") + "\n" + (page.final_url || page.url || ""))}</div>
        </div>
      </div>

      <h3 class="subhead">AI 复核意见</h3>
      <div class="ai-box ai-full">${esc(c.ai_reason || "AI 未运行。可在下方点“AI 审核”。")}</div>

      <details class="details">
        <summary>看页面清洗后正文（前 1200 字）</summary>
        <div class="page-box">${esc((page.cleaned_text || "").slice(0, 1200))}</div>
      </details>

      <h3 class="subhead">图片</h3>
      ${mediaHtml(c.media || [])}

      <div class="actions">
        <button class="btn primary" id="btn-save-cand">保存修改</button>
        <button class="btn" id="btn-ai-cand">AI 审核</button>
        <button class="btn primary" id="btn-approve">通过（人工签字）</button>
        <button class="btn danger" id="btn-reject">驳回</button>
      </div>
      <p class="hint">“通过”会把数据状态写成“已核对”，请确认引文能在来源页找到；机器通过不会自动变成已核对。</p>
    `;
  }

  async function openCandidate(id) {
    try {
      const d = await api("/api/candidates/" + id);
      S.candidate = d.candidate;
      $("#drawer-title").textContent = `#${d.candidate.id} · ${d.candidate.name || d.candidate.kind}`;
      $("#drawer-body").innerHTML = drawerHtml(d.candidate);
      $("#drawer").classList.remove("hidden");
      bindDrawer();
    } catch (e) { toast("打开候选失败：" + e.message, "error"); }
  }

  function closeDrawer() { $("#drawer").classList.add("hidden"); S.candidate = null; }

  function collectFields() {
    return {
      kind: $("#f-kind").value,
      name: $("#f-name").value.trim(),
      type: $("#f-type").value,
      subtype: $("#f-subtype").value.trim(),
      dynasty: $("#f-dynasty").value.trim(),
      author: $("#f-author").value.trim(),
      relation: $("#f-relation").value,
      subject: $("#f-subject").value.trim(),
      object: $("#f-object").value.trim(),
      source_title: $("#f-source-title").value.trim(),
      source_url: $("#f-source-url").value.trim(),
      locator: $("#f-locator").value.trim(),
      place_name: $("#f-place-name").value.trim(),
      place_lon: $("#f-place-lon").value.trim(),
      place_lat: $("#f-place-lat").value.trim(),
      geo_source: $("#f-place-lon").value.trim() ? "manual" : "",
      geo_status: $("#f-place-lon").value.trim() && $("#f-place-lat").value.trim() ? "confirmed" : "missing",
      quote_type: $("#f-quote-type").value,
      quote: $("#f-quote").value.trim(),
    };
  }

  function bindDrawer() {
    const urlInput = $("#f-source-url");
    const openLink = $("#open-source");
    const syncLink = () => {
      const v = (urlInput?.value || "").trim();
      if (openLink) {
        openLink.href = v || "#";
        openLink.style.opacity = v ? "1" : ".45";
        openLink.style.pointerEvents = v ? "auto" : "none";
      }
    };
    urlInput?.addEventListener("input", syncLink);
    syncLink();
    $("#btn-geocode")?.addEventListener("click", async () => {
      const name = ($("#f-place-name")?.value || "").trim();
      if (!name) return toast("先填地名，再查", "error");
      const hint = $("#geo-hint");
      if (hint) hint.textContent = "查询中…（本地库没有会联网，约几秒）";
      try {
        const d = await api("/api/geocode?name=" + encodeURIComponent(name));
        if (!d.found || !d.result) {
          if (hint) hint.textContent = "没有查到；请手动填经纬度，或换更完整的地名";
          return;
        }
        $("#f-place-lon").value = Number(d.result.lon).toFixed(4);
        $("#f-place-lat").value = Number(d.result.lat).toFixed(4);
        if (hint) hint.textContent = `来源：${d.result.source || "geo"}；${d.result.modern || ""}，请人工确认`;
      } catch (e) { if (hint) hint.textContent = "查询失败：" + e.message; }
    });
    $("#f-reviewer")?.addEventListener("change", () => localStorage.setItem("reviewer", $("#f-reviewer").value.trim()));
    $("#btn-save-cand")?.addEventListener("click", async () => {
      try {
        await api(`/api/candidates/${S.candidate.id}/edit`, { method: "POST", body: collectFields() });
        toast("已保存并重新计算置信度", "ok");
        await openCandidate(S.candidate.id);
        loadCandidates();
      } catch (e) { toast(e.message, "error"); }
    });
    $("#btn-ai-cand")?.addEventListener("click", async () => {
      try {
        toast("AI 审核中…");
        const d = await api(`/api/candidates/${S.candidate.id}/ai`, { method: "POST", body: {} });
        toast("AI 已返回", "ok");
        S.candidate = d.candidate;
        await openCandidate(S.candidate.id);
        loadCandidates();
      } catch (e) { toast(e.message, "error"); }
    });
    $("#btn-approve")?.addEventListener("click", () => reviewCurrent("approve"));
    $("#btn-reject")?.addEventListener("click", () => reviewCurrent("reject"));
  }

  async function reviewCurrent(action) {
    if (!S.candidate) return;
    const reviewer = ($("#f-reviewer")?.value || $("#reviewer").value || localStorage.getItem("reviewer") || "").trim();
    if (!reviewer) return toast("请先填写复核人（真名）", "error");
    localStorage.setItem("reviewer", reviewer);
    const note = ($("#f-note").value || "").trim();
    if (action === "reject" && !note) return toast("驳回必须写原因", "error");
    try {
      await api(`/api/candidates/${S.candidate.id}/review`, {
        method: "POST", body: { action, reviewer, note },
      });
      toast(action === "approve" ? "已通过并签字" : "已驳回", "ok");
      closeDrawer();
      loadCandidates(); loadReview(); loadStats();
    } catch (e) { toast(e.message, "error"); }
  }

  // ---------- review ----------
  async function loadReview() {
    updateThresholdCopy();
    try {
      const d = await api("/api/candidates?status=needs_human&limit=200");
      const rows = d.candidates || [];
      $("#review-empty").classList.toggle("hidden", rows.length > 0);
      $("#review-list").innerHTML = rows.map((c) => `
        <article class="review-card">
          <div class="review-head">
            <div>
              <div class="review-title">${esc(c.name || c.subject || "未命名")}</div>
              <div class="review-meta">
                <span>${esc(c.kind)} · ${esc(c.type || c.relation || "")}</span>
                <span>${esc(c.topic || "未命名主题")}</span>
                <span>${esc(c.source_name || "")}</span>
                <span>置信度 ${Number(c.confidence || 0).toFixed(2)}</span>
                ${statusBadge(c.status)}
              </div>
            </div>
            <button class="btn small" data-open="${c.id}">打开</button>
          </div>
          <div class="review-quote">${esc((c.quote || "（无引文）").slice(0, 260))}</div>
          <div class="review-actions">
            <button class="btn small" data-open="${c.id}">打开复核</button>
          </div>
        </article>`).join("");
      $("#review-count").textContent = rows.length;
    } catch (e) { toast("复核列表加载失败：" + e.message, "error"); }
  }

  async function aiBatch() {
    try {
      const d = await api("/api/ai/batch", { method: "POST", body: { limit: 5 } });
      toast(`AI 完成 ${d.done} 条`, "ok");
      loadReview(); loadCandidates();
    } catch (e) { toast(e.message, "error"); }
  }

  // ---------- export / import ----------
  async function loadExports() {
    try {
      const d = await api("/api/exports");
      const rows = d.exports || [];
      $("#export-body").innerHTML = rows.length ? rows.map((x) => {
        const name = (x.path || "").split(/[\\/]/).pop();
        return `<tr><td>${esc(x.created_at)}</td>
          <td><a href="/api/export/${encodeURIComponent(name)}">${esc(name)}</a></td>
          <td>${esc(Object.entries(x.counts || {}).map(([k, v]) => `${k} ${v}`).join(" · "))}</td>
          <td><button class="btn small" data-import="${esc(name)}">导入</button></td></tr>`;
      }).join("") : `<tr><td colspan="4" class="sub">还没有导出包。</td></tr>`;
      const sel = $("#import-zip");
      sel.innerHTML = rows.map((x) => {
        const name = (x.path || "").split(/[\\/]/).pop();
        return `<option value="${esc(name)}">${esc(name)}</option>`;
      }).join("");
    } catch (e) { toast("导出列表加载失败：" + e.message, "error"); }
  }

  async function exportPackage() {
    try {
      toast("正在打包…");
      const d = await api("/api/export", { method: "POST", body: { topic: $("#export-topic").value.trim() } });
      const box = $("#export-result");
      box.classList.remove("hidden");
      box.innerHTML = `<b>已生成：</b><a href="${d.download}">${esc(d.file)}</a> · ${esc(Object.entries(d.counts || {}).map(([k, v]) => `${k} ${v}`).join(" · "))}`;
      toast("打包完成", "ok");
      loadExports();
    } catch (e) { toast(e.message, "error"); }
  }

  async function importPackage() {
    const box = $("#import-result");
    box.textContent = "导入中…";
    try {
      const d = await api("/api/import", {
        method: "POST",
        body: {
          zip: $("#import-zip").value,
          base_url: $("#import-base").value.trim(),
          token: $("#import-token").value.trim(),
        },
      });
      box.textContent = JSON.stringify(d.result, null, 2);
      toast("导入请求已完成", "ok");
    } catch (e) {
      box.textContent = "失败：" + e.message;
      toast(e.message, "error");
    }
  }

  async function diagnostics() {
    try {
      const d = await api("/api/diagnostics");
      const box = $("#diag-result");
      box.classList.remove("hidden");
      box.textContent = JSON.stringify(d, null, 2);
    } catch (e) { toast(e.message, "error"); }
  }

  // ---------- bind ----------
  function bind() {
    $$(".nav-item").forEach((b) => b.addEventListener("click", () => switchView(b.dataset.view)));
    $("#btn-menu").addEventListener("click", openSidebar);
    $("#sidebar-backdrop").addEventListener("click", closeSidebar);
    $("#theme-toggle").addEventListener("click", () => {
      applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
    });
    $("#source").addEventListener("change", updateSourceNote);
    $("#mode-auto").addEventListener("click", () => setMode("auto"));
    $("#mode-url").addEventListener("click", () => setMode("url"));
    $$(".preset").forEach((b) => b.addEventListener("click", () => {
      $("#topic").value = b.dataset.topic || "";
      $("#keyword").value = b.dataset.keyword || "";
      $("#source").value = "auto";
      setMode("auto");
      updateSourceNote();
      $("#topic").focus();
    }));
    $("#crawl-form").addEventListener("submit", startCrawl);
    $("#btn-manual").addEventListener("click", openManual);
    $("#btn-manual-close").addEventListener("click", closeManual);
    $("#btn-manual-cancel").addEventListener("click", closeManual);
    $("#manual-mask").addEventListener("click", closeManual);
    $("#btn-manual-save").addEventListener("click", saveManual);
    $("#drawer-close").addEventListener("click", closeDrawer);
    $("#drawer-mask").addEventListener("click", closeDrawer);
    $("#btn-refresh-cands").addEventListener("click", loadCandidates);
    $("#filter-status").addEventListener("change", loadCandidates);
    $("#filter-topic").addEventListener("input", () => { clearTimeout(window._ft); window._ft = setTimeout(loadCandidates, 300); });
    $("#cand-body").addEventListener("click", (e) => {
      const b = e.target.closest("button[data-open]");
      if (b) openCandidate(b.dataset.open);
    });
    $("#cand-body").addEventListener("change", (e) => {
      const box = e.target.closest("input[data-select]");
      if (!box) return;
      if (box.checked) S.selected.add(String(box.dataset.select));
      else S.selected.delete(String(box.dataset.select));
      updateBatchBar();
    });
    $("#select-all").addEventListener("change", (e) => {
      const boxes = $$("#cand-body input[data-select]");
      S.selected.clear();
      if (e.target.checked) boxes.forEach((b) => S.selected.add(String(b.dataset.select)));
      boxes.forEach((b) => { b.checked = e.target.checked; });
      updateBatchBar();
    });
    $$(".table.candidates .sort").forEach((btn) => btn.addEventListener("click", () => {
      const key = btn.dataset.key;
      if (S.candidateSort.key === key) S.candidateSort.dir = S.candidateSort.dir === "asc" ? "desc" : "asc";
      else S.candidateSort = { key, dir: "asc" };
      loadCandidates();
    }));
    $("#batch-approve").addEventListener("click", () => batchReview("approve"));
    $("#batch-reject").addEventListener("click", () => batchReview("reject"));
    $("#batch-clear").addEventListener("click", () => { S.selected.clear(); loadCandidates(); });
    $("#review-list").addEventListener("click", (e) => {
      const b = e.target.closest("button[data-open]");
      if (b) {
        openCandidate(b.dataset.open);
      }
    });
    $("#btn-refresh-review").addEventListener("click", loadReview);
    $("#btn-ai-batch").addEventListener("click", aiBatch);
    $("#reviewer").addEventListener("change", () => localStorage.setItem("reviewer", $("#reviewer").value.trim()));
    $("#btn-save-settings").addEventListener("click", () => saveSettings());
    $("#btn-save-settings-2").addEventListener("click", () => saveSettings());
    $("#btn-test-llm").addEventListener("click", testLLM);
    $("#btn-test-network").addEventListener("click", testNetwork);
    $("#btn-clear-key").addEventListener("click", () => {
      $("#set-api-key").value = "";
      saveSettings({ llm_api_key: "__CLEAR__", llm_enabled: false });
    });
    $("#btn-export").addEventListener("click", exportPackage);
    $("#btn-import").addEventListener("click", importPackage);
    $("#btn-diagnose").addEventListener("click", diagnostics);
    $("#export-body").addEventListener("click", (e) => {
      const b = e.target.closest("button[data-import]");
      if (b) { $("#import-zip").value = b.dataset.import; toast("已选中导入包"); }
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        if (!$("#drawer").classList.contains("hidden")) closeDrawer();
        else if (!$("#manual-modal").classList.contains("hidden")) closeManual();
        else closeSidebar();
      }
    });
    window.addEventListener("error", (e) => {
      try { localStorage.setItem("wm-last-error", `${new Date().toISOString()} ${e.message}`); } catch (x) {}
    });
    window.addEventListener("unhandledrejection", (e) => {
      try { localStorage.setItem("wm-last-error", `${new Date().toISOString()} ${e.reason}`); } catch (x) {}
    });
  }

  async function init() {
    const qTheme = new URLSearchParams(location.search).get("theme");
    applyTheme(qTheme === "dark" || qTheme === "light" ? qTheme : (document.documentElement.dataset.theme || "light"));
    bind();
    setMode("auto");
    $("#reviewer").value = localStorage.getItem("reviewer") || "";
    $("#batch-reviewer").value = localStorage.getItem("reviewer") || "";
    $("#import-token").value = localStorage.getItem("import_token") || "";
    $("#import-base").value = localStorage.getItem("import_base") || "http://127.0.0.1:5000";
    $("#import-token").addEventListener("change", () => localStorage.setItem("import_token", $("#import-token").value));
    $("#import-base").addEventListener("change", () => localStorage.setItem("import_base", $("#import-base").value));
    await loadSources();
    await loadStats();
    await loadCandidates();
    await loadReview();
    await loadExports();
    await loadSettings();
    const qView = new URLSearchParams(location.search).get("view");
    if (qView && VIEWS[qView]) switchView(qView);
    const qOpen = new URLSearchParams(location.search).get("open");
    if (qOpen) openCandidate(qOpen);
  }

  document.addEventListener("DOMContentLoaded", init);
})();

