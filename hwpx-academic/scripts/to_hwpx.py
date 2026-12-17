#!/usr/bin/env python3
"""Convert an old binary .hwp (or any file Hancom opens) to .hwpx with Hancom itself.

python to_hwpx.py IN.hwp [-o OUT.hwpx] [--pdf OUT.pdf]

Prints one JSON line: {"ok", "output", "pages", "pdf"}. Use it before inspect_hwpx.py or
before editing section XML: this skill's tools read and write only HWPX (OWPML XML in a ZIP).
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path


def convert(src: Path, out: Path, pdf: Path | None) -> dict:
    import pythoncom, win32com.client as wc
    pythoncom.CoInitialize()
    hwp = wc.DispatchEx("HWPFrame.HwpObject")
    rep = {"ok": False, "output": str(out)}
    try:
        hwp.XHwpWindows.Item(0).Visible = False
        hwp.RegisterModule("FilePathCheckDLL", "FilePathCheck")
        if not hwp.Open(str(src), "", "forceopen:true"):
            rep["error"] = "Hancom could not open the file"; return rep
        rep["pages"] = int(hwp.PageCount)
        rep["ok"] = bool(hwp.SaveAs(str(out), "HWPX", ""))
        if pdf:
            rep["pdf"] = str(pdf) if hwp.SaveAs(str(pdf), "PDF", "") else None
    except Exception as e:  # noqa: BLE001
        rep["error"] = repr(e)
    finally:
        try:
            hwp.Clear(1); hwp.Quit()
        except Exception:
            pass
        pythoncom.CoUninitialize()
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--pdf", type=Path)
    a = ap.parse_args()
    src = a.src.resolve()
    out = (a.out or src.with_suffix(".hwpx")).resolve()
    rep = convert(src, out, a.pdf.resolve() if a.pdf else None)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False))
    sys.exit(0 if rep["ok"] else 2)


if __name__ == "__main__":
    main()
