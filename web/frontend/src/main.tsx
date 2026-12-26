import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { loadData } from "./data";
import "./styles/app.css";

async function boot() {
  const root = document.getElementById("root")!;
  root.innerHTML = '<div style="padding:80px 24px;text-align:center;font-family:serif;color:#4d7a66;letter-spacing:.2em">文脉山河 · 载入中…</div>';
  // 先拿后端全量数据；后端不可用时自动回退到 src/data 的静态 JSON。
  await loadData();
  root.innerHTML = "";
  ReactDOM.createRoot(root).render(
    <React.StrictMode>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </React.StrictMode>
  );
}

void boot();
