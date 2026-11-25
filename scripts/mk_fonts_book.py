# -*- coding: utf-8 -*-
r"""Rebuild the three subset fonts a route-A book needs, from the real text.

    python mk_fonts_book.py "<proj>" --fonts-dir "<font-dir>"

Why after every translation change: the subset is cut from the characters that
exist *at build time*. Edit trans/*.txt later without re-running this and the
reader silently falls back to a system font (or shows tofu), so the built PDF
carries a 4th font. QA asserts exactly three.

Outputs <proj>/fonts/:
  HVBook.ttf  family "HVBook CN"          - body CJK + punctuation (msyh.ttc)
  Head.ttf    family "Book Head"          - bold latin headings (timesbd.ttf)
  HeadReg.ttf family "Book Head Regular"  - regular latin (times.ttf)

The families are RENAMED on purpose: an embedded font named "Microsoft YaHei"
makes some readers substitute their own copy, which reintroduces missing glyphs.
"""
import argparse
import glob
import io
import json
import logging
import os
import sys

from fontTools import subset
from fontTools.ttLib import TTFont, TTCollection

# fontTools chats on stderr about tables it will not subset (MERG, meta, ...);
# harmless, but it looks like a failure in a terminal and confuses translators.
logging.getLogger("fontTools").setLevel(logging.ERROR)

DEPENDENCY_NOTE = "requires fontTools (pip install fonttools)"

# fixed strings the builder itself draws (front matter, labels, footers, TOC)
CN_BASE = (
    "第页共目录前言序说明图注中文版附录索引后记致谢版权原作者译者出版"
    "本章节目次上下册卷部篇"
    "方法效果准备表演手法评论注意要求道具秘密建议备注提示警告附注"
    "年月日版次印发定价版权所有不得转载侵权必究"
    "本为重排阅读习惯断行随保留英文魔术术语"
    "０１２３４５６７８９"
    "—…、。，；：？！“”‘’（）《》〈〉【】·～"
)
EN_BASE = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    "0123456789.,;:!?'\"()[]{}<>/\\|&@#%*+-=_~^$` \t"
    "–—‘’“”…•·×÷≤≥±°§¶†‡"
)
# Default front-matter note drawn by build_book.py. Keep in sync with
# build_book.NOTE_DEFAULT (or set "note_text" in book.json, which is read below).
NOTE_BASE = ("说明：本书为中文重排版，正文按中文阅读习惯重新断行，图注随图，"
             "章标题保留英文原文，魔术术语保留英文。")
NAME_IDS = (1, 3, 4, 6, 16, 17, 21, 22, 25)

FONTS = {
    "body": dict(src="msyh.ttc", face=0, out="HVBook.ttf",
                 family="HVBook CN", sub="Regular", kind="cjk"),
    "head": dict(src="timesbd.ttf", face=0, out="Head.ttf",
                 family="Book Head", sub="Bold", kind="latin"),
    "headr": dict(src="times.ttf", face=0, out="HeadReg.ttf",
                  family="Book Head Regular", sub="Regular", kind="latin"),
}


def _utf8_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def fonts_dir_from(args):
    for cand in (args.fonts_dir, os.environ.get("MAGIC_FONTS_DIR"),
                 os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")):
        if cand and os.path.isdir(cand):
            return cand
    raise SystemExit("font directory not found; pass --fonts-dir <dir>")


def collect_text(proj, book_cfg):
    chunks = [CN_BASE, NOTE_BASE, EN_BASE, "0123456789"]
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        # same folder: keep the field-label defaults in one place
        sys.dont_write_bytecode = True      # keep scripts/ free of __pycache__
        import build_book
        chunks.extend(build_book.LABEL_ZH.values())
    except Exception:
        pass
    for key in ("title_cn", "title_en", "author", "subtitle", "meta_title",
                "publisher", "series", "note", "note_text"):
        val = book_cfg.get(key)
        if isinstance(val, str):
            chunks.append(val)
    for key, val in (book_cfg.get("chap_labels") or {}).items():
        chunks.append(str(key))
        chunks.append(str(val))
    for page, label in (book_cfg.get("parts") or []):
        chunks.append(str(label))
    # label_map values are drawn as field labels (效果：/方法：…)
    for val in (book_cfg.get("label_map") or {}).values():
        chunks.append(str(val))
    for path in sorted(glob.glob(os.path.join(proj, "trans", "p*.txt"))):
        with io.open(path, encoding="utf-8", errors="replace") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                if ln.startswith("["):
                    pos = ln.find("]")
                    if pos > 0:
                        ln = ln[pos + 1:]
                chunks.append(ln)
    layout_path = os.path.join(proj, "layout.json")
    if os.path.exists(layout_path):
        try:
            with io.open(layout_path, encoding="utf-8") as f:
                layout = json.load(f)
            for page in layout.get("pages", []):
                for p in page.get("paras", []):
                    if p.get("kind") in ("figlabel", "label") and p.get("text"):
                        chunks.append(p["text"])
                for fig in page.get("figs", []):
                    if fig.get("caption"):
                        chunks.append(fig["caption"])
        except Exception:
            pass
    return "".join(chunks)


def load_source(path, face=0):
    if path.lower().endswith((".ttc", ".otc")):
        coll = TTCollection(path, lazy=False)
        return coll.fonts[face]
    return TTFont(path, lazy=False)


def rename(font, family, subfamily):
    full = family if subfamily in ("Regular", "") else "%s %s" % (family, subfamily)
    ps = full.replace(" ", "")
    values = {
        1: family, 2: subfamily,
        3: "%s;%s;1.0" % (ps, family),
        4: full, 6: ps,
        16: family, 17: subfamily,
        21: family, 22: subfamily, 25: ps,
    }
    for rec in list(font["name"].names):
        if rec.nameID in values and rec.platformID in (1, 3):
            try:
                rec.string = values[rec.nameID]
            except Exception:
                rec.string = values[rec.nameID].encode("utf-16-be")
    if "CFF " in font:
        pass
    return font


def subset_font(src_path, out_path, text, family, subfamily, face=0, kind="cjk"):
    font = load_source(src_path, face)
    cmap = font.getBestCmap() or {}
    chars, missing = [], set()
    seen = set()
    for ch in text:
        if ch in seen:
            continue
        seen.add(ch)
        o = ord(ch)
        if o == 0xFFFD or o < 0x20:
            continue                      # controls are never glyphs
        if ch.isspace():
            if o in cmap:
                chars.append(ch)          # keep space: missing it makes TextWriter
            continue                      # pull in a fallback face for every gap
        if o >= 0x2E80 and kind == "latin":
            continue                      # CJK in a latin face is expected, not a fault
        if o in cmap:
            chars.append(ch)
        else:
            missing.add(ch)
    if not chars:
        raise SystemExit("nothing to subset for %s" % src_path)

    opts = subset.Options()
    opts.name_IDs = ["*"]
    opts.name_legacy = True
    opts.name_languages = ["*"]
    opts.notdef_outline = True
    opts.recalc_bounds = True
    opts.drop_tables += ["DSIG"]
    opts.layout_features = ["*"]
    opts.hinting = False
    subsetter = subset.Subsetter(opts)
    subsetter.populate(text="".join(chars))
    subsetter.subset(font)
    rename(font, family, subfamily)
    font.save(out_path)
    font.close()
    return len(chars), sorted(missing)


def write_manifest(path, entries):
    lines = ["# font manifest: family | glyphs | file"]
    for e in entries:
        lines.append("%s | %d | %s" % (e["family"], e["glyphs"], e["file"]))
    io.open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")


def main(argv=None):
    _utf8_stdout()
    ap = argparse.ArgumentParser(
        prog="mk_fonts_book.py",
        description="Subset + rename the three fonts used by build_book.py.")
    ap.add_argument("proj", nargs="?", default=".", help="project directory")
    ap.add_argument("--fonts-dir", default=None,
                    help="where msyh.ttc / times.ttf / timesbd.ttf live "
                         "(default: env MAGIC_FONTS_DIR, else %%WINDIR%%\\Fonts)")
    ap.add_argument("--out-dir", default=None, help="output dir (default <proj>/fonts)")
    ap.add_argument("--book", default=None, help="book config json (default <proj>/book.json)")
    args = ap.parse_args(argv)

    proj = os.path.abspath(args.proj)
    if not os.path.isdir(os.path.join(proj, "trans")):
        raise SystemExit("no trans/ in %s - wrong project dir?" % proj)
    fdir = fonts_dir_from(args)
    out_dir = args.out_dir or os.path.join(proj, "fonts")
    os.makedirs(out_dir, exist_ok=True)

    book_cfg = {}
    cfg_path = args.book or os.path.join(proj, "book.json")
    if os.path.exists(cfg_path):
        with io.open(cfg_path, encoding="utf-8") as f:
            book_cfg = json.load(f)
    text = collect_text(proj, book_cfg)
    print("sources : %s" % fdir)
    print("text    : %d distinct characters from trans/ + config" % len(set(text)))

    entries, problems = [], []
    for key in ("body", "head", "headr"):
        spec = FONTS[key]
        src = os.path.join(fdir, spec["src"])
        if not os.path.exists(src):
            raise SystemExit("missing source font: %s" % src)
        out = os.path.join(out_dir, spec["out"])
        glyphs, missing = subset_font(src, out, text, spec["family"], spec["sub"],
                                      spec["face"], spec["kind"])
        size = os.path.getsize(out) / 1024.0
        entries.append(dict(key=key, family=spec["family"], glyphs=glyphs,
                            file=spec["out"], size_kb=round(size, 1), missing=missing))
        print("%-6s %-18s %5d glyphs  %7.1f KB  -> %s"
              % (key, spec["family"], glyphs, size, spec["out"]))
        if missing:
            sample = "".join(x for x in missing if x.strip())[:60]
            problems.append("%s is missing %d char(s): %s" % (spec["src"], len(missing), sample))
            print("  !! %d char(s) not in %s: %s" % (len(missing), spec["src"], sample))

    write_manifest(os.path.join(out_dir, "FONTS.txt"), entries)
    total = sum(e["size_kb"] for e in entries)
    print("\nthree fonts ready, %.1f KB total -> %s" % (total, out_dir))
    print("NOTE: rerun this after ANY change under trans/, or the build will fall back")
    if problems:
        print("\nWARNINGS")
        for p in problems:
            print(" - " + p)
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
