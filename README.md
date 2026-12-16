<p align="center">
  <a href="https://github.com/carrot220283-eng/magic-book-translation/actions/workflows/validate.yml"><img alt="validate" src="https://github.com/carrot220283-eng/magic-book-translation/actions/workflows/validate.yml/badge.svg?branch=main"></a>
  <img alt="license" src="https://img.shields.io/badge/license-MIT-blue">
  <img alt="python" src="https://img.shields.io/badge/python-3.10%2B-blue">
</p>

# magic-book-translation

An **Agent Skill** that turns a magic-book or magic-magazine PDF into a Chinese edition, end to end:

- **Route A — vector text** (real text layer, extractable fonts): rebuild as a reflowed A4 book.
- **Route B/C — scanned book** (page images, maybe a stale OCR layer): build a facing edition, **translation on the left, the untouched original page on the right**.
- **Magazine mode** — magazines are not books: before dispatch, build a per-page content map and grade content A/B/C/D. Trick teaching, features, columns and reports are fully translated; advertisements get a Chinese summary (product, effect, price, dealer); covers, indexes and subscription/agent lists keep the original page with a note. `check_dual.py` reads the project's `grades.tsv` and exempts C/D pages from the zh/en length ratio.

Both routes share the parts that actually hurt: paragraph/heading reconstruction, CJK typesetting with 禁则, subset fonts that cannot fall back, TOC + bookmarks + page numbers, structural QA, and atomic delivery.

The skill is written for an agent that can read images and run shell commands. It is not a one-shot CLI: the model does the visual transcription and the translation, the scripts do everything measurable.

## Why two routes

| Book kind | Signal | Output |
|---|---|---|
| **A** vector text | text layer present, average ≥300 chars/page, little invisible text | A4 reflow, printable |
| **B** scanned + invisible OCR | ≥55% full-page images, text layer invisible | facing edition (left zh / right original) |
| **C** pure image | 0 chars, 0 fonts, one big image per page | same as B |

Being wrong about the route throws away the whole run, so Step 0 is a classifier, not a guess.

## What's inside

```
SKILL.md                    agent entry point: when to use, both routes, translation rules, gates
scripts/
  classify_pdf.py           A/B/C decision + workload estimate
  extract_pages.py          the only page-image entry (brightness gate, inverted-scan guard)
  prep_dual.py              facing-edition project skeleton + meta.json
  split_units.py            units.json -> per-unit folders, UNITS.md, units.tsv
  merge_units.py            unit -> book merge, --status accounting, ready gate
  check_dual.py             per-page line/marker/punctuation/length checks
  unit_qa.py                deep per-unit gate (exotic chars, NOTE language, ellipsis)
  glyphchk.py               every character in trans/ is inside the subset cmaps
  mk_fonts_book.py          three renamed subsets for route A
  mk_fonts_dual.py          three renamed subsets for the facing edition
  build_book.py             A4 reflow builder (text writer, justify, TOC, bookmarks)
  build_dual.py             facing-edition builder (columns, pgnum table, note page)
  qa.py                     fonts / page numbers / bookmarks / image overlap / renders
  deliver.py                two-engine verification + atomic replace + source transcript
references/
  pipeline.md               layout.json schema, extraction recipes, build constants, QA maths
  pitfalls.md               30 failure modes from real runs, with the fixes
  glossary-template.md      do-not-translate list, term table, transliteration rules
assets/
  guide_template.md         translator brief
  brief_template.md         unit dispatch brief
  units_template.json       533-page unit plan sample
```

## Requirements

```bash
python -m pip install pymupdf fonttools pypdfium2
```

- Python 3.10+
- CJK font for the body face: `msyh.ttc` on Windows is the default; elsewhere pass
  `--fonts-dir` / set `MAGIC_FONTS_DIR`, or set `fonts` in `book.json`/`meta.json`.
- Latin display faces default to `timesbd.ttf` / `times.ttf`.

## Quickstart — route B/C (scanned book)

```bash
python scripts/classify_pdf.py "books/some-book.pdf"          # 0. decide the route
python scripts/prep_dual.py "books/some-book.pdf" work/proj   # 1. page images + meta.json
# 2. the agent reads pages/pNNNN.jpg and writes src/pNNNN.txt (never the old OCR layer)
# 3. the agent writes trans/pNNNN.txt, same line structure, same count
python scripts/check_dual.py work/proj                        # 4. per-page gate
python scripts/mk_fonts_dual.py work/proj                     # 5. three renamed subsets
python scripts/glyphchk.py work/proj                          # 6. no missing glyph
python scripts/build_dual.py work/proj                        # 7. build
python scripts/qa.py work/proj --kind dual                    # 8. structural QA
python scripts/deliver.py work/proj --kind dual --name "书名 对照版" --dest deliver
```

## Quickstart — route A (vector text)

```bash
python scripts/classify_pdf.py "books/some-book.pdf"
# write work/proj/extract.py once for this book (recipe in references/pipeline.md §1.2),
# producing layout.json + src/pNNNN.json + chunks/
python scripts/check_book.py work/proj
python scripts/mk_fonts_book.py work/proj
python scripts/build_book.py work/proj
python scripts/qa.py work/proj --kind book
python scripts/deliver.py work/proj --kind book --name "书名 中文版" --dest deliver
```

There is deliberately no shipped `extract.py`: running heads, columns and figure rules differ per book, and a generic extractor is how you get 263 upside-down figures and paragraphs sitting on chapter titles. `references/pipeline.md` gives the recipe and the assertions.

## Big books

A 500-page scan does not fit one context window. Split it:

```bash
python scripts/split_units.py work/proj/units.json --force   # units + UNITS.md + units.tsv
# dispatch 7 pages per slice using assets/brief_template.md
python scripts/check_dual.py work/proj/U01                   # after every slice
python scripts/merge_units.py work/proj --status             # accounting: 3/3 pages, 100%
python scripts/unit_qa.py work/proj U01                      # deep gate per unit
python scripts/merge_units.py work/proj                      # merge into book level
```

`units.json` is the source of truth for page ranges; `merge_units.py --status` is how you catch a translator who stopped at page 37 of 43.

## Design decisions worth copying

1. **Relative font size decides headings, never a constant.** A fixed `10.3pt` threshold once demoted italic body text and promoted captions.
2. **Visual transcription, not OCR.** For B/C books the old text layer is a trap: a "classify line then drop" heuristic deleted 581 lines across 329 pages. The page image is the only evidence; the model rewrites it.
3. **Page images come from one door.** `extract_pages.py` renders with `get_pixmap` and aborts when >30% of pages are mostly dark — that is how you catch a whole-book inverted ImageMask scan instead of shipping a black PDF.
4. **Three faces, renamed, or fail.** Readers substitute by name, so subsets are renamed (`HVBook CN`, `Book Head`, …) and QA fails if a fourth face appears (a fallback means a missing glyph).
5. **Page numbers: a table beats an offset.** Unnumbered front matter makes `printed = pdf + k` a lie; `pgnum.tsv` maps PDF page → printed page and QA accepts increasing (not necessarily contiguous) numbers.
6. **Never write the deliverable directly.** Build into `out/`, verify with two engines, then `os.replace`.

## Quality gates

- route matches the book, and the human eyeballed TOC / chapter first pages / figure pages / last page
- two engines agree on page count; no zero-byte pages
- font count equals the design (3 for A and B/C; 0 only for an all-outline build)
- figure orientation checked with an 8-dihedral diff, not by eye
- ≥8 rendered spot-checks (A) / ≥10 (facing edition)
- TOC page numbers match the body; bookmarks land on the right pages; page numbers never on the back cover
- no ASCII quotes, no `**`/`|`/bullet residue, no OCR garbage
- scanned books: page pairing + coverage (paragraph counts, zh/en length ratio)
- deliver folder free of temp files

## 中文简介

这是一个把**魔术书 / 魔术杂志 PDF** 做成**中文版**的 Agent Skill，两条路线：

- **A 类矢量文字书** → A4 整栏重排（相对字号判标题、8 朝向校验插图、TextWriter 批量写、目录/书签/页码重建）
- **B/C 类扫描书** → **左译文 / 右原页**对照版（模型看图逐页重写，不用旧 OCR 层；三字体子集；页配对与覆盖率校验；单元化派工支持 500 页大书）
- **杂志模式** → 派工前先做内容地图并按 A/B/C/D 分级：教学/特稿/专栏/报道全译，广告只做中文摘要（产品/效果/价格/商家），封面/索引/订阅与代理名单保留原页；`grades.tsv` 让校验脚本对摘要页豁免字符比

所有事故都写进了 `references/pitfalls.md`：整本反相扫描、263 张图倒置、581 行正文被启发式删掉、字体回退成第 4 个字面、页码画到封底、BOM 与 GBK 控制台乱码……

## License

MIT — see [LICENSE](LICENSE).
