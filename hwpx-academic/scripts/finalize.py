#!/usr/bin/env python3
"""Hancom finalize + render + QA for an .hwpx.

python finalize.py IN.hwpx [-o OUT.hwpx] [--pdf OUT.pdf] [--hwp OUT.hwp] [--png-dir DIR] [--dpi 110] [--expect-pages N]

1. Opens IN in an independent, hidden Hancom 2024 instance (COM).
2. Re-applies every equation script so Hancom recomputes its size/baseline
   (Hancom does NOT recompute hp:sz on open — builder sizes are only estimates).
3. Saves OUT (Hancom-canonical HWPX: line layout cached, IDs normalised) and a PDF.
4. Renders PDF pages to PNG and runs automatic checks; prints one JSON report.
If the document has a table of contents (build.py `toc:`), a first Hancom pass finds each heading's
page in the PDF and fills the TOC page numbers before the final pass.
Checks: page count, blank pages, text outside the page's printable area,
LaTeX residue (backslash commands) in equation scripts or PDF text, '??' / '[?]'
unresolved references, equations wider than the text column.
"""
from __future__ import annotations
import argparse, json, re, subprocess, sys, zipfile
from pathlib import Path


def hancom_pass(src: Path, out: Path, pdf: Path, hwp_out: Path | None = None) -> dict:
    import pythoncom, win32com.client as wc
    rep = {"equations_refreshed": 0}
    pythoncom.CoInitialize()
    hwp = wc.DispatchEx("HWPFrame.HwpObject")
    try:
        hwp.XHwpWindows.Item(0).Visible = False
        hwp.RegisterModule("FilePathCheckDLL", "FilePathCheck")
        if not hwp.Open(str(src), "HWPX", "forceopen:true"):
            return {"ok": False, "error": "Hancom could not open the file"}
        c = hwp.HeadCtrl
        while c is not None:
            if c.CtrlID == "eqed":
                ps = c.Properties
                ps.SetItem("String", ps.Item("String"))
                c.Properties = ps
                rep["equations_refreshed"] += 1
            c = c.Next
        rep["pages"] = int(hwp.PageCount)
        rep["hwpx_saved"] = bool(hwp.SaveAs(str(out), "HWPX", ""))
        rep["pdf_saved"] = bool(hwp.SaveAs(str(pdf), "PDF", ""))
        if hwp_out:  # old binary format for places that only accept .hwp
            rep["hwp_saved"] = bool(hwp.SaveAs(str(hwp_out), "HWP", ""))
        rep["ok"] = rep["hwpx_saved"] and rep["pdf_saved"]
    except Exception as e:  # noqa: BLE001
        rep.update(ok=False, error=repr(e))
    finally:
        try:
            hwp.Clear(1); hwp.Quit()
        except Exception:
            pass
        pythoncom.CoUninitialize()
    return rep


TOC_MARK = "@@TOC@@"


def _norm(t: str) -> str:
    return re.sub(r"[\s\u00a0.·…]+", "", t)


def _sections(path: Path) -> dict:
    z = zipfile.ZipFile(path)
    return {n: z.read(n).decode("utf-8") for n in z.namelist() if re.match(r"Contents/section\d+\.xml$", n)}


def _rewrite(src: Path, dst: Path, secs: dict):
    zin = zipfile.ZipFile(src)
    with zipfile.ZipFile(dst, "w") as zout:
        for info in zin.infolist():
            data = secs[info.filename].encode("utf-8") if info.filename in secs else zin.read(info.filename)
            zout.writestr(info, data, compress_type=info.compress_type)


def wide_equations(hwpx: Path) -> tuple[dict, int | None]:
    """{equation index: rendered width} for equations wider than the text column (Hancom-sized file)."""
    secs = _sections(hwpx); sec = "".join(secs.values())
    m = re.search(r'<hp:pagePr[^>]*width="(\d+)"[^>]*>\s*<hp:margin[^>]*left="(\d+)" right="(\d+)"', sec)
    text_w = int(m.group(1)) - int(m.group(2)) - int(m.group(3)) if m else None
    if not text_w: return {}, None
    out = {}
    for i, m2 in enumerate(re.finditer(r'<hp:equation[^>]*>\s*<hp:sz width="(\d+)"', sec)):
        w = int(m2.group(1))
        # a numbered display equation is centred with its number at the right margin: leave room for both
        tail = sec[m2.end():sec.find("</hp:p>", m2.end())]
        limit = text_w - 6000 if re.search(r'</hp:equation>.*?<hp:tab [^>]*/>\(', tail, re.S) else text_w
        if w > limit: out[i] = (w, limit)
    return out, text_w


def shrink_equations(src: Path, dst: Path, wide: dict, text_w: int, floor: float = 0.6) -> list:
    """Copy src with the too-wide equations set in a smaller type (baseUnit) so they fit the column."""
    secs = _sections(src); k = [0]; done = []
    def fix(m):
        i = k[0]; k[0] += 1
        if i not in wide: return m.group(0)
        w, limit = wide[i]; bu = int(m.group(2)); new = max(int(bu * limit / w * 0.97), int(bu * floor))
        done.append({"equation": i, "baseUnit": [bu, new], "fits": new > int(bu * floor)})
        return f"{m.group(1)}{new}{m.group(3)}"
    secs = {n: re.sub(r'(<hp:equation[^>]*?baseUnit=")(\d+)("[^>]*>)', fix, x) for n, x in secs.items()}
    _rewrite(src, dst, secs)
    return done


def fix_para_borders(src: Path, dst: Path) -> int:
    """A paragraph border with visible lines and ignoreMargin="0" encloses the paragraph's spacing, so its
    bottom line runs through the first line of the next paragraph (render-verified, t17). Turn margins off
    and keep a small gap under the text. Returns how many border settings were changed (0: dst not written)."""
    z = zipfile.ZipFile(src)
    if "Contents/header.xml" not in z.namelist(): return 0
    h = z.read("Contents/header.xml").decode("utf-8")
    vis = {m.group(1) for m in re.finditer(r'<hh:borderFill id="(\d+)".*?</hh:borderFill>', h, re.S)
           if re.search(r'<hh:(?:top|bottom)Border type="(?!NONE)', m.group(0))}
    n = [0]
    def fix(m):
        b = m.group(0)
        if m.group(1) not in vis or 'ignoreMargin="0"' not in b: return b
        n[0] += 1
        b = b.replace('ignoreMargin="0"', 'ignoreMargin="1"')
        return re.sub(r'offsetBottom="(\d+)"', lambda o: f'offsetBottom="{max(int(o.group(1)), 300)}"', b)
    h2 = re.sub(r'<hh:border borderFillIDRef="(\d+)"[^>]*>', fix, h)
    if not n[0]: return 0
    items = [(i, z.read(i.filename)) for i in z.infolist()]; z.close()
    with zipfile.ZipFile(dst, "w") as o:
        for it, d in items:
            zi = zipfile.ZipInfo(it.filename, it.date_time); zi.compress_type = it.compress_type
            o.writestr(zi, h2.encode("utf-8") if it.filename == "Contents/header.xml" else d)
    return n[0]


def toc_entries(secs: dict) -> list[str]:
    """Visible text before the tab of every paragraph that carries a TOC page placeholder."""
    out = []
    for x in secs.values():
        for p in re.findall(r"<hp:p [^>]*>.*?</hp:p>", x, re.S):
            if TOC_MARK in p:
                head = p.split("<hp:tab", 1)[0]
                out.append(html_unescape("".join(re.findall(r"<hp:t>([^<]*)", head))))
    return out


def html_unescape(t):
    import html
    return html.unescape(t)


def toc_pages(pdf: Path, entries: list[str]) -> tuple[list, list]:
    """Find the page of each TOC entry in the rendered PDF (skipping the TOC pages themselves)."""
    import fitz
    doc = fitz.open(pdf)
    pages = [_norm(pg.get_text()) for pg in doc]
    # the number printed on each page ('- 3 -' footer) when there is one: a cover page shifts it
    printed = []
    for i, pg in enumerate(doc):
        nums = re.findall(r"^\s*-\s*(\d+)\s*-\s*$", pg.get_text(), re.M)
        printed.append(nums[-1] if nums else str(i + 1))
    keys = [_norm(e)[:24] for e in entries]
    occ = [[i for i, t in enumerate(pages) if k and k in t] for k in keys]
    toc_end = max((o[0] for o in occ if o), default=-1)
    found, issues, prev, kind0 = [], [], toc_end + 1, None
    for e, o in zip(entries, occ):
        kind = "fig" if e.startswith("그림 ") else "tbl" if e.startswith("표 ") else "head"
        if kind != kind0: prev, kind0 = toc_end + 1, kind  # each list (headings, figures, tables) is in page order
        hit = next((i for i in o if i > toc_end and i >= prev), None)
        if hit is None:
            found.append("?"); issues.append(f"TOC: page of heading not found: {e[:40]!r}")
        else:
            found.append(printed[hit]); prev = hit
    return found, issues


def run_worker(src: Path, out: Path, pdf: Path, hwp_out: Path | None = None) -> dict:
    try:
        r = subprocess.run([sys.executable, __file__, str(src), "-o", str(out), "--pdf", str(pdf), "--worker"]
                           + (["--hwp", str(hwp_out)] if hwp_out else []),
                           capture_output=True, encoding="utf-8", timeout=180,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return json.loads(r.stdout.strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Hancom timed out (180 s)"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"worker failed: {e!r}"}


def qa(hwpx: Path, pdf: Path, png_dir: Path | None, dpi: int, expect: int | None) -> dict:
    import fitz
    issues, warn = [], []
    sec = "".join(zipfile.ZipFile(hwpx).read(n).decode("utf-8")
                  for n in zipfile.ZipFile(hwpx).namelist() if re.match(r"Contents/section\d+\.xml", n))
    scripts = re.findall(r"<hp:script>(.*?)</hp:script>", sec, re.S)
    for i, s in enumerate(scripts):
        if re.search(r"\\[A-Za-z]", s):
            issues.append(f"equation {i}: LaTeX residue in script: {s[:80]}")
    m = re.search(r'<hp:pagePr[^>]*width="(\d+)"[^>]*>\s*<hp:margin[^>]*left="(\d+)" right="(\d+)"', sec)
    text_w = int(m.group(1)) - int(m.group(2)) - int(m.group(3)) if m else None
    for i, w in enumerate(re.findall(r'<hp:equation[^>]*>\s*<hp:sz width="(\d+)"', sec)):
        if text_w and int(w) > text_w:
            issues.append(f"equation {i}: wider than text column ({int(w)} > {text_w} HWPUNIT)")
    doc = fitz.open(pdf)
    pages = []
    for pno, page in enumerate(doc):
        txt = page.get_text()
        info = {"page": pno + 1, "chars": len(txt.strip())}
        if not txt.strip() and not page.get_images():
            issues.append(f"page {pno+1}: blank page")
        r = page.rect
        for b in page.get_text("blocks"):
            if b[0] < -1 or b[2] > r.width + 1 or b[3] > r.height + 1:
                issues.append(f"page {pno+1}: text outside page: {b[4][:40]!r}")
        for pat, msg in ((r"\?\?", "unresolved cross-reference '??'"), (r"\[\?\]", "unresolved citation '[?]'"),
                         (r"\\(frac|sqrt|alpha|mathrm|begin|left|right)\b", "LaTeX command visible in PDF")):
            if re.search(pat, txt):
                issues.append(f"page {pno+1}: {msg}")
        if png_dir:
            png_dir.mkdir(parents=True, exist_ok=True)
            fn = png_dir / f"page{pno+1:03d}.png"
            page.get_pixmap(dpi=dpi).save(fn)
            info["png"] = str(fn)
        pages.append(info)
    if expect and expect != len(doc):
        issues.append(f"page count {len(doc)} != expected {expect}")
    if len(doc) > 1 and pages[-1]["chars"] < 40:
        warn.append(f"last page nearly empty ({pages[-1]['chars']} chars)")
    return {"pages": len(doc), "equations": len(scripts), "issues": issues, "warnings": warn, "page_info": pages}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--pdf", type=Path)
    ap.add_argument("--png-dir", type=Path)
    ap.add_argument("--dpi", type=int, default=110)
    ap.add_argument("--expect-pages", type=int)
    ap.add_argument("--hwp", type=Path, help="also save the old binary .hwp format here")
    ap.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    src = a.src.resolve()
    out = (a.out or src.with_name(src.stem + "_final.hwpx")).resolve()
    pdf = (a.pdf or out.with_suffix(".pdf")).resolve()
    if a.worker:  # isolated process so a hung Hancom can be killed by timeout
        print(json.dumps(hancom_pass(src, out, pdf, a.hwp), ensure_ascii=False)); return
    borders_fixed = 0
    bfix = out.with_name(out.stem + "_borders.hwpx")
    try:
        borders_fixed = fix_para_borders(src, bfix)
    except Exception:  # noqa: BLE001 - an odd file is rendered as it is
        borders_fixed = 0
    src_orig = src
    if borders_fixed: src = bfix
    secs = _sections(src)
    toc_issues, toc_info = [], None
    if any(TOC_MARK in x for x in secs.values()):
        # pass 1: placeholders as '00' (about the width of a real page number), render, read heading pages
        entries = toc_entries(secs)
        tmp = out.with_name(out.stem + "_tocpass.hwpx"); tmp_pdf = tmp.with_suffix(".pdf")
        _rewrite(src, tmp, {k: v.replace(TOC_MARK, "00") for k, v in secs.items()})
        h1 = run_worker(tmp, tmp.with_name(tmp.stem + "_o.hwpx"), tmp_pdf)
        if h1.get("ok"):
            nums, toc_issues = toc_pages(tmp_pdf, entries)
            it = iter(nums)
            patched = {k: re.sub(re.escape(TOC_MARK), lambda m: next(it), v) for k, v in secs.items()}
            src2 = out.with_name(out.stem + "_tocfilled.hwpx"); _rewrite(src, src2, patched)
            toc_info = dict(zip(entries, nums)); src_used = src2
        else:
            toc_issues = [f"TOC pass failed: {h1.get('error')}"]; src_used = src
        for f in (tmp, tmp_pdf, tmp.with_name(tmp.stem + "_o.hwpx")):
            f.unlink(missing_ok=True)
    else:
        src_used = src
    han = run_worker(src_used, out, pdf, a.hwp.resolve() if a.hwp else None)
    shrunk = []
    if han.get("ok"):
        # an equation wider than the text column is set smaller (down to 60 %) and the file rendered again;
        # widths are not exactly proportional to the type size, so up to three rounds
        cur = src_used
        for rnd in range(3):
            wide, text_w = wide_equations(out)
            if not wide: break
            fit = out.with_name(out.stem + f"_fit{rnd}.hwpx")
            step = shrink_equations(cur, fit, wide, text_w)
            if not step or all(not x["fits"] for x in step if x["equation"] in wide) and rnd: fit.unlink(missing_ok=True); break
            shrunk += step
            han2 = run_worker(fit, out, pdf, a.hwp.resolve() if a.hwp else None)
            if cur not in (src_used, src): cur.unlink(missing_ok=True)
            cur = fit
            if not han2.get("ok"): break
            han = han2
        if cur not in (src_used, src): cur.unlink(missing_ok=True)
    if src_used != src:
        src_used.unlink(missing_ok=True)
    rep = {"ok": bool(han.get("ok")), "input": str(src_orig), "output": str(out), "pdf": str(pdf), "hancom": han}
    if toc_info is not None:
        rep["toc"] = toc_info
    if shrunk:
        rep["equations_shrunk"] = shrunk
    if borders_fixed:
        rep["paragraph_borders_fixed"] = borders_fixed
        bfix.unlink(missing_ok=True)
    if han.get("ok"):
        rep["qa"] = qa(out, pdf, a.png_dir.resolve() if a.png_dir else None, a.dpi, a.expect_pages)
        rep["qa"]["issues"] = toc_issues + rep["qa"]["issues"]
        rep["ok"] = not rep["qa"]["issues"]
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    sys.exit(0 if rep["ok"] else 2)


if __name__ == "__main__":
    main()
