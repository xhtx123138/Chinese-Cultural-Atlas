# 文化主题关联地图 · 数据工具（v1）

> **v1 历史存档（2026-10-19）**：本工具是旧 CLI，已修 3 个 bug；新的带 UI 采集台在 `课题8-v2/crawler/`。
> 本 README 的 5 位 ID / 旧数据路径仅作历史参考；v2 数据是 4 位 ID、141 条。

一个命令行工具，把「400 个主题」的数据从抓取、补引文、算置信度、合并到报告，串成四段。

**只依赖 Python 3.10+ 标准库**，不用装任何包。

---

## 快速开始

```bash
cd culture-graph-tools

# 1. 校验现有数据
python run.py check   --data data/data.json

# 2. 算置信度、排审核队列
python run.py score   --data data/data.json

# 3. 补引文（先预览，人工挑一句）
python run.py quotes  --data data/data.json --topic 黄州

# 4. 写入选中的那句
python run.py quotes  --data data/data.json --only e0106 --pick 4 --apply

# 5. 合并多个主题片段
python run.py build   --inputs data/lanting.json data/huangzhou.json --out out/data.json

# 6. 出统计报告
python run.py report  --data out/data.json --media data/media.json
```

---

## 四段程序各干什么

| 命令 | 是什么 | 输入 | 输出 |
|---|---|---|---|
| `score` | **P1 评分器** | `data.json`（可带 `--verify`） | `out/data-scored.json`、`out/review-queue.md` |
| `verify` | **引文回查** | `data.json` | `out/verify.json`（`--apply` 写回清洗后的引文） |
| `seed` | **种子 → 数据** | 种子 JSON | 带 id 的数据片段 |
| `reverse` | **反查** | 地名（逗号分隔） | 由地名倒推的节点与边 |
| `selftest` | **离线自测** | 无 | 29 项检查，不联网 |
| `consistency` | **跨主题一致性** | `data.json` | `out/consistency.md` |
| `batch` | **批量续跑** | `data.json` | `out/progress.json`（断点续跑） |
| `queue` | **复核队列** | `data.json` + `verify.json` | `out/review-queue.json`（A 必审 / B 待补） |
| `review` | **审核状态套用** | `data.json` + `review.json` | 套用后的 `data.json` |
| `quotes` | **补引文** | `data.json` + 维基文库 | 写回 `evidence_list`，并重算该边置信度 |
| `fetch` | **P2 抓取器** | `data/fetch-targets.json`（`--data` 直接回填） | `out/fetch-candidates.json` |
| `build` | **P3 合并器** | 多个 `data.json`（`--incremental`） | 一份合并后的 `data.json` |
| `check` | 格式校验 | `data.json` | 退出码 0/1 |
| `report` | 统计报告 | `data.json`（+ `media.json`） | `out/report.md` |

---

## 规则（已冻结）

### 置信度 `confidence = S × E × I`

| 因子 | 取值 | 判据 |
|---|---|---|
| S 来源 | 1.0 / 0.8 / 0.4 | 条目页 / 库主页 / 无 URL |
| E 证据 | 1.0 / 0.6 / 0.4 | 有可回查引文 / 只有摘要 / 无 |
| I 推断 | 1.0 / 0.85 / 0.70 | 无推断 / 有「待核」类字样 / 存疑 |

四舍五入到 0.05，上限 0.95。

### 四条线

| 档 | 条件 | 动作 |
|---|---|---|
| 免审 | 节点 ≥0.70，边 ≥0.85 | 不进人工队列，抽检 10% |
| 待审 | ≥0.50 | 进队列 |
| 高风险 | ≥0.35 | 进队列，排前面 |
| 删除 | <0.35 且非存疑，或连 URL 都没有 | 删 |

### 主题的两个维度（别混）

| 字段 | 含义 | 用途 |
|---|---|---|
| `image_tier` | **图片丰富度**：A 最可能有实物图，C 最少 | 决定配图投入 |
| `text_ready` | 维基文库上**有没有干净、不歧义的原文页** | **决定先做哪个主题** |

做事的先后顺序按 `text_ready` 排，不按 A/B/C。实测里 B 级的儋州覆盖率 100%，
比 A 级的岳阳（78%）还高——能不能自动补引文，取决于页面干不干净，不取决于等级。

### 图片 `access` 六档

`file` 本地有图 / `link` 外链可开 / `login` 需登录 /
`unreachable` 网络不可达 / `none_rank` 等级低未配 / `none_obj` 无实物

---

## 目录

```
culture-graph-tools/
├── run.py                 统一入口
├── cg/
│   ├── core.py            枚举、读写、HTTP（标准库）、校验
│   ├── score.py           P1
│   ├── quotes.py          补引文
│   ├── fetch.py           P2
│   ├── build.py           P3
│   └── report.py          报告
├── data/
│   ├── data.json          当前数据（3 主题 / 70 节点 / 68 边）
│   ├── media.json         图片清单
│   ├── topics-400.json    400 主题名录
│   └── fetch-targets.json 抓取目标（要人工填 URL）
└── out/                   所有产物
```

---

## `quotes` 的工作原理

1. **定位页面**：优先用边上的 `source_url`；否则按「创作/记载」取源节点、「临摹/收藏/题跋」取目标节点，
   要求该节点是 `文献` 或 `书法作品`（只有这两类有原文）。
2. **取正文**：维基文库 `action=parse&redirects=1`。
3. **去样板**：删版权声明、分类、导航，以及**裁判文书**这类现代文本（有黑名单）。
4. **切句**：按 `。！？；\n` 切，只留 6–120 字，按原顺序给前 6 条。
5. **人工挑**：人看一眼，`--pick N` 写回。**程序不自动入库。**

### 已知限制

- **繁简不匹配**：`记承天寺夜游` 找不到 `記承天寺夜遊`。用 `--page 記承天寺夜遊` 手工指定。
- **只有维基文库**：搜韵、ctext 没接；书法/绘画的著录在馆藏页上，得靠 `fetch`。
- **`fetch` 不猜 URL**：珍宝馆没有公开搜索接口，`fetch-targets.json` 的 URL 必须人工填。
- **人物—人物 交游** 直接跳过：维基文库上没有一句话能直接支撑这种关系。

---

## 加一个不在 400 名录里的主题

名录只是清单，**程序不要求主题在里面**。三步：

```bash
# 1. 写一个片段文件（跟 data/黄鹤楼.json 一样：topics + nodes + edges）
#    节点 id 用 n2xxx 起，别和现有撞
# 2. 校验 + 补引文
python run.py check  --data data/黄鹤楼.json
python run.py quotes --data data/黄鹤楼.json --pick 1 --apply
# 3. 合进总库
python run.py build  --inputs data/data-tiers.json data/黄鹤楼.json --out out/data.json
```

`build` 会查 id 冲突、重复边、悬空边，通过才写出。**主题名不需要先登记**。

## 批量续跑（batch）

`ash
python run.py batch --data data/data.json                 # 跑全部未完成的主题
python run.py batch --data data/data.json --topics 兰亭,黄州
python run.py batch --data data/data.json --retry-failed  # 只重试失败的
`

每跑完一个主题就写一次 out/progress.json，中途断了重跑会跳过已完成的。
状态：done 补上了 / skipped 没得补 / ailed 一条没补上 / error 抛异常。

## 限速与熔断

| 站点 | 最小间隔 |
|---|---|
| 搜韵 sou-yun.cn | **4 秒** |
| 维基文库 | 0.8 秒 |
| Commons / Wikipedia | 1.5 秒 |

遇到 429：间隔翻倍、等 8/16 秒重试；**连续 2 次 429 就熔断 30 分钟**，
该域名本轮直接跳过（秒失败），不影响其他站点。

所以搜韵被封时，程序会立刻改用维基文库，而不是卡住整批。

## 离线自测

```bash
python run.py selftest
```

不联网，检查：搜韵正文切分、切句过滤、归一化去夹注、质量闸门、数据校验。
**改完代码先跑这个**，比重新抓一遍快得多。


## 繁简与跨主题一致性

**繁简**：维基文库标题走 converttitles，简体的「记承天寺夜游」会先转成「記承天寺夜遊」再取页。
page_text(title, variant="zh-hans") 还能把整页转成简体，用于比对简体引文。

**跨主题一致性**：

`ash
python run.py consistency --data data.json          # 只检查
python run.py consistency --data data.json --apply  # 用最全的那条补空字段
`

同一个人在多个主题里各有一条节点是**允许的**（主题是切片），
但朝代不一致是真矛盾，程序只报告不硬改；空字段会用最全的那条补齐。

## 引文回查（verify）

引文有四种错法，机器能验前三种：

| 错法 | 判据 | 处理 |
|---|---|---|
| 夹注污染 | quote 里有 `一作「…」` | 剥掉后重比，写回干净版本 |
| 出处不具体 | `source_url` 只有库主页 | 标 `no_deep_link`，去补深链接 |
| 页面错 | 消歧义页 / 分类页 / 标题不符 | 拒收，标 `wrong_page` |
| 复述行当原文 | 命中 `又稱/現藏/作者：` | 建议改 `quote_type=著录` |
| 真但不支撑关系 | 机器只做弱检查 | 进 `weak_support` 队列，人工判 |

验证结果放 `out/verify.json`，**不改 `data.json` 的字段**。
`--apply` 才会把清洗后的引文写回。

### id 位数

节点 `n00001`、边 `e00001`，**5 位**。4 位最多到 9999，400 个主题 × 48 节点会溢出。
校验器仍接受 4 位旧 id 并给警告，方便过渡。

## 审核状态流转

| 数据里的 status | 界面文案 | 线型 |
|---|---|---|
| `待核对` | ⚠️ 未审核 | 虚线 |
| `已核对` | ✓ 已审核 | 实线 |
| `存疑` | ⚠️ 存疑 | 点线 |

审核结果写在 `review.json`（里面能放 reviewer 和时间，`data.json` 放不下）：

```json
{"e1101": {"state":"已核对","reviewer":"张三","at":"2026-10-20 15:12","note":"核对无误"}}
```

复核时还能**改关系**、**补一句依据**：

```json
{"e1101": {"state":"已核对","relation":"题跋","evidence_note":"此句为题跋语，非创作"}}
```

改关系会先查重：如果 `(起点,终点,新关系)` 已经存在，就跳过并提示，不会造出重复边。

```bash
python run.py review --data data.json --review review.json --out data-reviewed.json
```

> **坑**：全量 `import_data.py` 会把「已核对」降级为「待核对」。
> 必须走增量导入，或导入后用 `review.json` 重新套一遍。

## 种子 → 数据（seed）

种子只写名字和关系，不写 id / URL / 引文：

```json
{"topic":"徽州","aliases":["新安"],
 "nodes":[{"name":"徽州","type":"地点","dynasty":"不详","hint":"今歙县"}],
 "edges":[{"from":"渐江","relation":"创作","to":"新安画派","hint":"画派代表"}]}
```

```bash
python run.py seed --seed data/seed-huizhou.json --out out/徽州.json --existing data/data-tiers.json
```

`seed` 自动分配 `n2xxx` / `e2xxx`，再跑 `quotes` 补引文、`build --incremental` 合并。

## 交接注意

1. **不要改 `data.json` 的字段名**，前端和导入脚本按这个读。
2. **`--apply` 会直接改 `data/data.json`**，改之前先复制一份。
3. **抓取遵守 1 请求/秒**（`core.SLEEP`），别调小。
4. **程序不编数据**：找不到页面、找不到句子，就明说「无页面 / 无匹配」，不硬凑。
5. 审核队列在 `out/review-queue.md`，按「删除 → 高风险 → 待审」排序，越靠前越该先看。
