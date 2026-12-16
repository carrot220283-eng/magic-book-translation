---
name: magic-book-translation
description: >-
  Use this skill when the user wants a magic book or magic magazine (PDF) translated into Chinese and
  rebuilt as a PDF — 翻译这本书、翻译这期杂志、翻译 books 里的 XXX.pdf、魔术书翻译、魔术杂志翻译、
  中文重排版、扫描书对照版、OCR 转写、左译文右原页、杂志内容分级翻译。
  It classifies each PDF as A (vector text → A4 reflow) or B/C (scanned → visual transcription + facing-page
  edition), estimates workload, preps page images, dispatches per-page transcription and translation with a
  glossary, rebuilds subset fonts, builds the PDF, runs structural QA gates and delivers atomically.
  Magazines additionally get a content map and A/B/C/D content grading before dispatch (see §2.5):
  core content fully translated, advertisements summarized in Chinese, indexes/subscription pages retained.
  Not for card-knowledge-base work (_kb400), plain text translation without layout rebuild, or editing an
  already delivered PDF.
---

# Magic Book Translation → 中文版

把一本英文（或西语）魔术书、或一期魔术杂志 PDF 做成中文版 PDF。两条路线，**先判书型再动手**；
杂志还要在派工前多做一步**内容分级**（§2.5），不要把杂志当书整本全译：

| 书型 | 判定 | 成品 |
|---|---|---|
| **A** 矢量文字书（Tarbell / Slydini） | 有真实文字层、字体表非空、能复制干净英文 | A4 整栏重排，可打印 |
| **B** 扫描 + 隐形 OCR 层（Aron / Rice / Al Baker） | 整页扫描图占比高（≥55%）+ 有文字层 | **左译文 / 右原页** 对照版，双倍原页宽，只供屏幕阅读 |
| **C** 纯图片书（A New Angle / Ascanio / TT） | 0 字符、0 字体、每页一张大图 | 同 B |

约定：`<books>` = 源 PDF 目录，`<proj>` = 单本书的工程目录，`<deliver>` = 交付目录。
**永不直接写交付路径**：构建到 `<proj>/out/`，QA 通过后由 `deliver.py` 原子替换。

## 0. 环境前置（一次）

`python -c "import pymupdf, fontTools, pypdfium2"` 必须过：PyMuPDF ≥1.24 + fontTools + pypdfium2（双引擎校验）。
字体：正文 CJK 用 `msyh.ttc`，英文标题用 `timesbd.ttf` / `times.ttf`；默认读 `%WINDIR%\Fonts`，
别处用 `--fonts-dir <dir>` 或环境变量 `MAGIC_FONTS_DIR`。
正文 CJK 字体必须是 **glyf 版 TrueType**：CFF/CID 字体（如系统 Noto CJK）子集后中文渲染为空白
且 QA 会误报 PASS（pitfalls #32）；换字体来源后先渲染一页中文亲眼确认。

## 1. 第 0 步 — 判书型（必跑，先报再动手）

```bash
python scripts/classify_pdf.py --books "<books>"          # 全部 PDF
python scripts/classify_pdf.py "<books>/某本.pdf"          # 指定文件
python scripts/classify_pdf.py --books "<books>" --all     # 连交付目录一起回归
```

读 `classify_report.txt`：页数/体积/字体、整页图比例、不可见文字比例、A/B/C 判定与建议路线、质量风险、
工作量预估。判定信号：整页大图 ≥55% + 有文字 ⇒ B；整页大图 + 无文字 ⇒ C；无整页大图 + 文字可见 ⇒ A。

**报给用户时必须写清**：哪一类、走哪条路线、预计页数/体积/工时、已知风险（例如影印件页保留原图不翻译）。
判错路线后面全废：B/C 类不要做 A4 重排，A 类不要做对照版。
**杂志在此步还要报内容分级方案**（§2.5）：先看目录页做内容地图，给出 A/B/C/D 各多少页；
用户没指定分级口径时，先确认再派工，不要默认整期全译。

## 2. 路线 A — 矢量文字书 → A4 重排

```bash
# A1 建工程并抽结构：<proj>/{layout.json, src/pNNNN.json, chunks/cNNN.txt, trans/, figs/, fonts/, out/}
#    本 skill 不附带通用 extract.py——每本书的页眉/分栏/图注规则都不同，
#    按 references/pipeline.md §1.2 的配方为这本书写一次 <proj>/extract.py，跑完必须抽 5 页核对 bbox。
python "<proj>/extract.py"
# A2 术语表 + 派工翻译（每个译者只写自己页的 trans/pNNNN.txt，一页一段一行）
# A3 逐页校验译文
python scripts/check_book.py "<proj>"
# A4 按译文重建字体子集（改过任何 trans 文件都必须重跑）
python scripts/mk_fonts_book.py "<proj>" --fonts-dir "<font-dir>"
# A5 构建（读 <proj>/book.json 配置 + layout.json + trans/）
python scripts/build_book.py "<proj>"
# A6 QA（字体数、页码、书签、压图、抽检渲染）
python scripts/qa.py "<proj>" --kind book
# A7 原子交付
python scripts/deliver.py "<proj>" --kind book --name "<书名> 中文版.pdf" --dest "<deliver>"
```

`book.json` 只管这本书的书名/作者/封面页/part/章标签（示例见 `references/pipeline.md` §1.6）。
缺省从目录名与 layout.json 推断；**脚本里没有内置书名表**——新书加配置，不改代码。

## 3. 路线 B/C — 扫描书 → 左译文 / 右原页对照版

```bash
# B1 建工程：<proj>/{pages/, src/, trans/, fonts/, out/} + meta.json
python scripts/prep_dual.py "<books>/某本.pdf" "<proj>" --dpi 200
# B2 视觉转写：read_image 打开 pages/pNNNN.jpg，逐页写 src/pNNNN.txt（模型看图重写，不是 OCR）
# B3 翻译：逐页写 trans/pNNNN.txt，行数与结构必须与 src/ 完全一致
# B4 逐页校验（行数、标题层级、ASCII 引号、中英字符比、异常字符）
python scripts/check_dual.py "<proj>"
# B5 重建三个子集字体 → 构建 → 缺字检查（改过译文就重跑 B5）
python scripts/mk_fonts_dual.py "<proj>" --fonts-dir "<font-dir>"
python scripts/build_dual.py "<proj>"
python scripts/glyphchk.py "<proj>"
# B6 QA + 原子交付（同时导出 src/ 的纯文本，供用户校对）
python scripts/qa.py "<proj>" --kind dual
python scripts/deliver.py "<proj>" --kind dual --name "<书名> 中文对照版.pdf" --dest "<deliver>"
```

**大书（≥120 页）先拆单元再派工**——否则派工页界靠记忆、漏页无人发现：

```bash
python scripts/extract_pages.py --pdf "<books>/某本.pdf" --proj "<proj>" --dpi 200
# 看图填 <proj>/units.json（40–60 页/单元，落章节边界；模板 assets/units_template.json）
python scripts/split_units.py "<proj>/units.json"        # 生成本单元 src/ trans/ UNIT.md + UNITS.md 台账
python scripts/check_dual.py "<proj>/<单元ID>"            # 每片 7 页回来就查，bad=0 才算完
python scripts/merge_units.py "<proj>" --status           # 每波核对落盘数
python scripts/merge_units.py "<proj>"                    # 全 done 后合并到书级 src/ trans/
```

拆单元后接 B5 起的构建链；`unit_qa.py "<proj>" <单元ID>` 做单元级复核（异常字符、`#` 对齐、省略号配平）。

转写/译文的强制格式（构建器按此解析，完整规则见 `references/pipeline.md` §2.2）：
`## CHAPTER TITLE` 章标题、`# Section` 小节标题（都照抄英文，不翻译）、正文一段一行、
`[FIG] Figure 7: caption` 插图位置、`[NOTE] (Table of contents.)` 说明块、`[FACSIMILE]` 影印件页、`[?]` 看不清。
`src/` 侧永远写原文（英文），中文只出现在 `trans/` 侧。

转写规则：页眉页脚与印刷页码丢弃；首字母下沉还原（`W`HEN → WHEN）；字距加宽标题还原
（`T H E K N O T` → THE KNOT）；跨行连字符合并；插图内文字不当正文；影印件页标 `[FACSIMILE]`；
看不清写 `[?]`，**不许猜**；逐页自检字符数是否与该页可见行数匹配，明显偏少就重做该页。

**五条铁律**（细则见 `references/pipeline.md` §2.0）：页图只由 `extract_pages.py` 生成（禁 `extract_image`
原始流，遇整本反相）；B/C 类不作转写基准用旧文字层（Al Baker 581 行 / 329 页）；改译文必重跑
`mk_fonts_*`、构建后 `glyphchk.py` 无缺字、成品 ≤3 字体、交付只走 `deliver.py`；禁 ASCII 直引号/上标/
连字/`•`/花色符号；每波派工按 `merge_units.py --status` 核对落盘数，页界以 `units.json` 为准。

## 2.5 杂志模式 — 内容分级（杂志必走，书跳过）

杂志与书的根本区别是内容异质：同一期里混着教学、特稿、专栏、报道、广告、索引、订购信息。
整期逐页全译会把大量工时耗在广告文案和名单上。**派工前先做内容地图，再按级处理**，
对照版页数与原刊一一对应、不丢页，左侧能看出每页是什么级别。

**第 0 步 — 内容地图**：先读目录页（In This Issue / Contents）与各页页图，把每一页标级，
写入 `<proj>/CONTENT_MAP.md`（页号、栏目/标题、级别；混合页注明处理方式），同时写
`<proj>/grades.tsv`（每行 `页号<TAB>级别`，如 `2\tC`），供 `check_dual.py` 做分级校验。
分级口径用户已指定就照办；没指定就按下面默认方案报给用户确认后再派工。

| 级别 | 内容 | 处理 |
|---|---|---|
| **A 全译** | 魔术教学（Trick Section 及专栏中的流程讲解）、特稿/专访、固定专栏 | 逐段视觉转写 + 全译，执行 §4 全部硬规则 |
| **B 全译** | 大会报道、讣告、书评/产品评测、读者来信、公会/协会新闻、编辑部文章 | 同 A 全译 |
| **C 摘要** | 整版/半版广告、产品目录式广告、订购广告 | 不逐句转写翻译，左侧写中文摘要（见下） |
| **D 保留原页** | 封面、封底、整页照片、索引、刊头/订阅价/海外代理商名单、纯名单/价格表页 | 左侧只标注说明，原页保留 |

**C 级格式**（src/trans 行结构仍一一对应）：
```
src:   # The $100 Kit
       [NOTE] (Advertisement: product, effect, price, dealer.)
trans: # The $100 Kit
       [NOTE] 广告摘要：产品名（保留英文）；效果一句话；价格；商家名与城市。
```
广告中若含流程思路、表演台词（patter）等有学习价值的内容，摘要中必须点出并概括要点；
纯促销话术不译。半版广告与正文同页时，正文按其级别全译，广告块用一行 `[NOTE]` 摘要代替。

**D 级格式**：src/trans 各一行 `[FACSIMILE]`，或 `# 标题` + `[NOTE]（本页为索引/订购信息，保留原页）`。
目录页例外：条目照抄英文保留（便于与正文对照），刊务信息部分按 D 级说明处理，不逐段译地址名单。

**校验**：C/D 页 src 侧正文行只留标题与 `[NOTE]`/`[FACSIMILE]` 标记行；
`check_dual.py` 读到 `grades.tsv` 时对 C/D 页豁免中英字符比与"疑似未译"判定（摘要本就短于原文），
行数/标记/引号/异常字符仍照查；A/B 页字符比仍须落在 0.35–0.75。
已全译的广告页改摘要前，先把全译版 src/trans 备份到 `<proj>/archive_full/`，不直接删除。
多期连做时分级口径与固定专栏名全程一致，术语表跨期复用，不要每期重新裁决。

## 4. 翻译硬规则（A 与 B/C 完全同一套）

- **不翻译**：章节/part/小节标题、魔术与流程名、人名、书名刊名公司名、`PHOTOGRAPH N` / `Figure N` /
  `NOTE.` / `EFFECT: / METHOD: / PREPARATION: / SECRET AND PATTER:` 等字段标签、原书印刷页码。
  国名/城市/民族名按已交付书惯例汉化（埃及、印度、中国、日本、欧洲、罗马、芝加哥、伦敦…），人名一律不译。
- **必翻译**：正文、图注说明、脚注、前言/引言/序、书信、广告解说（影印件页除外，整页放原图；
  杂志 C 级广告按 §2.5 只做中文摘要，D 级页保留原页，分级裁决优先于本条）。
- **魔术术语保留英文**且全书一种写法：dribble / riffle shuffle / overhand shuffle / faro / in-faro /
  out-faro / faro control / break / jog / in-jog / out-jog / spread / palm / pass / cull / packet /
  strip / glimpse / force / crimp / gaff / servante / thumb tip / tapered deck / stripper deck …
  禁止 滴牌/拨牌/断口/内推 之类自造译名；首次出现可括注（`double lift（双翻）`）。
- **标点**：全角引号 `“ ”`（禁止 ASCII `"`）、破折号 `——`、省略号 `……`；英文书名保留原文，
  中文书名才用 `《》`；英文术语夹在中文中时前后各留一个空格。
- **文体**：教学口吻，忠实原文；不加解释、不删句、不改写、不合并段落；一段一行、UTF-8 无 BOM。
- **开工前**先落 `*_GLOSSARY.md` 与 `*_TRANSLATION_GUIDE.md`（模板见 `assets/guide_template.md` 与 `references/glossary-template.md`），开译后不再改裁决。

## 5. 质量门与交付（缺一不可；细则见 `references/pipeline.md` §3）

- [ ] 路线正确（A/B/C 与处理方式匹配）；页数/体积正常，MuPDF + PDFium 都能开，无 0 字节页
- [ ] 字体数 == 设计数量（A 类 3 个；对照版 3 个；轮廓版 0 个）；多出第 4 个 = 回退系统字体 → 重做子集
- [ ] A 类内嵌图方向：与源页渲染逐张/抽样比对（8 朝向 diff，不要凭肉眼）
- [ ] 渲染抽检 ≥8 页（A 类）/ ≥10 页（对照版）：封面、目录、章首页、图页、脚注页、影印件页、末页
- [ ] 目录页码与正文一致；书签抽 3 条落点正确；页码只在正文页（不画到封底）
- [ ] 术语一致；无残留 ASCII 直引号；无 `**` / `|` / 项目符号残留；无 `<`、`ANG` 类乱码残片
- [ ] 扫描书：页配对（每原页 1 首页 + 续页递增）+ 覆盖率（译段数 = 转写段数，中/英字符比 0.35–0.75）
- [ ] 杂志：内容地图与 grades.tsv 齐全；A/B 页全译覆盖率达标，C 页摘要含产品/效果/价格/商家，D 页保留原页且有说明；汇报写清各级别页数
- [ ] 交付目录无临时文件；文件名与用户要求一致；汇报里写清已知问题

交付：构建到 `<proj>/out/` → QA 通过 → `deliver.py` 复制到临时名、校验页数/字体、`os.replace` 原子替换。
文件被阅读器占用时**不重试**，另存「（修订N）」并说明。汇报必须写：页数/大小/字体、版式
（如「双倍原页对照版」）、哪些页保留原图、哪些项保留英文、已知问题。

**写操作与删除（必须先问用户）**：覆盖或删除任何已有文件——`<deliver>` 里的成品、
`trans/` 已有译文、源 `books/` 里的 PDF——都要先说明「删哪个、为什么、影响什么」并得到用户确认；
不做批量删除，不自动清理工程目录。构建与 QA 只写 `<proj>/out/`、`<proj>/qa/` 和自己的 `fonts/`。

## 6. 依赖与脚本

| 脚本 | 作用 |
|---|---|
| `classify_pdf.py` | 判 A/B/C + 工作量预估，写 `classify_report.{txt,json}` |
| `extract_pages.py` | 唯一的页图入口：渲染 + 亮度校验（拦整本反相） |
| `prep_dual.py` | 建对照版工程骨架（pages/ src/ trans/ fonts/ out/ + `meta.json`） |
| `split_units.py` / `merge_units.py` | 大书拆单元（units.json → UNIT.md/UNITS.md 台账）/ 合并回书级并报进度 |
| `mk_fonts_book.py` / `mk_fonts_dual.py` | 按译文实际字符集重建三个子集字体并改名 |
| `build_book.py` / `build_dual.py` | A4 整栏重排 / 左译文右原页对照版（配置驱动，无内置书名表） |
| `check_book.py` / `check_dual.py` | 逐页校验译文（id、行数、标点、漏译、字符比、异常字符） |
| `unit_qa.py` / `glyphchk.py` | 单元级复核 / 字体缺字检查（改译文后必跑） |
| `qa.py` | 成品 QA：字体、页码、书签、压图、页配对、抽检渲染 |
| `deliver.py` | 双引擎校验 + 原子交付 + 导出原文转写 |

全部脚本在 `scripts/` 下，`--help` 可查参数；无交互输入，可无人值守运行。

## 7. 踩坑清单与参考文档

`references/pitfalls.md` 是事故清单（现象 → 根因 → 对策）：路线选错、按行判类删正文、图方向全倒、
字体子集过期回退、页码画到封底、目录混入字段标签、控制台 GBK 乱码、PowerShell 内联 python 引号爆炸。
**"不翻译" ≠ "不用动"**：标题保留英文，但必须以文字重排，不能留原扫描图。

本 skill 合并两套既有流程：旧流程目录（`_ocr/_bwork/_dual` 的成品判据与事故经验）
与在其上演进的单元化工作包（大书拆单元、7 页/片派工、`units.json` 台账、五条铁律）。
两者冲突以新工作包为准；旧流程里"看交付 PDF 才知道"的经验（标签语种、页配对、字体回退）全部保留。

- `references/pipeline.md` — 全流程细则：A 类 layout.json 字段与抽取配方、`book.json` 示例、转写/构建参数、QA 公式。
- `references/pitfalls.md` — 错误清单与三次事故复盘（Silken / Tarbell / Al Baker）。
- `references/glossary-template.md` — 术语表 + 可译/不可译裁决模板。
- `assets/guide_template.md` — 派工给译者的 `*_TRANSLATION_GUIDE.md` 模板（填书名/页区间即用）。
