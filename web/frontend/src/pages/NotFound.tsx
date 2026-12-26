import { Link } from "react-router-dom";
import TopBar from "../components/TopBar";

export default function NotFound() {
  return (
    <>
      <TopBar />
      <div className="notfound">
        <div className="hero-kicker">404 · 此地无碑</div>
        <h1>舆图暂未展开</h1>
        <p>这个地址没有对应的词条。可以回首页，或从兰亭开始。</p>
        <div className="chips" style={{ justifyContent: "center", marginTop: 18 }}>
          <Link className="chip" to="/">返回舆图</Link>
          <Link className="chip" to="/search?q=兰亭">从兰亭开始</Link>
        </div>
      </div>
    </>
  );
}
