"""Outline an existing .hwpx so an agent can locate what to edit.

python inspect_hwpx.py doc.hwpx [--find TEXT] [--eq] [--json]

Prints one line per top-level paragraph of every section:
  s0:p12  [style]  text preview   {eq:2 tbl:1 fn:1 pic:0}
--eq lists every equation script with its location; --find shows only paragraphs containing TEXT.
Locations (sN:pM) count <hp:p> children of the section root, the same order edit tools use.
"""
import argparse, json, re, sys, zipfile
from lxml import etree

NS = {"hp": "http://www.hancom.co.kr/hwpml/2011/paragraph",
      "hh": "http://www.hancom.co.kr/hwpml/2011/head"}


def styles(z):
    try:
        h = etree.fromstring(z.read("Contents/header.xml"))
    except KeyError:
        return {}
    return {s.get("id"): s.get("name") for s in h.iter("{%s}style" % NS["hh"])}


def text_of(el):
    out = []
    for t in el.iter("{%s}t" % NS["hp"]):
        # skip text that belongs to nested objects (table cells, footnotes, captions)
        anc = t.getparent()
        nested = False
        while anc is not None and anc is not el:
            if etree.QName(anc).localname in ("subList",):
                nested = True; break
            anc = anc.getparent()
        if not nested:
            out.append("".join(t.itertext()))
    return re.sub(r"\s+", " ", "".join(out)).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("--find"); ap.add_argument("--eq", action="store_true")
    ap.add_argument("--json", action="store_true"); ap.add_argument("--width", type=int, default=70)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    z = zipfile.ZipFile(a.src); st = styles(z)
    secs = sorted(n for n in z.namelist() if re.fullmatch(r"Contents/section\d+\.xml", n))
    rows = []
    for si, name in enumerate(secs):
        root = etree.fromstring(z.read(name))
        for pi, p in enumerate(root.findall("hp:p", NS)):
            cnt = {k: len(p.findall(f".//hp:{tag}", NS)) for k, tag in
                   (("eq", "equation"), ("tbl", "tbl"), ("fn", "footNote"), ("pic", "pic"))}
            eqs = [e.findtext("hp:script", default="", namespaces=NS) for e in p.findall(".//hp:equation", NS)]
            rows.append(dict(loc=f"s{si}:p{pi}", style=st.get(p.get("styleIDRef"), p.get("styleIDRef")),
                             text=text_of(p), counts={k: v for k, v in cnt.items() if v}, equations=eqs))
    if a.find:
        rows = [r for r in rows if a.find in r["text"] or any(a.find in e for e in r["equations"])]
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1)); return
    for r in rows:
        if a.eq:
            for i, e in enumerate(r["equations"]):
                print(f"{r['loc']}#eq{i}  {e}")
            continue
        t = r["text"] if len(r["text"]) <= a.width else r["text"][:a.width - 1] + "…"
        c = " ".join(f"{k}:{v}" for k, v in r["counts"].items())
        print(f"{r['loc']:<9} [{r['style']}] {t}" + (f"  {{{c}}}" if c else ""))


if __name__ == "__main__":
    main()
