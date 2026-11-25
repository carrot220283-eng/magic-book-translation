# -*- coding: utf-8 -*-
r"""Rebuild the three subset fonts of a facing-edition project.

    python mk_fonts_dual.py "<proj>" --fonts-dir "<font-dir>"

Outputs <proj>/fonts/:
  HV.ttf      family "DualBook CN"          body CJK (msyh.ttc)
  Head.ttf    family "Dual Head"            bold latin (timesbd.ttf)
  HeadReg.ttf family "Dual Head Regular"    regular latin (times.ttf)

Rerun after ANY change under trans/ or in meta.json: the footer strings
("原书第 N 页 · 译文") are baked into the subset, so a stale subset silently
falls back to a system font and the PDF ends up with a 4th font.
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

# fontTools complains about tables it will not subset (MERG, meta, ...); harmless.
logging.getLogger("fontTools").setLevel(logging.ERROR)

CN_BASE = (
    "原书第页译文说明每一页左侧为中文右侧同一扫描图对照版保留原图未翻译目录目次"
    "前言序后记附录索引致谢版权作者译者出版年月日"
    "封面整页图原书目录说明页"
    "０１２３４５６７８９—…、。，；：？！“”‘’（）《》【】·～"
)
EN_BASE = ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
           "0123456789.,;:!?'\"()[]<>/\\|&@#%*+-=_~^$` \t"
           "–—‘’“”…•·"
           )
# note page drawn by build_dual.py; keep in sync with build_dual.NOTE_DEFAULT
NOTE_BASE = ("说明：每一页左侧为中文译文，右侧为同一页的原书扫描图。译文中的章节标题、"
             "魔术术语、人名与书名保留英文原文；影印件页与整页插图保留原图，不另作翻译。")

FONTS = {
    "body": dict(src="msyh.ttc", face=0, out="HV.ttf",
                 family="DualBook CN", sub="Regular", kind="cjk"),
    "head": dict(src="timesbd.ttf", face=0, out="Head.ttf",
                 family="Dual Head", sub="Bold", kind="latin"),
    "headr": dict(src="times.ttf", face=0, out="HeadReg.ttf",
                  family="Dual Head Regular", sub="Regular", kind="latin"),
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


def collect_text(proj, meta):
    chunks = [CN_BASE, NOTE_BASE, EN_BASE]
    for key in ("title_cn", "title_en", "author", "subtitle", "note"):
        if isinstance(meta.get(key), str):
            chunks.append(meta[key])
    for path in sorted(glob.glob(os.path.join(proj, "trans", "p*.txt"))):
        with io.open(path, encoding="utf-8", errors="replace") as f:
            chunks.append(f.read())
    return "".join(chunks)


def load_source(path, face=0):
    if path.lower().endswith((".ttc", ".otc")):
        return TTCollection(path, lazy=False).fonts[face]
    return TTFont(path, lazy=False)


def rename(font, family, subfamily):
    full = family if subfamily in ("Regular", "") else "%s %s" % (family, subfamily)
    ps = full.replace(" ", "")
    values = {1: family, 2: subfamily, 3: "%s;%s;1.0" % (ps, family), 4: full,
              6: ps, 16: family, 17: subfamily, 21: family, 22: subfamily, 25: ps}
    for rec in list(font["name"].names):
        if rec.nameID in values and rec.platformID in (1, 3):
            try:
                rec.string = values[rec.nameID]
            except Exception:
                rec.string = values[rec.nameID].encode("utf-16-be")


def subset_font(src_path, out_path, text, family, subfamily, face=0, kind="cjk"):
    font = load_source(src_path, face)
    cmap = font.getBestCmap() or {}
    chars, missing, seen = [], set(), set()
    for ch in text:
        if ch in seen:
            continue
        seen.add(ch)
        o = ord(ch)
        if o == 0xFFFD or o < 0x20:
            continue
        if ch.isspace():
            if o in cmap:
                chars.append(ch)      # a subset without space makes TextWriter
            continue                  # fall back to a system face on every gap
        if o >= 0x2E80 and kind == "latin":
            continue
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
    opts.hinting = False
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(chars))
    sub.subset(font)
    rename(font, family, subfamily)
    font.save(out_path)
    font.close()
    return len(chars), sorted(missing)


def main(argv=None):
    _utf8_stdout()
    ap = argparse.ArgumentParser(
        prog="mk_fonts_dual.py",
        description="Subset + rename the three fonts used by build_dual.py.")
    ap.add_argument("proj", nargs="?", default=".", help="project dir")
    ap.add_argument("--fonts-dir", default=None,
                    help="source fonts dir (default: env MAGIC_FONTS_DIR, else %%WINDIR%%\\Fonts)")
    ap.add_argument("--out-dir", default=None, help="output dir (default <proj>/fonts)")
    args = ap.parse_args(argv)

    proj = os.path.abspath(args.proj)
    if not os.path.isdir(os.path.join(proj, "trans")):
        raise SystemExit("no trans/ in %s" % proj)
    meta_path = os.path.join(proj, "meta.json")
    meta = {}
    if os.path.exists(meta_path):
        with io.open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
    fdir = fonts_dir_from(args)
    out_dir = args.out_dir or os.path.join(proj, "fonts")
    os.makedirs(out_dir, exist_ok=True)
    text = collect_text(proj, meta)
    print("sources : %s" % fdir)
    print("text    : %d distinct characters" % len(set(text)))

    problems, total = [], 0.0
    for key in ("body", "head", "headr"):
        spec = FONTS[key]
        src = os.path.join(fdir, spec["src"])
        if not os.path.exists(src):
            raise SystemExit("missing source font: %s" % src)
        out = os.path.join(out_dir, spec["out"])
        glyphs, missing = subset_font(src, out, text, spec["family"], spec["sub"],
                                      spec["face"], spec["kind"])
        kb = os.path.getsize(out) / 1024.0
        total += kb
        print("%-6s %-20s %5d glyphs %8.1f KB -> %s"
              % (key, spec["family"], glyphs, kb, spec["out"]))
        if missing:
            problems.append("%s missing %d char(s): %s"
                            % (spec["src"], len(missing),
                               "".join(x for x in missing if x.strip())[:40]))
    print("\nthree fonts ready, %.1f KB -> %s" % (total, out_dir))
    for p in problems:
        print("WARN " + p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
