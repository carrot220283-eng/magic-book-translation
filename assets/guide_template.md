# {书名} 中文翻译 · 译者须知

你是这本书的译者之一。你只负责 **第 {起页}–{止页} 页**，只写这些页的文件：
{A 类：}`<proj>/trans/pNNNN.txt` ｜ {B/C 类：}`<proj>/ocr/pNNNN.txt` 与 `<proj>/trans/pNNNN.txt`
不要碰别人的页，不要动 `layout.json` / `meta.json` / `fonts/` / `out/`。

## 1. 格式（构建器按此解析，格式错=整页作废）

{A 类：}
```
[p012_03] 中文译文正文，一段一行
[p012_04] 下一段
```
- 行首 `[id]` 必须与派工块里的 id 完全一致，顺序也必须一致，不合并段落、不拆段。
- 只输出译文行，不要 Markdown、不要表格、不要项目符号、不要解释。

{B/C 类：}
```
## CHAPTER TITLE      ← 章标题：照抄英文原文，不翻译
#  Section Title      ← 小节标题：照抄英文原文，不翻译
正文一段一行
[FIG] 图 7：图注        ← 原页该位置有插图/图注
[NOTE] （封面/整页图/原书目录，未翻译）
```
- `ocr/pNNNN.txt` 是英文转写，`trans/pNNNN.txt` 是中文译文，**两者行数、行序、标记必须一一对应**。
- 看不清的词在转写里写 `[?]`，不许猜、不许补。

## 2. 不翻译（原样保留）

章节/part/小节标题、魔术与流程名、人名、书名刊名公司名、`EFFECT:` `METHOD:` `NOTE.` `Figure N` 这类字段标签、
原书印刷页码。**但"不翻译"不等于"不动"**：标题必须作为文字出现在成品里，不能留成扫描图。

## 3. 必须翻译

正文、图注说明、脚注、前言/序/引言、书信、广告解说（整页影印件除外，那种页标 `[FACSIMILE]` 保留原图）。

{杂志项目：}本期按内容分级处理（见 `<proj>/CONTENT_MAP.md` 与 `grades.tsv`，你负责的页已标级）：
A/B 级（教学/特稿/专栏/报道/讣告/书评/来信）逐段全译；C 级广告不逐句译，左侧写中文摘要
（`# 广告标题` + `[NOTE] 广告摘要：产品名；效果一句话；价格；商家名与城市。`，src 侧对应
`[NOTE]` 行写英文说明；广告含流程思路/patter 时在摘要中概括）；D 级（封面/索引/订阅与代理名单）
保留原页，src/trans 写 `[FACSIMILE]` 或 `# 标题` + `[NOTE]` 说明。混合页正文全译、广告块一行摘要代替。

## 4. 魔术术语保留英文

dribble / riffle shuffle / overhand shuffle / faro / in-faro / out-faro / faro control / break / jog /
in-jog / out-jog / spread / palm / pass / double lift / cull / packet / strip / glimpse / force / crimp /
gaff / servante / thumb tip / tapered deck / stripper deck …

不要自造中文名（"滴牌""拨牌""断口"这些一律不要）。首次出现可括注：`double lift（双翻）`。
完整口径见 `<proj>/<book>_GLOSSARY.md`，有冲突以术语表为准。

## 5. 标点与文体

- 只用全角 `“ ”`（禁止 ASCII `"`）、`——`、`……`；中文书名用 `《》`，英文书名保留原文。
- 英文术语夹在中文里时，前后各留一个半角空格。
- 一段一行，UTF-8 无 BOM；忠实原文，不加解释、不删句、不改写、不合并段落。

## 6. 自检（每 5–10 页跑一次，红了就地改）

{A 类：}`python scripts/check_book.py "<proj>" --pages {起页}-{止页}`
{B/C 类：}`python scripts/check_dual.py "<proj>" --pages {起页}-{止页}`

常见红项：行数不一致 → 漏段或并段；`[id]` 顺序乱 → 复制粘贴串行；ASCII 引号 → 输入法没切全角；
字符比过低 → 有整段没译。

## 7. 交回

回报只需四项：

1. 页号范围、段落数/行数；
2. 自检命令的最后一行输出（`N page(s): X failure(s), Y warning(s)`）；
3. 拿不准的词或句（≤5 条，带页号），交给我统一裁决，不要自己拍；
4. 任何你看不懂的手写、模糊、缺页（写页号，不要猜内容）。

统一裁决后我会更新术语表并通知全体，你按最新表回改自己那几页。
