# -*- coding: utf-8 -*-
r"""Classify magic-book PDFs as A / B / C and estimate the workload.

    python classify_pdf.py --books "<books dir>"              # every PDF in the folder
    python classify_pdf.py "<books dir>/Some Book.pdf"        # only the given files
    python classify_pdf.py --books "<books>" --all            # books + delivered folder

Why it matters: route A (vector text -> A4 reflow) and route B/C (scanned ->
visual transcription + facing-page edition) share almost no code, so a wrong
classification wastes the whole job.

Decision signals (sampled pages + whole-book text stats):
  A  real text layer: no full-page scans, visible text, normal font table
  B  scanned page + hidden text layer (OCR sandwich): full-page images + text
  C  image only: full-page images, (almost) no text

Output: classify_report.txt (UTF-8, human report) + classify_report.json in --out.
"""
import argparse
import io
import json
import math
import os
import re
import sys
import unicodedata

import pymupdf

ZH_PER_EN = 0.55           # english chars -> chinese chars (empirical)
ZH_PER_PAGE = 1400.0       # chinese chars that fit on one A4 page
AGENT_RATE = 120000.0      # english chars one translator handles per hour
MAX_AGENTS = 7
FULLPAGE_COVER = 0.55      # image covering more than this share counts as full page


def _utf8_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def sample_pages(n, limit=60):
    if n <= limit:
        return list(range(n))
    step = n / float(limit)
    idx = sorted({int(i * step) for i in range(limit)})
    for extra in (0, n - 2, n - 1):
        if 0 <= extra < n and extra not in idx:
            idx.append(extra)
    return sorted(idx)


def clean_ratio(text):
    toks = re.findall(r"[A-Za-z][A-Za-z']*", text)
    if not toks:
        return 0.0
    weird = sum(1 for t in toks if re.search(r"[|;<>\[\]{}^`~\\]", t))
    return max(0.0, (len(toks) - weird) / float(len(toks)))


def page_stats(doc, i):
    page = doc[i]
    rect = page.rect
    area = max(1.0, rect.width * rect.height)
    text = page.get_text("text") or ""
    chars = sum(1 for c in text if c.isalnum())

    invis = vis = 0
    try:
        for sp in page.get_texttrace():
            cnt = len(sp.get("chars", ()))
            if sp.get("type") == 3:
                invis += cnt
            else:
                vis += cnt
    except Exception:
        pass

    img_boxes = []
    cover = 0.0
    try:
        for info in page.get_image_info():
            b = pymupdf.Rect(info["bbox"]) & rect
            if b.is_empty:
                continue
            img_boxes.append(b)
            cover += (b.width * b.height) / area
    except Exception:
        pass

    # how much text sits underneath a full-page image (invisible to the eye)
    text_area = 0.0
    hidden_area = 0.0
    try:
        for b in page.get_text("blocks"):
            tb = pymupdf.Rect(b[:4]) & rect
            if tb.is_empty:
                continue
            text_area += tb.width * tb.height
            for ib in img_boxes:
                inter = tb & ib
                if not inter.is_empty:
                    hidden_area += inter.width * inter.height
    except Exception:
        pass
    hidden = hidden_area / text_area if text_area > 0 else 0.0

    fonts = {f[3] for f in page.get_fonts()}
    return dict(page=i + 1, chars=chars, invis=invis, vis=vis,
                cover=min(1.0, cover), hidden=min(1.0, hidden),
                nimg=len(img_boxes), fonts=fonts,
                size=(round(rect.width, 1), round(rect.height, 1)))


def classify_book(path):
    doc = pymupdf.open(path)
    try:
        n = doc.page_count
        idxs = sample_pages(n)
        stats = [page_stats(doc, i) for i in idxs]

        total_chars = body_pages = empty_pages = 0
        for i in range(n):
            t = doc[i].get_text("text") or ""
            c = sum(1 for ch in t if ch.isalnum())
            total_chars += c
            if c >= 200:
                body_pages += 1
            if c < 20:
                empty_pages += 1

        s = stats
        fullpage_ratio = sum(1 for x in s if x["cover"] >= FULLPAGE_COVER) / float(len(s))
        invis_ratio = sum(x["invis"] for x in s) / float(max(1, sum(x["invis"] + x["vis"] for x in s)))
        hidden_ratio = sum(x["hidden"] for x in s) / float(len(s))
        avg_chars = total_chars / float(max(1, n))
        fonts = set()
        for x in s:
            fonts |= x["fonts"]
        glyphless = any("glyphless" in f.lower() for f in fonts)
        sizes = {}
        for x in s:
            sizes[x["size"]] = sizes.get(x["size"], 0) + 1
        rotations = sum(1 for i in idxs if doc[i].rotation)

        if fullpage_ratio >= 0.5:
            cls = "B" if avg_chars >= 200 else "C"
        elif avg_chars >= 300 and invis_ratio < 0.2:
            cls = "A"
        elif avg_chars >= 300:
            cls = "B"
        else:
            cls = "C"

        note = []
        if cls == "B":
            if invis_ratio >= 0.4:
                note.append("文字层不可见（render mode 3，典型 OCR 三明治）")
            elif hidden_ratio >= 0.5:
                note.append("文字被整页扫描图压住（视觉上不可见）")
            elif invis_ratio == 0:
                note.append("文字层可见（扫描页上叠了可选中文字）")
        if glyphless:
            note.append("字体表含 GlyphLessFont")
        if cls == "C":
            if len(fonts) == 0 and total_chars == 0:
                note.append("无字体表、抽不到文字：矢量轮廓或纯图像页，只能看图转写")
            elif fullpage_ratio < 0.9:
                note.append("整页图比例只有 %.0f%%（混合版式，逐页判读）" % (fullpage_ratio * 100))
        if cls == "B" and fullpage_ratio < 0.9:
            note.append("有 %.0f%% 的页不是整页扫描（混合版式）" % ((1 - fullpage_ratio) * 100))
        if rotations:
            note.append("%d 页为旋转页" % rotations)

        en_chars = total_chars
        est_body = body_pages
        if cls == "C" and en_chars < n * 100:
            # image-only book: estimate 2000 english chars on 85% of the pages
            est_body = int(n * 0.85)
            en_chars = int(est_body * 2000)
            note.append("估算值：尚未转写，按 85% 页数 × 2000 字符/页 折算")
        zh_chars = int(en_chars * ZH_PER_EN)
        out_pages = int(math.ceil(zh_chars / ZH_PER_PAGE)) + 6
        agents = max(1, min(MAX_AGENTS, int(math.ceil(en_chars / AGENT_RATE))))
        wall_hours = en_chars / AGENT_RATE / agents + 0.7
        build_hours = 0.5 + out_pages / 400.0

        return dict(
            path=path, name=os.path.basename(path), pages=n,
            size_mb=round(os.path.getsize(path) / 1048576.0, 1),
            cls=cls, notes=note,
            producer=(doc.metadata or {}).get("producer") or "",
            creator=(doc.metadata or {}).get("creator") or "",
            avg_chars=round(avg_chars, 1), total_chars=total_chars,
            body_pages=body_pages, empty_pages=empty_pages,
            fullpage_ratio=round(fullpage_ratio, 2),
            invis_ratio=round(invis_ratio, 2),
            hidden_ratio=round(hidden_ratio, 2),
            glyphless=glyphless,
            fonts=sorted(fonts)[:8], n_fonts=len(fonts),
            page_sizes=len(sizes), rotations=rotations,
            zh_chars=zh_chars, out_pages=out_pages,
            est_body=est_body, en_chars=en_chars,
            agents=agents, wall_hours=round(wall_hours, 1),
            build_hours=round(build_hours, 1),
            clean=round(clean_ratio(" ".join(doc[i].get_text("text")[:4000]
                                            for i in idxs[:10])), 2),
        )
    finally:
        doc.close()


ROUTE = {
    "A": "文字层提取（标题/段落/插图 100% 可判定）→ 原页擦除 → A4 整栏重排；插图用内嵌 image 原像素，"
         "并逐张做方向校验。质量上限最高。",
    "B": "200dpi 页图 → 多模态视觉逐页转写 → 翻译 → 左译文/右原页对照版。"
         "禁止用旧 OCR 层按行判类（Al Baker 丢掉 581 行 / 329 页）。",
    "C": "同 B：纯图像书没有可用文字层，只能逐页看图转写 → 翻译 → 对照版。",
}
RISK = {
    "A": "低。重点检查字体嵌入/回退、插图方向与数量。",
    "B": "中高：标题层级与插图边界只能看图判断；旧 OCR 层会整行丢正文，必须视觉转写 + 渲染抽检。",
    "C": "高：无文字层可对照，转写质量决定一切；装饰标题、手写、老杂志广告页需人工复核。",
}
GO = {
    "A": "直接接。这是 Tarbell/Slydini 那种质量路线。",
    "B": "可接，但必须视觉转写 + 对照版，且交付时附原文转写纯文本供用户校对。",
    "C": "可接，成本最高（转写=翻译的一半工作量），先跑 20 页给用户验收口径再全量。",
}


def fmt_one(r):
    lines = ["=" * 78, r["name"], "-" * 78]
    lines.append("路径        : %s" % r["path"])
    lines.append("页数 / 体积 : %d 页 / %.1f MB" % (r["pages"], r["size_mb"]))
    lines.append("Producer    : %s | Creator: %s" % (r["producer"][:40], r["creator"][:40]))
    lines.append("字体        : %d 个；样例 %s" % (r["n_fonts"], "、".join(r["fonts"][:5])))
    lines.append("页面尺寸种类: %d 种；旋转页: %d" % (r["page_sizes"], r["rotations"]))
    lines.append("文字        : 平均 %.0f 字符/页，全书 %d 字符；有正文页 %d，空页 %d" % (
        r["avg_chars"], r["total_chars"], r["body_pages"], r["empty_pages"]))
    lines.append("整页大图比例: %.0f%%；不可见文字: %.0f%%；文字被图压住: %.0f%%；词形干净度: %.2f" % (
        r["fullpage_ratio"] * 100, r["invis_ratio"] * 100,
        r["hidden_ratio"] * 100, r["clean"]))
    lines.append(">>> 判定类别: %s 类%s" % (
        r["cls"], ("（" + "；".join(r["notes"]) + "）") if r["notes"] else ""))
    lines.append(">>> 建议路线: %s" % ROUTE[r["cls"]])
    lines.append(">>> 质量风险: %s" % RISK[r["cls"]])
    lines.append(">>> 接单建议: %s" % GO[r["cls"]])
    lines.append(">>> 工作量预估: 需翻译 %d 页 / %d 英文字符 ≈ %d 中文字；成品约 %d 页 A4；"
                 "%d 名译员并行约 %.1f 小时 + 构建 QA 约 %.1f 小时"
                 % (r.get("est_body", r["body_pages"]), r.get("en_chars", r["total_chars"]),
                    r["zh_chars"], r["out_pages"], r["agents"], r["wall_hours"], r["build_hours"]))
    return "\n".join(lines)


def collect_files(args):
    files = []
    if args.all:
        for d in (args.books, args.deliver):
            if d and os.path.isdir(d):
                files += [os.path.join(d, f) for f in sorted(os.listdir(d))
                          if f.lower().endswith(".pdf")]
    if args.files:
        files += [os.path.abspath(f) for f in args.files]
    if not files and args.books:
        if not os.path.isdir(args.books):
            raise SystemExit("books dir not found: %s" % args.books)
        files = [os.path.join(args.books, f) for f in sorted(os.listdir(args.books))
                 if f.lower().endswith(".pdf")]
    return files


def main(argv=None):
    _utf8_stdout()
    ap = argparse.ArgumentParser(
        prog="classify_pdf.py",
        description="Classify magic-book PDFs as A/B/C and estimate translation workload.")
    ap.add_argument("files", nargs="*", help="specific PDF files to inspect")
    ap.add_argument("--books", default=os.environ.get("MAGIC_BOOKS_DIR", "books"),
                    help="folder holding source PDFs (default: env MAGIC_BOOKS_DIR or ./books)")
    ap.add_argument("--deliver", default=os.environ.get("MAGIC_DELIVER_DIR", ""),
                    help="delivered-PDF folder, only used with --all")
    ap.add_argument("--all", action="store_true", help="scan books/ and the delivered folder too")
    ap.add_argument("--out", default=os.getcwd(), help="where to write classify_report.*")
    ap.add_argument("--json", default=None, help="explicit path for the JSON report")
    args = ap.parse_args(argv)

    files = collect_files(args)
    if not files:
        raise SystemExit("no PDF found (pass files, or --books <dir>)")

    out, rows = [], []
    failed = 0
    for p in files:
        if not os.path.exists(p):
            print("!! missing: %s" % p)
            failed += 1
            continue
        try:
            r = classify_book(p)
        except Exception as e:  # noqa: BLE001 - one bad file must not stop the batch
            out.append("!! %s 读取失败: %s" % (os.path.basename(p), e))
            failed += 1
            continue
        rows.append(r)
        out.append(fmt_one(r))
        print("%-46s %-2s pages=%-5d chars=%-8d fullpage=%.2f invis=%.2f hidden=%.2f"
              % (r["name"][:44], r["cls"], r["pages"], r["total_chars"],
                 r["fullpage_ratio"], r["invis_ratio"], r["hidden_ratio"]))

    os.makedirs(args.out, exist_ok=True)
    txt = os.path.join(args.out, "classify_report.txt")
    js = args.json or os.path.join(args.out, "classify_report.json")
    io.open(txt, "w", encoding="utf-8").write("\n\n".join(out) + "\n")
    io.open(js, "w", encoding="utf-8").write(json.dumps(rows, ensure_ascii=False, indent=1))
    print("\nreport -> %s" % txt)
    print("json   -> %s" % js)
    return 1 if failed and not rows else 0


if __name__ == "__main__":
    sys.exit(main())
