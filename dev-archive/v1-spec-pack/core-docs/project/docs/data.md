# 数据文档（docs/data.md）

> **v1 历史存档（2026-10-19）**：v2 数据已统一为 141 条（72 节点 + 69 边），见 `课题8-v2/data/data-3topics.v2.json`。
> 新开发以 `课题8-v2/docs/01-数据契约-v2.md` 为准；本文件的来源/核对流程仍可参考。

> 课题 8　文化主题关联地图　·　目标等级：**挑战层（优秀线）**　·　版本 v1.0（2026-10-17）
> 负责人：数据组（抓数据 1 人 + 写文档 1 人）　·　消费者：Codex、后端、前端、测试
> 上游依据：《总体布局 Prompt》《课程要求》2.1 节、`backend.md` 第 3/8/13 章、`INTERFACE_CONTRACT.md` 第 1 章
> **本文件只管数据内容。字段名、枚举值以 `backend.md` 第 8、13 章为准，本文件不改契约。**

## 1. 这份文档给谁看、怎么用

这份文档回答三件事：数据从哪来、每条长什么样、怎么证明它没写错。读完应该能独立往 `data.json` 里加一条节点或边，并说清它的来源和核对状态。

| 读者 | 重点看 | 用来做什么 |
|---|---|---|
| 数据组（2 人） | 第 2、4、5、6、7 章 | 按配额抓取、清洗、核对、登记 |
| 后端（1 人） | 第 3、4、9 章 | `import_data.py` 的校验规则与本文件对齐 |
| 前端（1 人） | 第 3、4 章 | 知道哪些字段能显示、为什么有的边是虚线 |
| 测试（1 人） | 第 9、10 章 | 跑校验脚本、抽检来源可复现 |
| Codex 操作员 | 全文 | 生成 `data.json`、`import_data.py`、`auto_fetch.py` |

**三条铁律（违反就要返工）**

1. 字段名照第 4 章抄，一个字母都不改。包括 `source_url` / `source_title`，**没有** `source` 这个出处字段。
2. 没逐条查过原文，只能写 `待核对`；学界有争议，写 `存疑` 并在 `note` 写清争议点。
3. 查不到出处的数据，删掉或降级，**不许编**。编一条，整个"数据真实性"维度就没了。

**日常怎么用**：读第 4 章字段规则 → 照第 3 章格式写 → 跑第 9 章脚本 → 过了再 `import_data.py --dry-run` → 每周按第 7 章配额结账。

## 2. 数据从哪里来

### 2.1 四个主来源
| 来源 | 能拿到什么 | 许可证 / 条款注意 | 用什么方式取 |
|---|---|---|---|
| **维基文库** `https://zh.wikisource.org` | 公有领域古籍全文（《晋书》《全唐文》等）、可检索条目页 | 文本多为公有领域，部分页面 CC BY-SA；转载标来源和链接 | MediaWiki API：`list=search` 搜条目 → `prop=extracts&explaintext=1` 取正文；带 UA、每次 `sleep(1)`、`limit ≤ 20` |
| **ctext** `https://ctext.org` | 古籍全文检索、段落定位、异文对照 | 非商业使用；API 需申请 key；不许整库镜像 | 人工检索，只复制 1–3 句进 `quote`，不整章转录 |
| **中华珍宝馆** `https://g2.ltfc.net` | 66 万张书画 / 碑帖高清图、作品名与作者元数据 | 图像版权归各收藏机构，条款限制批量下载与转载 | 人工检索、抄元数据；**不批量下载**，截图只用于课堂演示 |
| **故宫数字文物库** `https://digicol.dpm.org.cn` | 高精度文物图像、名称 / 年代 / 尺寸 / 藏品号 | 故宫版权；教学演示可用，商用需授权 | 人工检索，把藏品号写进 `locator` |

### 2.2 课程文件里其余可用站点（辅助核对，不当主来源）
| 站点 | 用途 | 注意 |
|---|---|---|
| 识典古籍 `https://www.shidianguji.com`、书格 `https://new.shuge.org` | OCR 检索定位句子；公有领域古籍 PDF 看原刻版面 | 结果要与影印本或维基文库对一遍；不搬运 PDF |
| 中华古籍资源库 `https://guji.nlc.cn`、全球汉籍影像 `https://guji.wenxianxue.cn` | 善本扫描件、汉籍影像 | 需注册、限阅览；只查不批量下 |
| 搜韵 `https://sou-yun.cn`、字统 / 汉典 `https://zi.tools`、`https://www.zdic.net` | 诗文典故与作者小传；字形、异体字 | 诗文小传不作史料终证；用字核对为主 |
| 维基共享资源 `https://commons.wikimedia.org` | 可复用图像与元数据 | **每张图单独看许可证**，PD 与 CC BY-SA 分开标 |

### 2.3 使用纪律（课程原文要求）
- **商用受限素材仅用于教学演示。** 具体做法：图片不进公开仓库、不上传公网、PPT 与答辩页标"来源：XXX，教学演示用"；课程结束后删本地大图。
- 文本只存必要片段（1–3 句）；`data.json` 只存 URL 和元数据，**不存图片二进制**。
- 遵守站点条款与 `robots.txt`；同站点请求不超过 1 次/秒；不绕过登录、付费、水印。
- 引用格式统一：`source_title` 写书名卷次，`locator` 写卷 / 页 / 行 / 图版，`source_url` 写地址。三者缺一，最高只能 `待核对`。
- 不做：批量镜像、编造 URL 和页码、把百度百科当唯一依据、抓隐私数据、把"据说"写进 `quote`。

## 3. `data.json` 的完整结构

### 3.1 四层，没有第五层
| 层 | 类型 | 条数 | 作用 | 谁生成 |
|---|---|---|---|---|
| `topics` | 数组 | ≥1 | 主题与别名，`/api/graph?topic=` 靠它筛 | 数据组 |
| `nodes` | 数组 | ≥10 | 图上的点，六种 `type` | 数据组 |
| `edges` | 数组 | ≥10 | 图上的线，六种 `relation` | 数据组 |
| `evidence_list` | 数组，挂在**每条边**里 | 0 到多条 | "点连线看依据"的内容 | 数据组 |

不要加 `categories`、`links`、`symbolSize` 这类给 ECharts 用的字段。数据文件保持中立，转换是前端的事。

### 3.2 最小可运行示例（照抄即可）
```json
{
  "topics": [
    {"name": "兰亭", "aliases": ["兰亭序", "兰亭集序"], "summary": "永和九年兰亭雅集及其后世书法谱系"}
  ],
  "nodes": [
    {"id": "n0001", "topic": "兰亭", "name": "王羲之", "type": "人物", "dynasty": "东晋",
     "source_url": "https://zh.wikisource.org", "source_title": "《晋书》卷八十·王羲之传",
     "status": "待核对", "confidence": 0.9, "note": "生卒年有 303–361、321–379 两说，不要写死"},
    {"id": "n0002", "topic": "兰亭", "name": "兰亭集序", "type": "书法作品", "dynasty": "东晋",
     "source_url": "https://zh.wikisource.org", "source_title": "《晋书》卷八十·王羲之传",
     "status": "待核对", "confidence": 0.9, "note": "行书；通行说法 28 行 324 字；真迹不存"},
    {"id": "n0003", "topic": "兰亭", "name": "兰亭雅集", "type": "事件", "dynasty": "东晋",
     "source_url": "https://zh.wikisource.org", "source_title": "《兰亭集序》首段",
     "status": "待核对", "confidence": 0.85, "note": "永和九年三月三日，会稽山阴"},
    {"id": "n0004", "topic": "兰亭", "name": "冯承素摹本（神龙本）", "type": "临本", "dynasty": "唐",
     "source_url": "https://digicol.dpm.org.cn", "source_title": "故宫博物院数字文物库（检索“兰亭”）",
     "status": "存疑", "confidence": 0.6, "note": "传为冯承素摹；摹者归属有异说，卷首有“神龙”半印"}
  ],
  "edges": [
    {"id": "e0001", "topic": "兰亭", "source": "n0001", "target": "n0002", "relation": "创作",
     "evidence": "王羲之撰并书《兰亭集序》，事见《晋书》卷八十本传",
     "source_url": "https://zh.wikisource.org", "status": "待核对", "confidence": 0.9},
    {"id": "e0002", "topic": "兰亭", "source": "n0004", "target": "n0002", "relation": "临摹",
     "evidence": "传为冯承素摹，卷首钤“神龙”半印，世称神龙本",
     "source_url": "https://digicol.dpm.org.cn", "status": "存疑", "confidence": 0.6},
    {"id": "e0003", "topic": "兰亭", "source": "n0002", "target": "n0003", "relation": "记载",
     "evidence": "序文自述雅集时间与地点", "source_url": "https://zh.wikisource.org",
     "status": "待核对", "confidence": 0.95, "evidence_list": [
       {"quote": "永和九年，岁在癸丑，暮春之初，会于会稽山阴之兰亭，修禊事也。",
        "source_title": "《兰亭集序》", "source_url": "https://zh.wikisource.org",
        "locator": "首段", "quote_type": "原文"}]}
  ]
}
```

### 3.3 导入与自检
```powershell
python check_data.py data.json                   # 先跑第 9 章的格式检查
python import_data.py --file data.json --dry-run # 后端再校验一遍，只报错不写库
python import_data.py --file data.json           # 真导入（单事务，一条错整批回滚）
```
**为什么示例里一个 `已核对` 都没有**：写文档的人没有逐条查过原书。数据组核完一条，才改一条。这不是偷懒，是这条规则的起点（见第 5、8 章）。

## 4. 字段规则表

### 4.1 `nodes`（节点）
| 字段 | 类型 | 必填 | 取值 / 格式 | 校验规则（对齐后端 CHECK） |
|---|---|---|---|---|
| `id` | string | 是 | `n0001`：`n` + 4 位数字 | 正则 `^n\d{4}$`，全局唯一 |
| `topic` | string | 是 | 主题名，必须出现在 `topics[].name` | 查不到主题则整批不导入 |
| `name` | string | 是 | 图上显示的名字 | 非空；同主题 + 同名 + 同类型唯一 |
| `type` | string | 是 | 文献 / 书法作品 / 临本 / 人物 / 地点 / 事件 | 六选一，只此六个 |
| `dynasty` | string | 否 | 东晋 / 唐 / 北宋 / 南宋 / 元 / 明 / 清 / 今 / 不详 | 可空，但**别写"古代"** |
| `source_url` | string | 强烈建议 | `https://` 开头的库主页或条目页 | 不许编；域名只能来自第 2 章清单 |
| `source_title` | string | 强烈建议 | 书名 + 卷次，如"《晋书》卷八十·王羲之传" | 非空才像一条真数据 |
| `status` | string | 是 | 已核对 / 待核对 / 存疑 | 三选一；`已核对` 要过第 8 章测试 |
| `confidence` | number | 否 | 0 ~ 1，默认 0.5 | 越界报错 |
| `note` | string | 否 | 备注、争议点、字数行数 | 写争议点，不写"很好很厉害" |

### 4.2 `edges`（边）
| 字段 | 类型 | 必填 | 取值 / 格式 | 校验规则 |
|---|---|---|---|---|
| `id` | string | 是 | `e0001` | 正则 `^e\d{4}$`，全局唯一 |
| `topic` | string | 是 | 同节点 | 必须已定义 |
| `source` | string | 是 | **起点节点 id**，如 `n0001` | 必须在 `nodes[].id` 里；**不是出处 URL** |
| `target` | string | 是 | 终点节点 id | 同上，且 `source != target` |
| `relation` | string | 是 | 创作 / 临摹 / 记载 / 交游 / 收藏 / 题跋 | 六选一 |
| `evidence` | string | 否 | 一句话摘要，可以是自己的话 | 是**摘要**不是引文，引文放 `evidence_list` |
| `source_url` | string | 否 | 该关系的主要出处地址 | 不许编 |
| `status` | string | 是 | 已核对 / 待核对 / 存疑 | `已核对` 时 `evidence` 或 `evidence_list` 至少一个非空 |
| `confidence` | number | 否 | 0 ~ 1 | 越界报错 |
| `evidence_list` | array | 否 | 见 4.3 | 可空，`已核对` 时不能空 |

### 4.3 `evidence_list` 的每一项
| 字段 | 类型 | 必填 | 取值 / 规则 |
|---|---|---|---|
| `quote` | string | 是 | 原文片段，非空。不许用"……"占位，不许把自己写的推断放这里 |
| `source_title` | string | 建议 | 书名卷次 / 藏品库名 |
| `source_url` | string | 建议 | 库主页或条目页 |
| `locator` | string | 建议 | 卷次 / 页码 / 行号 / 图版号 / 藏品号 |
| `quote_type` | string | 是 | 原文 / 著录 / 图版 / 推断；四选一 |

`quote_type` 怎么判断：**原文** = 书里就这么写；**著录** = 后人书目、书画目录里的记录；**图版** = 从图像上看到的东西；**推断** = 我们自己推的。拿不准就写 `推断`，这是诚实的写法，不是减分项。

### 4.4 边的方向约定与易错处
`source` 是做动作的一方，`target` 是承受动作的一方：`王羲之 --创作--> 兰亭集序`、`冯承素摹本 --临摹--> 兰亭集序`。前端画无向图，但文件必须有方向，否则没法生成"谁对谁做了什么"，也没法校验 `source != target`。

| 错误写法 | 正确写法 | 后果 |
|---|---|---|
| 节点里写 `"source": "《晋书》"` | `source_url` + `source_title` | 字段不存在，整条被丢 |
| 边的 `source` 填成书名 | 填节点 id，如 `n0001` | 悬空边，图上报错 |
| `"type": "书法"` / `"relation": "流传"` | `书法作品` / 在六个关系里选一个 | CHECK 拒绝 |
| `"status": "已核实"`；`"quote_type": "图片"` | `已核对`；`图版` | 枚举外，拒绝 |
| `n1` / `N0001` / 一条边塞两个关系 | `n0001` / 拆成两条边 | 格式错、关系说不清 |

## 5. 核对流程：抓取 → 清洗 → 标来源 → 标状态 → 入库

### 5.1 五步各做什么
| 步 | 谁做 | 做什么 | 落在哪个字段 | 产出 |
|---|---|---|---|---|
| ① 抓取 | 抓数据的人 | 维基文库 API 检索关键词（`limit ≤ 20`、带 UA、`sleep(1)`）；或在 ctext / 故宫库人工检索后复制短段 | `fetch_candidates.raw_text`、`keyword`、`source_url`、`page_title` | 一批 `待校核` 候选 |
| ② 清洗 | 抓数据的人 + 数据组 1 人 | 删 `{{模板}}`、`<ref>`、`[[File:]]`、`==标题==`、脚注 `[1]`；按 `。！？` 切成 60–300 字，不足 40 字丢弃 | `fetch_candidates.cleaned_text`（与 `raw_text` 都留，答辩要对比） | 干净、可引用的段落 |
| ③ 标来源 | 数据组 | 补 `source_url`、`source_title`、`locator`；确认域名在第 2 章清单里 | `fetch_candidates.source_url`；入库后同步到 `nodes` / `edges` / `evidence` | 每条都能指回一本书、一页图 |
| ④ 标状态 | 核对人（**不能是抓取人**） | 逐条打开来源查原文。查到 → `待核对`，第二人复核后 → `已核对`；查不到或有争议 → `存疑`，`note` 写争议点 | `fetch_candidates.status`（待校核/已入库/已丢弃）+ `reviewer`；`nodes.status` / `edges.status` | 有真名、有日期的核对记录 |
| ⑤ 入库 | 数据组 + 后端 | 先 `--dry-run` 再导入；候选 accept 时建边 + 证据，状态一律 `待核对` | `nodes` / `edges` / `evidence`；候选置 `已入库` | 图上看得见、点得开依据 |

**关键三条**：抓到的东西**只进候选池，不直接进边**；`raw_text` 与 `cleaned_text` **都留**，删了就没法证明清洗真做了；丢弃候选也要写 `review_note`，"为什么不要"同样是质量证据。

### 5.2 状态流转
| 对象 | 从 | 到 | 谁能改 | 条件 |
|---|---|---|---|---|
| `fetch_candidates.status` | 待校核 | 已入库 / 已丢弃 | `reviewer` | accept 建边 + 证据；reject 必填 `review_note` |
| `nodes` / `edges` `.status` | 待核对 | 已核对 | 核对人 | 该边 `evidence` ≥ 1 条，且过了第 8 章 3 分钟测试 |
| `nodes` / `edges` `.status` | 待核对 | 存疑 | 核对人 | 来源查不到、或学界有争议；`note` 写争议点 |
| `nodes` / `edges` `.status` | 已核对 | 待核对 | 系统（自动） | 采纳纠错后强制降级，改过就要重核 |
| `corrections.status` | 待处理 | 已采纳 / 已驳回 | `reviewer` | 采纳时同事务改字段并降级；已处理的不许再审 |

**签字规则**：谁抓的不许自己标 `已核对`；`reviewer` 写真名，不写"组员""admin"。一人又抓又核时，`note` 写"自查"，且这条最高只能 `待核对`。

## 6. 示例数据：兰亭（18 个节点 + 14 条边）

> **以下全部是候选清单，没有一条核过原书。须逐条核对原文后方可改为 `已核对`；有争议的只能留在 `存疑`。**
> 出处列的完整地址见第 2 章。写进 `data.json` 时用 `https://zh.wikisource.org` 这样的**库主页**，不要编造条目深链接；具体页面地址由数据组检索后回填。

### 6.1 节点（列：id / 主题 / 名称 / 类型 / 朝代 / 出处 / 状态 / 说明）
| id | 主题 | 名称 | 类型 | 朝代 | 出处 | 状态 | 说明 |
|---|---|---|---|---|---|---|---|
| n0001 | 兰亭 | 王羲之 | 人物 | 东晋 | 维基文库《晋书》卷八十 | 待核对 | 生卒年有 303–361、321–379 两说 |
| n0002 | 兰亭 | 兰亭集序 | 书法作品 | 东晋 | 维基文库《晋书》卷八十 | 待核对 | 行书；通行说法 28 行 324 字；真迹不存 |
| n0003 | 兰亭 | 兰亭雅集 | 事件 | 东晋 | 维基文库《兰亭集序》 | 待核对 | 永和九年三月三日，会稽山阴 |
| n0004 | 兰亭 | 冯承素摹本（神龙本） | 临本 | 唐 | 故宫数字文物库 | 存疑 | "冯承素摹"是传统归属，摹者有异说 |
| n0005 | 兰亭 | 定武本 | 临本 | 北宋 | 中华珍宝馆 | 存疑 | 定武军刻石拓本；传欧阳询临摹上石，原石已佚 |
| n0006 | 兰亭 | 虞世南临本 | 临本 | 唐 | 中华珍宝馆 | 存疑 | "虞世南临"为传称，归属待考 |
| n0007 | 兰亭 | 褚遂良临本 | 临本 | 唐 | 中华珍宝馆 | 存疑 | "褚遂良临"为传称，与兰亭八柱第二柱相关 |
| n0008 | 兰亭 | 兰亭八柱 | 事件 | 清 | 故宫数字文物库 | 待核对 | 乾隆朝摹刻八种兰亭于石柱；整体作一个事件节点 |
| n0009 | 兰亭 | 绍兴兰亭 | 地点 | 不详 | 维基文库 | 存疑 | 现存为后世重建的纪念地，是否东晋原址有争议 |
| n0010 | 兰亭 | 唐太宗 | 人物 | 唐 | 维基文库《旧唐书》 | 待核对 | 曾搜求王羲之书迹 |
| n0011 | 兰亭 | 昭陵 | 地点 | 唐 | 维基文库 | 待核对 | 真迹是否随葬，未获考古证实 |
| n0012 | 兰亭 | 萧翼 | 人物 | 唐 | 维基文库《兰亭记》 | 存疑 | 事迹主要见于唐人记载，带传奇色彩 |
| n0013 | 兰亭 | 辩才 | 人物 | 唐 | 维基文库《兰亭记》 | 存疑 | 同上；藏真迹之说待考 |
| n0014 | 兰亭 | 晋书·卷八十 | 文献 | 唐 | 维基文库 | 待核对 | 王羲之传，载《兰亭集序》全文 |
| n0015 | 兰亭 | 兰亭记（何延之） | 文献 | 唐 | 维基文库 | 待核对 | "萧翼赚兰亭"故事的主要来源 |
| n0016 | 兰亭 | 兰亭考（桑世昌） | 文献 | 南宋 | ctext / 维基文库 | 待核对 | 宋代兰亭著录汇编，查版本流传用 |
| n0017 | 兰亭 | 萧翼赚兰亭 | 事件 | 唐 | 维基文库《兰亭记》 | 存疑 | 故事性记载，不宜当信史 |
| n0018 | 兰亭 | 赵孟頫 | 人物 | 元 | 维基文库 | 待核对 | 有"兰亭十三跋"，所跋为定武系统拓本 |

### 6.2 边（列：id / 主题 / 起点 / 关系 / 终点 / 出处 / 状态 / 说明）
| id | 主题 | 起点 source | 关系 | 终点 target | 出处 | 状态 | 说明 |
|---|---|---|---|---|---|---|---|
| e0001 | 兰亭 | n0001 王羲之 | 创作 | n0002 兰亭集序 | 维基文库《晋书》卷八十 | 待核对 | 撰并书，事见本传 |
| e0002 | 兰亭 | n0014 晋书·卷八十 | 记载 | n0002 兰亭集序 | 维基文库 | 待核对 | 正史收录序文 |
| e0003 | 兰亭 | n0002 兰亭集序 | 记载 | n0003 兰亭雅集 | 维基文库《兰亭集序》 | 待核对 | 序文自述时间地点，可直接引首段 |
| e0004 | 兰亭 | n0004 神龙本 | 临摹 | n0002 兰亭集序 | 故宫数字文物库 | 存疑 | 摹者归属有异说 |
| e0005 | 兰亭 | n0005 定武本 | 临摹 | n0002 兰亭集序 | 中华珍宝馆 | 存疑 | 刻石拓本，非直接临写，关系暂归"临摹" |
| e0006 | 兰亭 | n0006 虞世南临本 | 临摹 | n0002 兰亭集序 | 中华珍宝馆 | 存疑 | 传称虞临 |
| e0007 | 兰亭 | n0007 褚遂良临本 | 临摹 | n0002 兰亭集序 | 中华珍宝馆 | 存疑 | 传称褚临 |
| e0008 | 兰亭 | n0008 兰亭八柱 | 临摹 | n0002 兰亭集序 | 故宫数字文物库 | 待核对 | 集合性事件整体连到序；每柱另立节点时再拆 |
| e0009 | 兰亭 | n0010 唐太宗 | 收藏 | n0002 兰亭集序 | 维基文库 | 存疑 | 搜求归内府之说，真迹下落不明 |
| e0010 | 兰亭 | n0013 辩才 | 收藏 | n0002 兰亭集序 | 维基文库《兰亭记》 | 存疑 | 藏真迹说，出自唐人记载 |
| e0011 | 兰亭 | n0012 萧翼 | 交游 | n0013 辩才 | 维基文库《兰亭记》 | 存疑 | 接近辩才以取帖，故事性质 |
| e0012 | 兰亭 | n0015 兰亭记 | 记载 | n0017 萧翼赚兰亭 | 维基文库 | 存疑 | 该故事的主要文本来源 |
| e0013 | 兰亭 | n0018 赵孟頫 | 题跋 | n0005 定武本 | 维基文库 | 待核对 | 兰亭十三跋，所跋为定武系统"独孤本" |
| e0014 | 兰亭 | n0016 兰亭考 | 记载 | n0005 定武本 | ctext | 待核对 | 宋人著录定武本流传 |

**两个地点节点为什么没连边**：`绍兴兰亭`、`昭陵` 与现有六种 `relation` 对不上——没有"发生于 / 位于 / 葬于"。**不硬凑**，先登记，等第 11 章提案 A；脚本会把它们报成"孤立节点"警告，提醒我们别忘。

### 6.3 这张表里我不确定的地方（如实列出）
| 条目 | 争议点 | 现在怎么写 | 什么条件才能升级 |
|---|---|---|---|
| 王羲之生卒年 | 303–361 与 321–379 两说 | `待核对`，`note` 写两说 | 只写"东晋"，不写具体年 |
| 神龙本摹者 | "冯承素摹"是传统归属，有异说 | `存疑` | 找到故宫藏品说明或权威著录原文 |
| 定武本与欧阳询 | "欧阳询临摹上石"是传称，原石早佚 | `存疑` | 找到宋人著录原文再谈 |
| 虞世南 / 褚遂良临本 | 传称，归属有争议 | `存疑` | 不确定就永远留 `存疑` |
| 萧翼赚兰亭 | 出自何延之《兰亭记》，传奇色彩浓 | 事件与相关边全部 `存疑` | 有独立史料互证 |
| 昭陵随葬 | 唐人记载真迹随葬，昭陵未发掘 | `存疑` + `quote_type` 用 `著录`/`推断` | **不能**因为有记载就写"已证实" |
| 绍兴兰亭原址 | 现存为后世重建，是否东晋原址有争议 | `存疑` | 找到考古或方志论证 |

## 7. 规模目标与配额分解

目标 **141 条**（节点 85 + 边 56），已核对 ≥ **86 条（61%）**，待核对 35 条（25%），存疑 20 条（14%）。考核口径写死：`records = nodes + edges`，`verified_ratio = 已核对 / records`，挑战层要求 `records > 100` 且 `verified_ratio > 0.60`。

### 7.1 主题 × 类型 的节点配额
| 主题 | 文献 | 书法作品 | 临本 | 人物 | 地点 | 事件 | 节点小计 |
|---|---|---|---|---|---|---|---|
| 兰亭（主） | 8 | 6 | 12 | 10 | 4 | 8 | 48 |
| 赤壁（备） | 5 | 5 | 0 | 6 | 3 | 3 | 22 |
| 西园雅集（备） | 3 | 3 | 0 | 5 | 2 | 2 | 15 |
| **合计** | 16 | 14 | 12 | 21 | 9 | 13 | **85** |

"临本"只给兰亭，因为只有《兰亭序》有庞大的临摹谱系；另外两个主题硬凑"临本"会造假。边按关系分：创作 14、临摹 13、记载 12、交游 7、收藏 6、题跋 4，合计 56。

### 7.2 从 20 条做到 141 条：四周推进
| 阶段 | 时间 | 做什么 | 累计记录 | 谁 |
|---|---|---|---|---|
| 骨架 | 第 1 周 | 只做兰亭主干：12 节点 + 8 边，全部 `待核对` | 20 | 数据组 2 人 |
| 铺开 | 第 2 周 | 兰亭补到 48 节点 + 40 边；抓候选 ≥ 40 条进池 | 88 | 抓数据 1 人 + 数据组 |
| 扩题 | 第 3 周 | 加"赤壁"（22 + 9）；核对率推到 50% | 119 | 全员 |
| 收口 | 答辩前 3 天 | 加"西园雅集"（15 + 7）；已核对 ≥ 86；存疑 ≥ 20；跑脚本 | 141 | 数据组 + 测试 |

每周固定动作：抓 40 条候选 → 采纳 15–20 → 核对 15–20 → 更新 `fetch_candidates` 台账。台账不涨，说明这周没干活。

### 7.3 为什么必须留 20 条 `存疑`

真实数据本来就不确定：临本归属、昭陵随葬、萧翼故事，学界本来没定论，全写"已核对"就是撒谎。全绿也反而说明没核——120 条跨唐宋元明清的数据，两个大一学生两周全核完，评审第一个问题就会问"你怎么核的"。而且前端要用它：存疑的边画点线、标"依据脆弱"，是答辩里最能讲的一处设计；全是实线，这个功能就没素材。

### 7.4 `MIN_SCORE` 阈值实测（这张表必须由数据组填）

`backend.md` 6.1 要求把 BM25 阈值的实测值写回本文件。现在 `0.30` 是预算值，不是实测值：

| 阈值 | 命中候选数 | 人工判为相关 | 精确率 | 结论 |
|---|---|---|---|---|
| 0.20 | 待填 | 待填 | 待填 | 待填 |
| **0.30（暂用）** | 待填 | 待填 | 待填 | 暂用 |
| 0.40 | 待填 | 待填 | 待填 | 待填 |

跑满 50 条候选后填这张表，再定 `config.py` 的 `MIN_SCORE`。答辩被问"阈值怎么来的"，翻这一页。

## 8. 质量纪律

### 8.1 三条红线
| 红线 | 具体表现 | 后果 | 发现后怎么办 |
|---|---|---|---|
| **不许编来源** | URL 是猜的、页码是编的、书名对不上 | 一条假数据毁掉整个"真实性"维度 | 立刻降 `存疑` 或删除，在 `corrections` 留记录 |
| **不许把推断写成原文** | 自己的判断塞进 `quote`，标成 `原文` | 等于伪造史料 | 改成 `quote_type: 推断`，`note` 写"我们的推断" |
| **不许删掉存疑记录** | 为了核对率好看把存疑删了 | 数据分布造假，规模也变小 | 存疑只能降级或补证据，**不许物理删除** |

数据库也没有删除接口：纠错只能"采纳 / 驳回"，边和节点只增不删。这是设计，不是漏洞。

### 8.2 一条数据的"可复现"标准
**3 分钟测试**：找没参与这条数据的人，只给他 `source_url` + `source_title` + `locator` + `quote`，让他在浏览器里 3 分钟内找到同一句话。找到 → 可签 `已核对`；找不到 → 退回 `待核对`，原因写进 `review_note`。

| `source_url` 级别 | 长什么样 | 最高状态 |
|---|---|---|
| A 级 | 点开就是那一页 / 那一卷 / 那个藏品 | `已核对` |
| B 级 | 库主页或检索结果页（本期多数是这种） | 只能 `待核对` |
| C 级 | 没有 URL，只有"据说" | 不许入库 |

图片类素材只在课堂演示用（见 2.3）；`data.json` 只放 URL，不放图片；`git` 里不许出现大图、PDF、`.db`。

## 9. 怎么检查数据格式对不对

### 9.1 校验脚本（存成 `backend/check_data.py`，只用标准库）
```python
# -*- coding: utf-8 -*-
# data.json 格式自检：python check_data.py data.json
import json, re, sys

TYPES = {"文献","书法作品","临本","人物","地点","事件"}
RELS = {"创作","临摹","记载","交游","收藏","题跋"}
STATUS = {"已核对","待核对","存疑"}
QTYPES = {"原文","著录","图版","推断"}
NODE_KEYS = {"id","topic","name","type","dynasty","source_url","source_title","status","confidence","note"}
EDGE_KEYS = {"id","topic","source","target","relation","evidence","source_url","status","confidence","evidence_list"}
EV_KEYS = {"quote","source_title","source_url","locator","quote_type"}
errors, warns = [], []
def bad(t, i, m):  errors.append(f"[{t} {i}] {m}")
def warn(t, i, m): warns.append(f"[{t} {i}] {m}")

def check(path):
    try:
        d = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        print("找不到文件:", path); return 1
    except json.JSONDecodeError as e:
        print(f"JSON 语法错误：第 {e.lineno} 行第 {e.colno} 列"); return 1
    topics, nodes, edges = d.get("topics") or [], d.get("nodes") or [], d.get("edges") or []
    names = {(t.get("name") or "").strip() for t in topics} - {""}
    if not names: bad("topics", "-", "至少要有一个主题")
    nid = set()
    for x in nodes:
        i = x.get("id", "?")
        if set(x) - NODE_KEYS: warn("nodes", i, "多余字段 " + ",".join(sorted(set(x) - NODE_KEYS)))
        if "source" in x: bad("nodes", i, "出处要写 source_url + source_title，不是 source")
        if not re.fullmatch(r"n\d{4}", str(i)): bad("nodes", i, "id 必须是 n0001 格式")
        if i in nid: bad("nodes", i, "id 重复")
        nid.add(i)
        if not (x.get("name") or "").strip(): bad("nodes", i, "name 为空")
        if x.get("type") not in TYPES: bad("nodes", i, f"type 不在枚举内：{x.get('type')!r}")
        if x.get("status") not in STATUS: bad("nodes", i, f"status 不在枚举内：{x.get('status')!r}")
        if x.get("topic") not in names: bad("nodes", i, f"topic 未在 topics 里：{x.get('topic')!r}")
        c = x.get("confidence", 0.5)
        if not isinstance(c, (int, float)) or not 0 <= c <= 1: bad("nodes", i, "confidence 必须在 0~1")
    seen = set()
    for x in edges:
        i = x.get("id", "?")
        if set(x) - EDGE_KEYS: warn("edges", i, "多余字段 " + ",".join(sorted(set(x) - EDGE_KEYS)))
        if not re.fullmatch(r"e\d{4}", str(i)): bad("edges", i, "id 必须是 e0001 格式")
        s, t = x.get("source"), x.get("target")
        if s not in nid: bad("edges", i, f"source 不存在：{s!r}")
        if t not in nid: bad("edges", i, f"target 不存在：{t!r}")
        if s == t: bad("edges", i, "source 和 target 不能相同")
        if x.get("relation") not in RELS: bad("edges", i, f"relation 不在枚举内：{x.get('relation')!r}")
        if x.get("status") not in STATUS: bad("edges", i, f"status 不在枚举内：{x.get('status')!r}")
        if (s, t, x.get("relation")) in seen: bad("edges", i, "重复的边")
        seen.add((s, t, x.get("relation")))
        evs = x.get("evidence_list") or []
        for k, ev in enumerate(evs if isinstance(evs, list) else [], 1):
            if set(ev) - EV_KEYS: warn("edges", i, f"第 {k} 条证据有多余字段")
            if not (ev.get("quote") or "").strip(): bad("edges", i, f"第 {k} 条 quote 为空")
            if ev.get("quote_type") not in QTYPES: bad("edges", i, f"第 {k} 条 quote_type 不在枚举内")
        if x.get("status") == "已核对" and not evs and not (x.get("evidence") or "").strip():
            bad("edges", i, "已核对 但没有 evidence/evidence_list")
    cnt = {st: sum(1 for x in edges if x.get("status") == st) for st in STATUS}
    print(f"主题 {len(names)} 个 · 节点 {len(nodes)} 条 · 边 {len(edges)} 条")
    print("边状态：" + "，".join(f"{k} {v}" for k, v in cnt.items()))
    for w in warns:  print("警告:", w)
    for e in errors: print("错误:", e)
    if errors:
        print(f"\n不通过：{len(errors)} 条错误 / {len(warns)} 条警告，先修错。"); return 1
    print(f"\n通过：0 条错误 / {len(warns)} 条警告。"); return 0

if __name__ == "__main__":
    sys.exit(check(sys.argv[1] if len(sys.argv) > 1 else "data.json"))
```
脚本查的都是"会直接导入失败"的错：枚举、id 格式、边两端是否存在、`source != target`、重复边、已核对无证据。另把"多余字段"报成警告——不拦导入，但每周要看一眼。

### 9.2 怎么跑
```powershell
python check_data.py data.json      # Windows 用 python；macOS/Linux 用 python3
echo $LASTEXITCODE                  # 0=通过，1=不通过（macOS/Linux 用 echo $?）
```
跑完把示例里 `e0002` 的 `"status": "存疑"` 改成 `"已核对"` 再跑一次，应报 `已核对 但没有 evidence/evidence_list`；不报错说明脚本读的是旧文件。

## 10. 自查清单（打完勾再交付）

**格式类（脚本能查）**

- [ ] `python check_data.py data.json` 退出码为 0
- [ ] `python import_data.py --file data.json --dry-run` 的 `errors` 是空数组
- [ ] 所有 `type`、`relation`、`status`、`quote_type` 都在枚举内
- [ ] id 全是 `n0001` / `e0001` 格式；没有悬空边，也没有 `source == target`
- [ ] 节点里没有 `source` 字段；每条 `已核对` 的边都有 `evidence` 或 `evidence_list`

**规模与比例类（命令能查）**

```powershell
python -c "import json;d=json.load(open('data.json',encoding='utf-8'));n,e=len(d['nodes']),len(d['edges']);v=sum(1 for x in d['nodes']+d['edges'] if x['status']=='已核对');print(f'记录 {n+e}，已核对 {v}（{v/(n+e):.0%}）')"
```

- [ ] 记录数 > 100（目标 141）；已核对占比 > 60%（目标 61%）
- [ ] 存疑占比在 10%–20% 之间；至少 2 个主题，不是一个主题硬撑
- [ ] `fetch_candidates` 台账非空：待校核 / 已入库 / 已丢弃都有记录

**内容类（只能人工看）**

- [ ] 随机抽 5 条，只给 `source_url` + `locator`，3 分钟内能找到原文
- [ ] 每条 `已核对` 都有 `reviewer` 真名和日期
- [ ] 所有 URL 域名都在第 2 章清单里，没有凭空出现的站
- [ ] 没有把推断写成 `原文`；`存疑` 条目的 `note` 都写了争议点
- [ ] `git status` 里没有图片、PDF、`.db`、`.env`

## 11. 建议提案（只是提案，不进正式格式）

以下三条**没有**写进第 3、4 章的正式格式。要用，必须先改 `backend.md` 的 CHECK 约束和 `INTERFACE_CONTRACT.md` 1.4 节，再通知前端、后端、数据三方，然后升版本号。

| # | 提案 | 为什么需要 | 影响范围 | 谁批准 |
|---|---|---|---|---|
| A | `relation` 增加"发生于""位于" | `绍兴兰亭`、`昭陵` 这类地点节点没法连边，只能当孤岛 | 后端 CHECK、`relation_count`、前端图例、测试用例 | 后端 + Codex 操作员 |
| B | `nodes` 增加 `aliases`（同物异名） | "神龙本 / 冯承素摹本"是同一样东西，现在只能靠 `name` 加括号 | 唯一约束 `(topic,name,type)`、`/api/graph` 搜索 | 后端 + 前端 |
| C | `evidence_list` 增加 `verified`（0/1） | 现在 `data.json` 没法表达"这条证据我核过" | `import_data.py` 校验、`evidence` 表字段 | 后端 |

**提案 A 的临时办法**：不连边，把地点信息写进相关节点的 `note`，并在本节登记。宁可图上少两条线，也不拿"交游"去硬套"位于"——那叫语义污染，评审一问就露。

**裁决记录（2026-10-17，契约负责人）**：
- **提案 A 已裁定，不采纳扩枚举**。地点节点保持"孤立节点"，由 `/api/analyze` 的 `isolated` 返回，前端灰显标"未关联"。理由：六种 `relation` 是课程给定、也是全组契约的封闭集合，为两个节点扩一个关系，会让六份文档、测试用例、图例全部跟着改。裁决原文见 `INTERFACE_CONTRACT.md` §1.4.2 ②。
- **提案 B、C 暂不采纳**：B 会动唯一约束 `(topic_id,name,type)` 与搜索逻辑；C 会让 `data.json` 与 `evidence` 表出现两套状态表达。都留到"真缺了再改"，现在按现有格式推进。

