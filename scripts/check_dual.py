# -*- coding: utf-8 -*-
r"""Check the facing-edition project page by page (src/ vs trans/).

The source folder is `src/`: the transcription of the scanned page, produced by
a vision model reading pages/pNNNN.jpg - not by an OCR engine. Older projects
kept the same files in `ocr/`, which is still accepted.

    python check_dual.py "<proj>"                # all pages
    python check_dual.py "<proj>" --pages 1-30
    python check_dual.py "<proj>" --strict

Rules enforced:
  * every pages/pNNNN.jpg has both src/pNNNN.txt and trans/pNNNN.txt
  * identical number of non-empty lines (the build pairs them 1:1)
  * identical marker structure: a `##`/`#`/`[FIG]`/`[NOTE]` line in src must be
    the same marker at the same index in trans
  * no ASCII double quotes in the translation; “ ” balanced
  * a body line still mostly latin while the Chinese is tiny = probably untranslated
  * zh/en character ratio per page within 0.35-0.75 (too low = dropped text)

Magazine grading (optional): if <proj>/grades.tsv exists (one `page<TAB>grade`
per line, grade in A/B/C/D; see SKILL.md section 2.5), C pages (advertisement
summaries) and D pages (retained original pages) are exempt from the ratio and
probably-untranslated checks -- a summary is legitimately far shorter than the
ad copy it replaces. Line/marker/quote/exotic-character checks still apply.
Without grades.tsv the behaviour is exactly the book behaviour above.

Exit 1 when a page fails, so a translator can loop with it every 5-10 pages.
Report -> <proj>/_check_dual.txt.
"""
import argparse
import io
import os
import re
import sys

RATIO_LO, RATIO_HI = 0.35, 0.75
MARK_RE = re.compile(r"^(\s*)(#{1,3}|\[FIG\]|\[NOTE\]|\[FACSIMILE\]|\[\?\])\s*")
# Characters that are not in the subset fonts and force a system fallback
# (see references/pitfalls.md): fractions, superscripts, bullets, card suits,
# latin ligatures. Half-width quotes are allowed only as “ ” ’.
EXOTIC = set("\u00bd\u00bc\u00be\u00b2\u00b3\u00b9\u2022"
             "\u2660\u2661\u2662\u2663\u2664\u2665\u2666\u2667"
             "\ufb00\ufb01\ufb02\ufb03\ufb04\ufb05\ufb06")


def has_cjk(text):
    return any("\u4e00" <= c <= "\u9fff" for c in text)


def src_dir(proj):
    """`src/` is the transcription folder; `ocr/` is the legacy name."""
    new = os.path.join(proj, "src")
    if os.path.isdir(new):
        return new
    return os.path.join(proj, "ocr")


def src_label(proj):
    return "src" if os.path.basename(src_dir(proj)) == "src" else "ocr"


def _utf8_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def cjk_lat(text):
    cjk = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
    lat = sum(1 for c in text if ("a" <= c.lower() <= "z"))
    return cjk, lat


def marker(line):
    m = MARK_RE.match(line)
    return m.group(2) if m else ""


def read_lines(path):
    with io.open(path, encoding="utf-8", errors="replace") as f:
        raw = f.read()
    bom = raw.startswith("\ufeff")
    lines = [ln.rstrip("\r") for ln in raw.lstrip("\ufeff").split("\n")]
    return lines, bom


def nonempty(lines):
    return [ln for ln in lines if ln.strip()]


def parse_pages(spec, valid):
    if not spec:
        return sorted(valid)
    keep = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            keep |= {p for p in valid if int(a) <= p <= int(b)}
        else:
            keep.add(int(part))
    return sorted(keep)


def load_grades(proj):
    """Optional magazine content grades: <proj>/grades.tsv, page<TAB>A|B|C|D."""
    path = os.path.join(proj, "grades.tsv")
    grades = {}
    if not os.path.exists(path):
        return grades
    with io.open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            parts = raw.strip().split()
            if len(parts) != 2:
                continue
            page = parts[0].lstrip("pP").lstrip("0") or "0"
            grade = parts[1].upper()
            if page.isdigit() and grade in ("A", "B", "C", "D"):
                grades[int(page)] = grade
    return grades


def check_page(proj, num, strict, grade=""):
    fails, warns = [], []
    img = os.path.join(proj, "pages", "p%04d.jpg" % num)
    sd = src_label(proj)
    src_p = os.path.join(src_dir(proj), "p%04d.txt" % num)
    tr_p = os.path.join(proj, "trans", "p%04d.txt" % num)
    if not os.path.exists(img):
        warns.append("pages/p%04d.jpg missing" % num)
    if not os.path.exists(src_p):
        fails.append("%s/p%04d.txt missing" % (sd, num))
        return fails, warns
    if not os.path.exists(tr_p):
        fails.append("trans/p%04d.txt missing" % num)
        return fails, warns

    ocr_lines, ocr_bom = read_lines(src_p)
    tr_lines, tr_bom = read_lines(tr_p)
    if tr_bom:
        fails.append("trans/p%04d.txt starts with BOM" % num)
    o, t = nonempty(ocr_lines), nonempty(tr_lines)
    if len(o) != len(t):
        fails.append("line count %d (%s) vs %d (trans)" % (len(o), sd, len(t)))
        n = min(len(o), len(t))
    else:
        n = len(o)

    for i in range(n):
        mo, mt = marker(o[i]), marker(t[i])
        if mo != mt:
            fails.append("line %d marker %r in %s, %r in trans"
                         % (i + 1, mo or "(text)", sd, mt or "(text)"))
            continue
        if mo in ("##", "#"):
            continue
        body = t[i][len(mt):].strip() if mt else t[i].strip()
        if mt in ("[NOTE]", "[FACSIMILE]", "[?]"):
            if mt == "[NOTE]" and has_cjk(o[i]):
                fails.append("line %d [NOTE] must be English on the source side" % (i + 1))
            continue
        if "\"" in body:
            fails.append("line %d has ASCII double quote" % (i + 1))
        if "'" in o[i]:
            warns.append("line %d source has ASCII apostrophe" % (i + 1))
        bad_chars = sorted({ch for ch in body if ch in EXOTIC})
        if bad_chars:
            fails.append("line %d exotic character(s) %s - these pull in a fallback font"
                         % (i + 1, "".join(bad_chars)))
        if body.count("“") != body.count("”"):
            warns.append("line %d unbalanced “ ”" % (i + 1))
        c, l = cjk_lat(body)
        if grade not in ("C", "D") and l > 120 and c < max(8, l * 0.15) and mo != "[FIG]":
            warns.append("line %d may be untranslated (cjk=%d lat=%d)" % (i + 1, c, l))

    o_text = "\n".join(x for x in o if not marker(x))
    t_text = "\n".join(x for x in t if not marker(x))
    oc, ol = cjk_lat(o_text)
    tc, tl = cjk_lat(t_text)
    ratio = (tc / float(oc)) if oc else 0.0
    if grade in ("C", "D"):
        pass  # magazine summary / retained page: ratio check does not apply
    elif oc >= 200:
        if ratio < RATIO_LO:
            fails.append("zh/en ratio %.2f < %.2f - translation looks incomplete (%d/%d chars)"
                         % (ratio, RATIO_LO, tc, oc))
        elif ratio > RATIO_HI:
            warns.append("zh/en ratio %.2f > %.2f - check for added text" % (ratio, RATIO_HI))
    if "[?]" in o_text and "[?]" not in t_text:
        warns.append("%s has [?] but trans dropped the marker" % sd)

    if strict:
        fails += ["(warn) " + w for w in warns]
    return fails, warns


def main(argv=None):
    _utf8_stdout()
    ap = argparse.ArgumentParser(
        prog="check_dual.py",
        description="Compare src/ (vision transcription) and trans/ page by page.")
    ap.add_argument("proj", nargs="?", default=".", help="facing-edition project dir")
    ap.add_argument("--pages", default="", help="page filter, e.g. 1-40,60")
    ap.add_argument("--strict", action="store_true", help="warnings become failures")
    ap.add_argument("--quiet", action="store_true", help="print only the summary")
    args = ap.parse_args(argv)

    proj = os.path.abspath(args.proj)
    sd = src_label(proj)
    for sub in ("pages", sd, "trans"):
        if not os.path.isdir(os.path.join(proj, sub)):
            raise SystemExit("missing %s/ in %s" % (sub, proj))
    valid = set()
    for name in os.listdir(os.path.join(proj, "pages")):
        m = re.match(r"p(\d+)\.jpg$", name)
        if m:
            valid.add(int(m.group(1)))
    if not valid:
        raise SystemExit("no pages/pNNNN.jpg - run prep_dual.py first")
    sel = parse_pages(args.pages, valid)
    grades = load_grades(proj)
    print("project : %s" % proj)
    print("pages   : %d image(s), checking %d" % (len(valid), len(sel)))
    if grades:
        counts = {}
        for num in sel:
            if num in grades:
                counts[grades[num]] = counts.get(grades[num], 0) + 1
        print("grades  : %s (C/D exempt from ratio check)"
              % " ".join("%s=%d" % (g, counts[g]) for g in sorted(counts)))

    report, total_fail, total_warn = ["project: %s" % proj], 0, 0
    for num in sel:
        fails, warns = check_page(proj, num, args.strict, grades.get(num, ""))
        total_fail += len(fails)
        total_warn += len(warns)
        if fails or not args.quiet:
            print("p%04d %s %s" % (num, "FAIL" if fails else "OK  ",
                                   fails[0] if fails else ""))
        for f in fails:
            report.append("p%04d FAIL %s" % (num, f))
        for w in warns:
            report.append("p%04d warn %s" % (num, w))

    missing_ocr = sorted(p for p in valid
                         if not os.path.exists(os.path.join(src_dir(proj), "p%04d.txt" % p)))
    if missing_ocr:
        print("pages without transcription: %d (e.g. %s)"
              % (len(missing_ocr), ", ".join("p%04d" % p for p in missing_ocr[:8])))
        report.append("no %s for: %s"
                      % (sd, " ".join("p%04d" % p for p in missing_ocr)))

    out = os.path.join(proj, "_check_dual.txt")
    io.open(out, "w", encoding="utf-8").write("\n".join(report) + "\n")
    print("\n%d page(s): %d failure(s), %d warning(s)" % (len(sel), total_fail, total_warn))
    print("report -> %s" % out)
    if total_fail:
        print("FIX these before mk_fonts_dual.py / build_dual.py")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
