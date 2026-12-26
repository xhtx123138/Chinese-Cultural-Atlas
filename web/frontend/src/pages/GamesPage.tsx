import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import TopBar from "../components/TopBar";

type GameKey = "flower" | "match" | "timeline" | "order" | "guess" | "map";

const FLOWER_ROUNDS = [
  { char: "月", correct: "明月几时有？把酒问青天。", wrong: ["大江东去，浪淘尽，千古风流人物。", "不识庐山真面目，只缘身在此山中。"], note: "苏轼《水调歌头》" },
  { char: "山", correct: "横看成岭侧成峰，远近高低各不同。", wrong: ["举头望明月，低头思故乡。", "大江东去，浪淘尽。"], note: "苏轼《题西林壁》" },
  { char: "水", correct: "水光潋滟晴方好，山色空蒙雨亦奇。", wrong: ["明月几时有？把酒问青天。", "会当凌绝顶，一览众山小。"], note: "苏轼《饮湖上初晴后雨》" },
  { char: "花", correct: "待到重阳日，还来就菊花。", wrong: ["床前明月光，疑是地上霜。", "白日依山尽，黄河入海流。"], note: "孟浩然《过故人庄》" },
  { char: "风", correct: "春风又绿江南岸，明月何时照我还。", wrong: ["大漠孤烟直，长河落日圆。", "会当凌绝顶，一览众山小。"], note: "王安石《泊船瓜洲》" },
  { char: "云", correct: "只在此山中，云深不知处。", wrong: ["海内存知己，天涯若比邻。", "野火烧不尽，春风吹又生。"], note: "贾岛《寻隐者不遇》" },
  { char: "雪", correct: "孤舟蓑笠翁，独钓寒江雪。", wrong: ["采菊东篱下，悠然见南山。", "海上生明月，天涯共此时。"], note: "柳宗元《江雪》" },
  { char: "酒", correct: "劝君更尽一杯酒，西出阳关无故人。", wrong: ["会当凌绝顶，一览众山小。", "春眠不觉晓，处处闻啼鸟。"], note: "王维《送元二使安西》" },
];

const GUESS_ROUNDS = [
  { clue: "被贬黄州，写《寒食帖》，号东坡居士。", answer: "苏轼", options: ["王羲之", "苏轼", "李白", "杜甫"], note: "苏轼，北宋文学家、书画家。" },
  { clue: "东晋人，写《兰亭集序》，被称“书圣”。", answer: "王羲之", options: ["王羲之", "颜真卿", "赵孟頫", "米芾"], note: "王羲之，东晋书法家。" },
  { clue: "明代画家，为老师陈宽七十寿作《庐山高图》。", answer: "沈周", options: ["文徵明", "沈周", "唐寅", "仇英"], note: "沈周，吴门画派开创者之一。" },
  { clue: "秦代丞相，会稽刻石的撰书者。", answer: "李斯", options: ["李斯", "章惇", "周作人", "赵之谦"], note: "李斯，秦代政治家、书法家。" },
  { clue: "北宋人，写《会稽帖》，中国珍宝馆藏。", answer: "章惇", options: ["章惇", "蔡襄", "米芾", "黄庭坚"], note: "章惇，北宋政治家、书法家。" },
  { clue: "清代书画家、篆刻家，刻“会稽赵之谦字撝叔印”。", answer: "赵之谦", options: ["赵之谦", "吴昌硕", "邓石如", "齐白石"], note: "赵之谦，会稽人。" },
  { clue: "现代作家，辑《会稽郡故书杂集》。", answer: "周作人", options: ["周作人", "鲁迅", "胡适", "郁达夫"], note: "周作人，现代作家。" },
  { clue: "唐太宗派他去骗取《兰亭集序》，又命人摹写。", answer: "萧翼", options: ["萧翼", "辩才", "冯承素", "虞世南"], note: "萧翼赚兰亭的故事。" },
];

const MATCH_PAIRS = [
  { id: "m1", person: "王羲之", work: "兰亭集序" },
  { id: "m2", person: "苏轼", work: "黄州寒食诗帖" },
  { id: "m3", person: "沈周", work: "庐山高图" },
  { id: "m4", person: "李斯", work: "会稽刻石" },
  { id: "m5", person: "章惇", work: "会稽帖" },
  { id: "m6", person: "赵之谦", work: "赵之谦印" },
];

const TIMELINE = [
  { year: -210, label: "秦·会稽刻石", detail: "李斯撰书，秦始皇三十七年巡会稽。" },
  { year: 353, label: "东晋·兰亭雅集", detail: "永和九年，王羲之与群贤修禊。" },
  { year: 1082, label: "北宋·黄州寒食帖", detail: "苏轼贬黄州第三年寒食节作。" },
  { year: 1749, label: "清·黄州府志", detail: "乾隆十四年刻本。" },
  { year: 1915, label: "民国·会稽郡故书杂集", detail: "周作人辑，民国四年。" },
];

const ORDER_CHUNKS = [
  "永和九年", "岁在癸丑", "暮春之初", "会于", "会稽山阴之兰亭", "修禊事也", "群贤毕至", "少长咸集",
];

const MAP_ROUNDS = [
  { place: "兰亭", answer: "浙江绍兴", options: ["浙江绍兴", "湖北黄冈", "江西九江", "江苏苏州"], note: "绍兴兰亭，王羲之修禊处。" },
  { place: "黄州", answer: "湖北黄冈", options: ["湖北黄冈", "浙江绍兴", "江西九江", "河南洛阳"], note: "苏轼贬黄州，即今湖北黄冈。" },
  { place: "庐山", answer: "江西九江", options: ["江西九江", "湖北黄冈", "浙江绍兴", "安徽黄山"], note: "庐山在江西九江南部。" },
  { place: "会稽", answer: "浙江绍兴", options: ["浙江绍兴", "江苏南京", "河南洛阳", "陕西西安"], note: "会稽郡，今浙江绍兴一带。" },
  { place: "白鹿洞书院", answer: "江西九江", options: ["江西九江", "湖南长沙", "福建武夷山", "浙江杭州"], note: "庐山五老峰南麓。" },
];

const BEST_KEY = "wenmai.game.best.v2";

function shuffle<T>(arr: T[]): T[] {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function loadBest(): Record<string, number> {
  try { return JSON.parse(localStorage.getItem(BEST_KEY) || "{}"); } catch { return {}; }
}

function saveBest(key: string, score: number) {
  const b = loadBest();
  if (!b[key] || score > b[key]) {
    b[key] = score;
    localStorage.setItem(BEST_KEY, JSON.stringify(b));
  }
}

function useCountdown(seconds: number, running: boolean, onEnd: () => void) {
  const [left, setLeft] = useState(seconds);
  const ended = useRef(false);
  const endRef = useRef(onEnd);
  endRef.current = onEnd;
  useEffect(() => {
    setLeft(seconds);
    ended.current = false;
  }, [seconds]);
  useEffect(() => {
    if (!running) return;
    const t = window.setInterval(() => {
      setLeft((s) => {
        if (s <= 1) {
          if (!ended.current) { ended.current = true; endRef.current(); }
          return 0;
        }
        return s - 1;
      });
    }, 1000);
    return () => window.clearInterval(t);
  }, [running]);
  return left;
}

export default function GamesPage() {
  const [tab, setTab] = useState<GameKey>("flower");
  const [hard, setHard] = useState(true);
  const [best, setBest] = useState<Record<string, number>>(() => loadBest());

  const complete = (key: string, score: number) => {
    saveBest(key, score);
    setBest(loadBest());
  };

  const games: { key: GameKey; name: string; tag: string }[] = [
    { key: "flower", name: "飞花令·限时", tag: "诗句" },
    { key: "match", name: "文脉配对", tag: "记忆" },
    { key: "timeline", name: "年表排序", tag: "时间" },
    { key: "order", name: "曲水流觞", tag: "排序" },
    { key: "guess", name: "人物猜谜", tag: "人物" },
    { key: "map", name: "地图定位", tag: "地理" },
  ];

  return (
    <>
      <TopBar />
      <main className="admin-page games-page">
        <div className="admin-head">
          <div>
            <div className="hero-kicker">PLAY · 文脉小游戏 v2</div>
            <h1>不只认人，还要抢时间、连对子</h1>
            <p>六种玩法：飞花令、配对、年表、排序、猜谜、地图定位。答对连击加分，答错清零；每局都有倒计时。</p>
          </div>
          <div className="curate-links">
            <button className={`difficulty-toggle ${hard ? "on" : ""}`} onClick={() => setHard((v) => !v)}>
              {hard ? "进阶模式 · 35s" : "轻松模式 · 60s"}
            </button>
            <Link to="/exhibition" className="admin-back">3D 展厅 →</Link>
            <Link to="/" className="admin-back">← 返回首页</Link>
          </div>
        </div>

        <div className="game-tabs">
          {games.map((g) => (
            <button key={g.key} className={tab === g.key ? "active" : ""} onClick={() => setTab(g.key)}>
              {g.name}<small>{g.tag}</small>
            </button>
          ))}
        </div>

        <div className="game-scorebar">
          <span>本地最佳：{Object.entries(best).length ? Object.entries(best).map(([k, v]) => `${games.find((g) => g.key === k)?.name || k} ${v}`).join(" · ") : "还没有记录"}</span>
          <span>{hard ? "进阶：短计时 / 高连击" : "轻松：长计时 / 基础分"}</span>
        </div>

        {tab === "flower" && (
          <QuizGame
            key={`flower-${hard}`}
            title="飞花令 · 找含字的句子"
            bestKey="flower"
            time={hard ? 45 : 70}
            hard={hard}
            rounds={FLOWER_ROUNDS.map((r) => ({
              prompt: `哪一句含有“${r.char}”？`,
              options: shuffle([r.correct, ...r.wrong]),
              answer: r.correct,
              note: r.note,
            }))}
            onComplete={complete}
          />
        )}
        {tab === "guess" && (
          <QuizGame
            key={`guess-${hard}`}
            title="人物猜谜 · 看线索认人"
            bestKey="guess"
            time={hard ? 50 : 80}
            hard={hard}
            rounds={GUESS_ROUNDS.map((r) => ({
              prompt: r.clue,
              options: shuffle(r.options),
              answer: r.answer,
              note: r.note,
            }))}
            onComplete={complete}
          />
        )}
        {tab === "map" && (
          <QuizGame
            key={`map-${hard}`}
            title="地图定位 · 这个人/地在哪里"
            bestKey="map"
            time={hard ? 45 : 70}
            hard={hard}
            rounds={MAP_ROUNDS.map((r) => ({
              prompt: `“${r.place}”位于今天的哪里？`,
              options: shuffle(r.options),
              answer: r.answer,
              note: r.note,
            }))}
            onComplete={complete}
          />
        )}
        {tab === "match" && <MatchGame key={`match-${hard}`} hard={hard} onComplete={complete} />}
        {tab === "timeline" && <TimelineGame key={`timeline-${hard}`} hard={hard} onComplete={complete} />}
        {tab === "order" && <OrderGame key={`order-${hard}`} hard={hard} onComplete={complete} />}
      </main>
    </>
  );
}

interface QuizRound {
  prompt: string;
  options: string[];
  answer: string;
  note: string;
}

function QuizGame({
  title, rounds, time, hard, bestKey, onComplete,
}: {
  title: string; rounds: QuizRound[]; time: number; hard: boolean; bestKey: string;
  onComplete: (key: string, score: number) => void;
}) {
  const [i, setI] = useState(0);
  const [score, setScore] = useState(0);
  const [streak, setStreak] = useState(0);
  const [picked, setPicked] = useState("");
  const [done, setDone] = useState(false);
  const [msg, setMsg] = useState("");
  const round = rounds[i % rounds.length];
  const finish = () => {
    if (done) return;
    setDone(true);
    onComplete(bestKey, score);
  };
  const left = useCountdown(time, !done, finish);

  const pick = (s: string) => {
    if (picked || done) return;
    setPicked(s);
    if (s === round.answer) {
      const bonus = hard ? 2 : 1.5;
      setScore((x) => x + Math.round(10 * bonus * (1 + streak * 0.25)));
      setStreak((x) => x + 1);
      setMsg("答对了，连击 +1");
    } else {
      setStreak(0);
      setMsg(`答错，正确是“${round.answer}”`);
    }
  };
  const next = () => {
    if (i + 1 >= rounds.length) { finish(); return; }
    setI(i + 1);
    setPicked("");
    setMsg("");
  };

  return (
    <section className="game-card">
      <div className="game-head">
        <h2>{title}</h2>
        <span className={`game-timer ${left <= 10 ? "danger" : ""}`}>⏱ {left}s · 得分 {score} · 连击 {streak}</span>
      </div>
      <div className="game-progress"><i style={{ width: `${((i + (picked ? 1 : 0)) / rounds.length) * 100}%` }} /></div>
      <p className="game-clue">{round.prompt}</p>
      <div className="game-options">
        {round.options.map((s) => (
          <button key={s} disabled={!!picked}
            className={`game-option ${picked ? (s === round.answer ? "right" : s === picked ? "wrong" : "") : ""}`}
            onClick={() => pick(s)}>{s}</button>
        ))}
      </div>
      {picked && (
        <div className="game-feedback">
          <span>{msg} {round.note && <em>· {round.note}</em>}</span>
          <button className="admin-secondary" onClick={next}>{i + 1 >= rounds.length ? "结算" : "下一题 →"}</button>
        </div>
      )}
      {done && <p className="game-hint">本局结束：{score} 分。最佳成绩已记录在本地。</p>}
    </section>
  );
}

function MatchGame({ hard, onComplete }: { hard: boolean; onComplete: (key: string, score: number) => void }) {
  const deck = useMemo(() => shuffle(MATCH_PAIRS.flatMap((p) => [
    { key: `${p.id}-p`, pair: p.id, text: p.person, kind: "人物" },
    { key: `${p.id}-w`, pair: p.id, text: p.work, kind: "作品" },
  ])), []);
  const [open, setOpen] = useState<number[]>([]);
  const [matched, setMatched] = useState<string[]>([]);
  const [moves, setMoves] = useState(0);
  const [msg, setMsg] = useState("翻开两张，人物配作品");
  const [done, setDone] = useState(false);
  const lock = useRef(false);
  const finish = () => {
    if (done) return;
    setDone(true);
    onComplete("match", Math.max(0, 120 - moves * 5 - (hard ? 0 : 10)));
  };
  const left = useCountdown(hard ? 75 : 110, !done, finish);

  const flip = (idx: number) => {
    if (lock.current || done || open.includes(idx) || matched.includes(deck[idx].pair)) return;
    const nextOpen = [...open, idx];
    setOpen(nextOpen);
    if (nextOpen.length === 2) {
      setMoves((m) => m + 1);
      const [a, b] = nextOpen;
      if (deck[a].pair === deck[b].pair) {
        const pair = deck[a].pair;
        setMatched((m) => [...m, pair]);
        setOpen([]);
        setMsg("配对成功，继续");
      } else {
        lock.current = true;
        setMsg("不匹配，记一下位置");
        window.setTimeout(() => { setOpen([]); lock.current = false; }, 650);
      }
    }
  };

  return (
    <section className="game-card">
      <div className="game-head"><h2>文脉配对 · 人物 ↔ 作品</h2><span className={`game-timer ${left <= 15 ? "danger" : ""}`}>⏱ {left}s · 步数 {moves}</span></div>
      <p className="game-hint">{msg}。全部配完按步数计分。</p>
      <div className="match-grid">
        {deck.map((c, idx) => {
          const shown = open.includes(idx) || matched.includes(c.pair);
          return (
            <button key={c.key} className={`match-card ${shown ? "shown" : ""} ${matched.includes(c.pair) ? "matched" : ""}`}
              onClick={() => flip(idx)} disabled={shown || done}>
              {shown ? <><small>{c.kind}</small><b>{c.text}</b></> : <span>文脉</span>}
            </button>
          );
        })}
      </div>
      <div className="game-feedback">
        <span>{matched.length}/{MATCH_PAIRS.length} 对</span>
        {done && <button className="admin-secondary" onClick={() => window.location.reload()}>再来一局</button>}
      </div>
      {done && <p className="game-hint">本局结束，得分已记录。</p>}
    </section>
  );
}

function TimelineGame({ hard, onComplete }: { hard: boolean; onComplete: (key: string, score: number) => void }) {
  const events = useMemo(() => shuffle(TIMELINE), []);
  const [picked, setPicked] = useState<number[]>([]);
  const [wrong, setWrong] = useState(0);
  const [msg, setMsg] = useState("按时间从早到晚依次点击");
  const [done, setDone] = useState(false);
  const finish = (penalty = 0) => {
    if (done) return;
    setDone(true);
    onComplete("timeline", Math.max(0, 100 - penalty * 8 - (hard ? 0 : 10)));
  };
  const left = useCountdown(hard ? 55 : 85, !done, () => finish(wrong));

  const click = (idx: number) => {
    if (done || picked.includes(idx)) return;
    if (picked.length === 0 || events[idx].year > events[picked[picked.length - 1]].year) {
      const next = [...picked, idx];
      setPicked(next);
      setMsg(next.length === events.length ? "顺序全对！" : "对了，继续");
      if (next.length === events.length) {
        window.setTimeout(() => finish(wrong), 300);
      }
    } else {
      setWrong((w) => w + 1);
      setMsg("顺序不对，再想想：先秦，再东晋…");
    }
  };

  return (
    <section className="game-card">
      <div className="game-head"><h2>年表排序 · 从秦到民国</h2><span className={`game-timer ${left <= 12 ? "danger" : ""}`}>⏱ {left}s · 错 {wrong}</span></div>
      <p className="game-hint">{msg}。年份点击后才显示。</p>
      <div className="timeline-list">
        {events.map((e, idx) => (
          <button key={e.label} className={`timeline-item ${picked.includes(idx) ? "done" : ""}`} onClick={() => click(idx)} disabled={done}>
            <span>{picked.includes(idx) ? `${e.year < 0 ? "前" + Math.abs(e.year) : e.year}` : "?"}</span>
            <b>{picked.includes(idx) ? e.label : "点击放入时间线"}</b>
            <small>{picked.includes(idx) ? e.detail : "先判断它属于哪一段"}</small>
          </button>
        ))}
      </div>
      <div className="game-feedback"><span>已排 {picked.length}/{events.length}</span>{done && <button className="admin-secondary" onClick={() => window.location.reload()}>再来一局</button>}</div>
    </section>
  );
}

function OrderGame({ hard, onComplete }: { hard: boolean; onComplete: (key: string, score: number) => void }) {
  const [pool, setPool] = useState(() => shuffle(ORDER_CHUNKS));
  const [picked, setPicked] = useState<string[]>([]);
  const [wrong, setWrong] = useState(0);
  const [msg, setMsg] = useState("按《兰亭集序》开篇顺序点击");
  const [done, setDone] = useState(false);
  const finish = () => {
    if (done) return;
    setDone(true);
    onComplete("order", Math.max(0, 100 - wrong * 10 - (hard ? 0 : 10)));
  };
  const left = useCountdown(hard ? 50 : 80, !done, finish);

  const pick = (s: string) => {
    if (done || picked.includes(s)) return;
    if (s === ORDER_CHUNKS[picked.length]) {
      const next = [...picked, s];
      setPicked(next);
      setMsg(next.length === ORDER_CHUNKS.length ? "全对！这就是永和九年的开篇。" : "对了，继续");
      if (next.length === ORDER_CHUNKS.length) window.setTimeout(finish, 300);
    } else {
      setWrong((w) => w + 1);
      setMsg(`“${s}”还不到这里，再看看`);
    }
  };

  return (
    <section className="game-card">
      <div className="game-head"><h2>曲水流觞 · 把开篇排回原位</h2><span className={`game-timer ${left <= 12 ? "danger" : ""}`}>⏱ {left}s · 错 {wrong}</span></div>
      <p className="game-hint">{msg}。共 8 块，比原来多一倍。</p>
      <div className="order-picked">
        {picked.length ? picked.map((x, i) => <span key={i}>{x}</span>) : <em>从下面选第一块…</em>}
      </div>
      <div className="order-pool">
        {pool.map((x) => (
          <button key={x} disabled={picked.includes(x) || done} onClick={() => pick(x)}>{x}</button>
        ))}
      </div>
      <div className="game-feedback">
        <span>已排 {picked.length}/{ORDER_CHUNKS.length}</span>
        <button className="admin-secondary" onClick={() => { setPool(shuffle(ORDER_CHUNKS)); setPicked([]); setWrong(0); setMsg("重排开始"); setDone(false); }}>重排</button>
      </div>
    </section>
  );
}
