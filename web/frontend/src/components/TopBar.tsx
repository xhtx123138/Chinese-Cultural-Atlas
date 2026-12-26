import { Link } from "react-router-dom";
import SearchBox from "./SearchBox";

export default function TopBar() {
  return (
    <header className="topbar">
      <Link to="/" className="brand" aria-label="文脉山河首页">
        <span className="seal">文</span>
        <span>
          <div className="brand-title">文脉山河</div>
          <div className="brand-sub">中国古典文学知识图谱</div>
        </span>
      </Link>
      <SearchBox />
      <div className="beta-slot">
        <Link to="/exhibition" className="admin-link" title="3D 书画展厅">3D 展厅</Link>
        <Link to="/games" className="admin-link" title="古代文化小游戏">小游戏</Link>
        <Link to="/curate" className="admin-link" title="修改词条/关系的核对状态">数据校对</Link>
        <Link to="/admin" className="admin-link" title="导入采集台导出的数据包">数据导入</Link>
      </div>
    </header>
  );
}
