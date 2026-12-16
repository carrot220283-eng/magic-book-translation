# 流水线细则（写给执行者：每一步的输入、输出与判据）

本文件是 SKILL.md 的展开。只在需要动手细节时读，不要一开始全文照做。

---

## 0. 开工前

```
<books>/                 源 PDF（一本一个文件）
<deliver>/               交付目录（成品 PDF + 原文转写 txt）
<proj>/                  单本书的工程目录（A 类、B/C 类各一套结构）
```

**不要**把成品写进 `<books>`，也不要把 `pages/`、`trans/` 之类中间件放进 `<deliver>`。
工程目录建议放在源目录之外的临时盘位（例如 `_work/<book>/`），交付时只搬最终 PDF。

先跑 `scripts/classify_pdf.py`，把判定结果告诉用户再动手：路线错了，后面全部返工。

**来源**：本细则合并两套既有流程——旧流程目录（`_ocr/`、`_bwork/`、`_dual/`，
单人单本、脚本内嵌书名表）与基于它演进的单元化工作包（大书拆单元、7 页/片派工、
`units.json` 台账、五条铁律）。两者冲突时以新工作包为准，旧流程的成品判据（看交付 PDF 得出的经验）仍然有效。

---

## 1. 路线 A：矢量文字书 → A4 重排

### 1.1 工程结构

```
<proj>/
  layout.json          页 → 段落 {id, bbox, kind} + 插图清单
  book.json            书名/作者/封面页/part 分隔/章节标签（可选）
  src/pNNNN.json       {page: N, paras: {id: 英文原文}}
  chunks/cNNN.txt      派工块：10 页一块，"===== PAGE N =====" + "[id] 英文"
  trans/pNNNN.txt      "[id] 中文译文"，一行一段，顺序与 layout.json 一致
  figs/pNNN_fMM.jpg    抽出的插图
  fonts/               三个子集字体（mk_fonts_book.py 生成）
  out/book.pdf         构建产物
  qa/                  抽检渲染图
```

### 1.2 抽取（每本书写一个 extract.py，放到工程目录里，随工程保留）

用 `page.get_text("dict")` 逐页取 blocks → lines → spans，每一步都要落到 layout.json，
**不要**用 `get_text("text")` 拼字符串（丢了 bbox 就无法排序与回填）。

段落判类（全部按相对字号，禁止写死 pt）：

| 判据 | kind |
|---|---|
| 字号 ≥ 正文字号中位数 × 1.75，或整页只有 1 行大字 | `chapter` |
| 字号 ≥ 中位数 × 1.22，行数少、居中或大写 | `section` |
| 字号 ≤ 中位数 × 0.92，且在页面上下 12% 内 | 页眉/页脚，丢弃 |
| 以 `Figure N` / `图 N` 开头且短 | `figlabel` |
| `EFFECT:` `METHOD:` `NOTE.` 等字段标签，短行、独立成段 | `label` |
| 其余 | `body` |

同时必须做：

1. **页眉页脚**只用窄规则：`数字 + 全大写` 的整行、或页面上下 8% 内且字高 < 正文 0.9 倍。
   放宽到"短行都算页眉"会删掉正文章节名（Ascanio 的西班牙语页眉就是这么丢的）。
2. **跨页/双栏合并**：同一段落的碎片按 (页, first-fragment x, first-fragment y) 排序拼接；
   bbox 只允许用**首碎片**的 y0 与**末碎片**的 y1 计算，绝不能用 union（union 会把段落顶到章标题上方）。
3. **插图方向**：`pymupdf.Pixmap(doc, xref)` 拿到的是原始图像流，可能上下颠倒/镜像。
   正确做法：把该图 placement bbox 从页面渲染图上裁出来，与 8 种二面体变换后的图像流逐一比对
   （灰度差），取差异最小的方向；Tarbell 的 263 张图全部是 `flip_tb`。
4. **id 规则**：`p{页码:03d}_{序号:02d}`，全书写死不复用；插图 id 用 `p001_f1`。
5. 抽完必须人工抽页核对：`len(paras)` 与肉眼可见段数一致，章标题不被吞，图不被算成正文。

### 1.3 派工

- `chunks/cNNN.txt` 一块 10 页，开头 `===== PAGE N =====`，正文每行 `[id] 英文原文`。
- 译员只写自己的 `trans/pNNNN.txt`，格式 `[id] 中文`，**行序与块内一致**。
- 每块译完跑 `check_book.py --pages N-M`，红了就地改，不要攒到最后。

### 1.4 layout.json 字段（构建器与检查器都按此读）

```json
{
  "meta": {"title_cn": "…", "title_en": "…", "author": "…", "subtitle": "…",
           "src": "<books>/x.pdf", "page_w": 612, "page_h": 792},
  "pages": [
    {"page": 1,
     "paras": [
       {"id": "p001_01", "bbox": [72, 80, 540, 110], "kind": "chapter",
        "label": "CHAPTER ONE", "en": "THE ROMANTIC STORY OF SILK"},
       {"id": "p001_02", "bbox": [72, 130, 540, 300], "kind": "body", "en": "…"}
     ],
     "figs": [
       {"file": "figs/p001_f1.jpg", "bbox": [90, 320, 510, 620], "kind": "art",
        "caption": "图 1：…"}
     ]}
  ]
}
```

- `kind` 取值：`chapter` / `part` / `section` / `label` / `figlabel` / `body`。
- `figs[].kind`：`art`（插画，可放大到 1.6×）/ `photo`（照片，最大 0.72 栏宽 × 330pt）。
- `figlabel` 段落若紧跟插图，会被自动挂成该图图注（caption_id）。
- `skip: true` 的段落会被构建器忽略（用于人工剔除误判）。

### 1.5 构建参数（已固化在 build_book.py，改之前先想清楚）

A4 595×842、正文 10.5pt、行距 1.62、首行缩进 2 字、左右 58pt、上下 66/78pt；
章标题 24pt 居中 + 章标签 9.5pt + 下方短线；小节 14.5pt 左对齐；字段标签 11pt 加粗；
图注 9pt 灰。目录 L1 11.4/19pt、L2 9.9/16pt、缩进 20pt、点线引导；页码 9pt 灰，画在最后。

字数/行数估算：一行 ≈ CW / (FS × 1.0) 个汉字 ≈ 45 字；一页 ≈ 38 行。

### 1.6 book.json（可选项，全部可选）

```json
{
  "title_cn": "纸牌记忆术", "title_en": "MASTER CARD MEMORY", "author": "Bob Cassidy",
  "src": "<books>/Bob Cassidy - Master Card Memory.pdf",
  "cover": 0, "back": null, "toc_mode": "chapters",
  "parts": [[73, "AL BAKER'S BOOK (1933)"]],
  "chap_labels": {"THE ROMANTIC STORY OF SILK": "CHAPTER ONE"},
  "label_map": {"method": "METHOD:", "note": "Notes"},
  "note_text": "说明：本书为中文重排版……"
}
```

`cover`/`back` 是源 PDF 的页序号（0 基）；`parts` 是插入的 part 分隔页（源页号 + 标题）；
`chap_labels` 给章首加一行小字标签（`CHAPTER ONE`）；`toc_mode` 取 `chapters`（目录只收章）
或默认（章 + 节）；`src` 写相对路径时按 `<proj>` 解析。
`label_map` 覆盖字段标签的呈现（键是 `EFFECT:` 这类标签归一化后的词，值是最终文字；不写则用内置
`LABEL_ZH` 汉化，冒号风格跟随原文）；mk_fonts_book 会自动收录这些字。
**新书只加配置，不改脚本**——脚本里没有内置书名表。

---

## 2. 路线 B/C：扫描书 → 左译文/右原页

### 2.1 工程结构

```
<proj>/
  pages/pNNNN.jpg     200dpi 页图（只能由 extract_pages.py 生成，带亮度校验）
  src/pNNNN.txt       视觉转写（模型看图重写；英/西原文；不是 OCR 引擎，也不是 PDF 文字层）
  trans/pNNNN.txt     译文，行结构必须与 src/ 完全一致
  fonts/              HV.ttf / Head.ttf / HeadReg.ttf
  out/dual.pdf
  meta.json           panel_w/panel_h（原页 pt）、page_dpi、printed_offset、pgnum_file、columns、说明页文案
  units.json          大书拆分台账（总页数、印刷偏移、单元页范围）
  U01/…               单元目录：src/ trans/ UNIT.md（split_units.py 生成，大书才有）
  qa/                 抽检渲染
```

### 2.0 大书链路（≥120 页一律走单元化）

```bash
python scripts/extract_pages.py --pdf "<books>/某本.pdf" --proj "<proj>" --dpi 200
# 看图填 units.json（40–60 页/单元，落自然边界：章节起止、part 分隔）
python scripts/split_units.py "<proj>/units.json"
# 按 7 页/片派工（assets/brief_template.md），每片只写 <单元>/src/ 与 <单元>/trans/
python scripts/check_dual.py "<proj>/<单元ID>"        # 每片回来就查，bad=0 才算完
python scripts/merge_units.py "<proj>" --status       # 看整体进度
python scripts/merge_units.py "<proj>"                # 全 done 后合并到书级 src/ trans/
python scripts/mk_fonts_dual.py "<proj>"; python scripts/build_dual.py "<proj>"
python scripts/glyphchk.py "<proj>"                   # 缺字立刻回 mk_fonts
python scripts/qa.py "<proj>" --kind dual; python scripts/deliver.py "<proj>" --kind dual
```

五条铁律（违反任何一条都会返工）：

1. **页图只用 `extract_pages.py`**：渲染 + 亮度校验 + 亲眼看一页。禁止 `extract_image` / `Pixmap(doc, xref)`
   原始流——反相、倒置、蒙版事故都出在这里（Palmettos 整本反相）。
2. **B/C 类 PDF 文字层不作转写基准**（Al Baker 581 行 / 329 页）：只用于结构勘察、专名核对、译后抽查。
3. 改译文必须重跑 `mk_fonts_*`；构建后 `glyphchk.py` 无缺字；交付走 `deliver.py` 原子替换；出现第 4 个字体即失败。
4. 禁 ASCII 直引号、上标数字、连字 ﬁﬂ、`•`、花色符号 ♠♣♥♦；统一全角标点。
5. 每波派工后核对落盘数（`merge_units.py --status`），派工范围以 `units.json` 为准，不要凭记忆写页界。
   中断可能留半成品页，重派前先查行数与 `#` 是否对齐。

### 2.2 转写格式

```
## CHAPTER TITLE      章标题：照抄原书英文，不翻译（只在扉页写一次）
#  Section Title      小节标题：同上
正文一段一行
[FIG] Figure 7: caption text      ← src/ 侧写英文图注，trans/ 侧写中文
[NOTE] (Table of contents.)       ← src/ 侧英文，trans/ 侧中文
[FACSIMILE]                       影印件页（保留原图，不翻译）
[?]                               实在看不清的字词（不许猜）
```

守则：`src/` 侧**永远写原文（英文）**，中文只出现在 `trans/` 侧；`[NOTE]` 出现在 src 侧带中文
会被 `check_dual.py` / `unit_qa.py` 判失败。

转写动作要点：页眉页脚/印刷页码丢弃；首字母下沉还原；字距加宽标题合并；跨行连字符合并；
插图内文字不当正文；每页写完自检字符数与该页可见行数量级是否一致。

**B/C 类禁止使用 PDF 自带文字层做逐行判定**：那一层是旧 OCR，错字、串行、整段丢失都有。
Al Baker 一本因此丢掉 581 行、329 页。页图是唯一依据。

### 2.3 构建参数

画布 = 原页宽 ×2，高 = 原页高；左栏译文右边距 `max(34, min(64, panel_w×0.075))`；
正文 11.5pt（随 panel_w 在 0.8–1.15 间缩放）、行距 1.72、首行缩进 2 字；
章标题 15pt、小节 12.5pt、图注 0.9×正文、页脚 8pt 灰。`meta.columns = 2` 时按双栏排（栏距 1.8em）。

页码有三套来源，优先级从高到低：`pgnum.tsv`（`pdf<TAB>printed` 两列）→ `printed_offset` → 原页码。
书前有无编号页时只用 offset 一定会错位，所以要 `pgnum.tsv`。说明页文案取 `meta.note_text`
（旧键 `note` 仍兼容），缺省用脚本内置的 NOTE_DEFAULT。

分页规则：一个原页对应一个画布；译文装不下就开新画布并在右侧重复同一张原页，页脚标 `译文 2`、`译文 3`；
章标题强制换画布（同样重复原页）。**一页画布里绝不出现两个原页的译文**。

### 2.4 杂志模式：内容地图与分级（细则）

杂志（Genii 一类）走 B/C 对照版路线时，在派工前多两件产物：

```
<proj>/CONTENT_MAP.md   逐页：页号、栏目/标题、级别 A/B/C/D、混合页处理方式
<proj>/grades.tsv       每行 页号<TAB>级别（check_dual.py 读它做分级校验）
```

分级口径见 SKILL.md §2.5。执行要点：

1. **先看目录页再标级**。目录页通常把一期分成 Trick Section / Feature Articles / Columns /
   Miscellaneous，广告与索引不在目录里，要靠逐页看页图补标。标级时顺手核对印刷页码与 PDF 页号的对应。
2. **C 级摘要的信息完整性**：产品名（保留英文）、效果一句话、价格、商家名与城市，四项缺一不可；
   广告里藏的流程思路/patter 要概括进摘要。摘要写成 `[NOTE]` 行，src 侧对应行写英文说明，
   这样 check_dual 的字符比（只统计非标记行）不会把摘要页误判为漏译。
3. **D 级不转写名单**。索引、订阅价、海外代理商名单逐条转写既费时又无阅读价值；
   `[FACSIMILE]` 或 `# 标题` + `[NOTE]` 说明即可。目录页条目照抄英文（对照正文标题用）。
4. **混合页**：正文与广告同页时，正文段落照常转写全译，广告块在对应位置用一行 `[NOTE]` 摘要代替，
   src/trans 行数与标记仍一一对应；该页级别标正文的级别（A/B），grades.tsv 不标 C。
5. **grades.tsv 的作用**：check_dual.py 对 C/D 页豁免字符比与"疑似未译"判定，其余检查照旧；
   没有 grades.tsv 时行为与旧版完全一致（书类项目不受影响）。
6. **改级要留痕**：已全译页改 C/D 前备份到 `<proj>/archive_full/`；内容地图上注明改级原因。
7. **多期连做**：分级口径、固定专栏译法、术语表跨期复用；每期只新做内容地图，不要重新裁决口径。

---

## 3. 质量门（qa.py 覆盖大部分，剩下的必须人看）

自动化部分：双引擎页数一致；字体数 == 3 且无回退字体；页码连续（A 类）；书签落点在文档内；
文字块不压在图上；块不出安全边；A 类插图数与 layout 一致；对照版原页配对（1 首页 + 递增续页）。

人工必须看的：目录页、每章首页（抽查 2–3 章）、3 个插图页、脚注页、影印件页、末页、封底。
看四件事：有没有扫图残留当正文、有没有英文整段未译、图有没有被裁/被文字压、页码与目录是否对得上。

---

## 4. 交付

1. 构建到 `out/`，`qa.py` PASS；
2. `deliver.py --kind book|dual --name "<书名> …"  --dest <deliver>`；
3. 对照版额外产出 `<书名>· 原文转写.txt`（`===== p.N =====` 分页），方便用户校对；
4. 汇报：页数/体积/字体、版式、哪些页保留原图、哪些内容保留英文、已知问题与建议。

文件被占用导致 `os.replace` 失败时，deliver.py 会另存「（修订）」，不要重试覆盖。
