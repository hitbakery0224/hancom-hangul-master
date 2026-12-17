#!/usr/bin/env python3
"""Academic Markdown (+LaTeX math) -> .hwpx (Hancom 한글 2024).

python build.py SRC.md -o OUT.hwpx [--preset paper|thesis|textbook|report]
Prints a JSON report (counts, labels, warnings, equations, srcmap). Then run finalize.py
on OUT to let Hancom recompute equation sizes/line layout and to render + QA it.
Source format: see SKILL.md ("원고 형식").
"""
from __future__ import annotations
import argparse, io, json, re, sys, zipfile
from pathlib import Path
from xml.sax.saxutils import escape as _esc

sys.path.insert(0, str(Path(__file__).resolve().parent))
from latex2hwp import convert  # noqa: E402

BASE = Path(__file__).resolve().parent.parent / "assets" / "base"
MM = 283.465
PAPER = {"A4": (210, 297), "B5": (182, 257), "신국판": (152, 225), "A5": (148, 210)}
PRESETS = {
    "paper":    dict(size="A4", margins_mm=[25, 25, 25, 20], body=10.0, line=160, heading_numbers="decimal"),
    "thesis":   dict(size="A4", margins_mm=[30, 25, 30, 25], body=11.0, line=180, heading_numbers="korean"),
    "textbook": dict(size="A4", margins_mm=[22, 22, 22, 20], body=10.5, line=170, heading_numbers="decimal"),
    "report":   dict(size="A4", margins_mm=[25, 25, 25, 20], body=11.0, line=160, heading_numbers="decimal"),
}
ROMAN = "Ⅰ Ⅱ Ⅲ Ⅳ Ⅴ Ⅵ Ⅶ Ⅷ Ⅸ Ⅹ Ⅺ Ⅻ".split()


def esc(s: str) -> str:
    return _esc(re.sub(r"[\x00-\x08\x0b-\x1f]", "", s))


def hu(mm: float) -> int:
    return int(round(mm * MM))


# ------------------------------------------------------------------ header registries
class Header:
    def __init__(self, xml: str):
        self.xml = xml
        self.char, self.para, self.tab, self.bf, self.styles = {}, {}, {}, {}, []
        self.n_char = int(re.search(r'<hh:charProperties itemCnt="(\d+)"', xml).group(1))
        self.n_para = int(re.search(r'<hh:paraProperties itemCnt="(\d+)"', xml).group(1))
        self.n_tab = int(re.search(r'<hh:tabProperties itemCnt="(\d+)"', xml).group(1))
        self.n_bf = int(re.search(r'<hh:borderFills itemCnt="(\d+)"', xml).group(1))
        self.n_style = int(re.search(r'<hh:styles itemCnt="(\d+)"', xml).group(1))
        self.fonts = {"함초롬돋움": 0, "함초롬바탕": 1}
        self.new_fonts: list[str] = []
        self.char_tpl = re.search(r'<hh:charPr id="0".*?</hh:charPr>', xml, re.S).group(0)
        self.para_tpl = re.search(r'<hh:paraPr id="0".*?</hh:paraPr>', xml, re.S).group(0)
        self.parts = {"char": [], "para": [], "tab": [], "bf": [], "style": []}

    def font(self, face: str) -> int:
        if face not in self.fonts:
            self.fonts[face] = len(self.fonts); self.new_fonts.append(face)
        return self.fonts[face]

    def charpr(self, size=10.0, font="함초롬바탕", bold=False, italic=False, sup=False, sub=False, color="#000000"):
        key = (size, font, bold, italic, sup, sub, color)
        if key in self.char: return self.char[key]
        i = self.n_char + len(self.parts["char"]); fid = self.font(font)
        x = self.char_tpl.replace('id="0"', f'id="{i}"', 1)
        x = re.sub(r'height="\d+"', f'height="{int(size*100)}"', x, count=1)
        x = x.replace('textColor="#000000"', f'textColor="{color}"', 1)
        x = re.sub(r'<hh:fontRef [^>]*/>', '<hh:fontRef ' + " ".join(
            f'{k}="{fid}"' for k in "hangul latin hanja japanese other symbol user".split()) + "/>", x)
        extra = ("<hh:italic/>" if italic else "") + ("<hh:bold/>" if bold else "")
        extra += "<hh:supscript/>" if sup else "<hh:subscript/>" if sub else ""
        x = x.replace("<hh:underline", extra + "<hh:underline", 1)
        self.parts["char"].append(x); self.char[key] = i
        return i

    def tabpr(self, items):  # items: [(pos_hwpunit, 'CENTER'|'RIGHT'|'LEFT', leader)]
        key = tuple(items)
        if key in self.tab: return self.tab[key]
        i = self.n_tab + len(self.parts["tab"])
        case = "".join(f'<hh:tabItem pos="{p}" type="{t}" leader="{l}" unit="HWPUNIT"/>' for p, t, l in items)
        dflt = "".join(f'<hh:tabItem pos="{2*p}" type="{t}" leader="{l}"/>' for p, t, l in items)
        self.parts["tab"].append(
            f'<hh:tabPr id="{i}" autoTabLeft="0" autoTabRight="0"><hp:switch><hp:case hp:required-namespace='
            f'"http://www.hancom.co.kr/hwpml/2016/HwpUnitChar">{case}</hp:case><hp:default>{dflt}</hp:default>'
            f'</hp:switch></hh:tabPr>')
        self.tab[key] = i
        return i

    def parapr(self, align="JUSTIFY", indent=0, left=0, right=0, prev=0, nxt=0, line=160, tab=0,
               keep_next=False, page_break=False, keep_word=False):
        key = (align, indent, left, right, prev, nxt, line, tab, keep_next, page_break, keep_word)
        if key in self.para: return self.para[key]
        i = self.n_para + len(self.parts["para"])
        x = self.para_tpl.replace('id="0"', f'id="{i}"', 1).replace('tabPrIDRef="0"', f'tabPrIDRef="{tab}"', 1)
        x = x.replace('horizontal="JUSTIFY"', f'horizontal="{align}"', 1)
        x = x.replace('keepWithNext="0"', f'keepWithNext="{int(keep_next)}"').replace(
            'keepLines="0"', f'keepLines="{int(keep_next)}"').replace(
            'pageBreakBefore="0"', f'pageBreakBefore="{int(page_break)}"')
        if keep_word:  # never split a Korean word here (titles, table cells), even in 'linebreak: char' mode
            x = re.sub(r'breakNonLatinWord="[A-Z_]+"', 'breakNonLatinWord="BREAK_WORD"', x)
        vals = dict(intent=indent, left=left, right=right, prev=prev, next=nxt)

        def margin(mult):
            return "<hh:margin>" + "".join(f'<hc:{k} value="{v*mult}" unit="HWPUNIT"/>' for k, v in vals.items()) + "</hh:margin>"
        x = re.sub(r"<hp:case([^>]*)><hh:margin>.*?</hh:margin>", lambda m: f"<hp:case{m.group(1)}>" + margin(1), x, count=1, flags=re.S)
        x = re.sub(r"<hp:default><hh:margin>.*?</hh:margin>", "<hp:default>" + margin(2), x, count=1, flags=re.S)
        x = re.sub(r'<hh:lineSpacing type="PERCENT" value="\d+"', f'<hh:lineSpacing type="PERCENT" value="{line}"', x)
        self.parts["para"].append(x); self.para[key] = i
        return i

    def borderfill(self, top="NONE", bottom="NONE", left="NONE", right="NONE", fill=None):
        key = (top, bottom, left, right, fill)
        if key in self.bf: return self.bf[key]
        i = self.n_bf + 1 + len(self.parts["bf"])  # borderFill ids start at 1

        def side(tag, spec):
            t, w = (spec.split(":") + ["0.12 mm"])[:2] if spec != "NONE" else ("NONE", "0.1 mm")
            return f'<hh:{tag} type="{t}" width="{w}" color="#000000"/>'
        brush = (f'<hc:fillBrush><hc:winBrush faceColor="{fill}" hatchColor="#999999" alpha="0"/></hc:fillBrush>'
                 if fill else "")
        self.parts["bf"].append(
            f'<hh:borderFill id="{i}" threeD="0" shadow="0" centerLine="NONE" breakCellSeparateLine="0">'
            '<hh:slash type="NONE" Crooked="0" isCounter="0"/><hh:backSlash type="NONE" Crooked="0" isCounter="0"/>'
            + side("leftBorder", left) + side("rightBorder", right) + side("topBorder", top) + side("bottomBorder", bottom)
            + '<hh:diagonal type="SOLID" width="0.1 mm" color="#000000"/>' + brush + "</hh:borderFill>")
        self.bf[key] = i
        return i

    def style(self, name, eng, para, char):
        i = self.n_style + len(self.parts["style"])
        self.parts["style"].append(f'<hh:style id="{i}" type="PARA" name="{esc(name)}" engName="{eng}" '
                                   f'paraPrIDRef="{para}" charPrIDRef="{char}" nextStyleIDRef="0" langID="1042" lockForm="0"/>')
        return i

    def render(self) -> str:
        x = self.xml
        # Korean line breaking. In OWPML breakNonLatinWord="BREAK_WORD" is Hancom's 어절 unit (words stay
        # whole) and "KEEP_WORD" is the 글자 unit (a word may split: '삼|각', '페|놀프탈레인') — render-verified,
        # despite the names. Default: words stay whole; 'linebreak: char' in the front matter keeps the
        # template's 글자 unit for body text.
        for face in self.new_fonts:
            fid = self.fonts[face]
            font = (f'<hh:font id="{fid}" face="{esc(face)}" type="TTF" isEmbedded="0"><hh:typeInfo familyType="FCAT_GOTHIC" '
                    'weight="6" proportion="4" contrast="0" strokeVariation="1" armStyle="1" letterform="1" midline="1" xHeight="1"/></hh:font>')
            x = re.sub(r'(<hh:fontface lang="\w+" fontCnt=")(\d+)(">.*?)(</hh:fontface>)',
                       lambda m: f"{m.group(1)}{int(m.group(2))+1}{m.group(3)}{font}{m.group(4)}", x, flags=re.S)
        for tag, key, cnt in (("charProperties", "char", self.n_char), ("paraProperties", "para", self.n_para),
                              ("tabProperties", "tab", self.n_tab), ("borderFills", "bf", self.n_bf), ("styles", "style", self.n_style)):
            add = self.parts[key]
            if not add: continue
            x = x.replace(f'<hh:{tag} itemCnt="{cnt}">', f'<hh:{tag} itemCnt="{cnt+len(add)}">', 1)
            x = x.replace(f"</hh:{tag}>", "".join(add) + f"</hh:{tag}>", 1)
        if not getattr(self, "char_break", False):
            x = x.replace('breakNonLatinWord="KEEP_WORD"', 'breakNonLatinWord="BREAK_WORD"')
        return x


# ------------------------------------------------------------------ source parsing
def load_meta(text: str):
    """YAML front matter, forgiving the usual hand-written slips: a value with ': ' in it
    (title: 보고서: 부제) or other YAML syntax errors fall back to one 'key: value' per line."""
    import yaml
    try:
        meta = yaml.safe_load(text) or {}
        if isinstance(meta, dict): return meta
    except yaml.YAMLError:
        pass
    meta = {}
    for ln in text.split("\n"):
        mm = re.match(r"([\w가-힣-]+)\s*:\s*(.*)$", ln)
        if not mm: continue
        v = mm.group(2).strip()
        if len(v) > 1 and v[0] == v[-1] and v[0] in "'\"": v = v[1:-1]
        try: meta[mm.group(1)] = yaml.safe_load(v) if re.fullmatch(r"true|false|-?\d+(\.\d+)?|\[.*\]", v) else v
        except yaml.YAMLError: meta[mm.group(1)] = v
    meta["_warn"] = "front matter is not valid YAML (quote values that contain ': '); it was read line by line"
    return meta


def parse_front(src: str):
    m = re.match(r"﻿?---\s*\n(.*?)\n---\s*\n", src, re.S)
    if m:
        return load_meta(m.group(1)), src[m.end():], m.group(0).count("\n")
    if not re.match(r"﻿?---\s*\n", src):
        return {}, src, 0
    # opening '---' without a closing one: the front matter ends at the first line that is
    # neither blank, indented, a list item nor 'key: value'
    lines = src.split("\n"); k = 1
    while k < len(lines) and (not lines[k].strip() or lines[k][:1] in " \t-" or re.match(r"[\w가-힣-]+\s*:", lines[k])):
        k += 1
    meta = load_meta("\n".join(lines[1:k]))
    meta["_warn"] = (meta.get("_warn", "") + "; " if meta.get("_warn") else "") + "front matter has no closing '---' line: it was ended before line %d" % (k + 1)
    return meta, "\n".join(lines[k:]), k


LABEL = re.compile(r"\s*\{(#[\w:.-]+|-)([^}]*)\}\s*$")


def parse_blocks(body: str, line0: int):
    """Return list of blocks: dict(kind, line, ...)."""
    lines = body.split("\n"); i = 0; out = []; foot = {}
    while i < len(lines):
        ln = lines[i]; s = ln.strip(); no = line0 + i + 1
        if not s: i += 1; continue
        m = re.match(r"\[\^([^\]]+)\]:\s*(.*)", s)
        # ids may repeat (transcriptions restart [^1] on every page): keep every definition
        if m: foot.setdefault(m.group(1), []).append((no, m.group(2))); i += 1; continue
        # '[^1] text' / '1. [^1] text' with the ':' forgotten: a line cannot start with a note mark, so it is a definition
        m = re.match(r"(?:[-*]\s+|\d+\.\s+)?\[\^([^\]]+)\]\s+(\S.*)", s)
        if m and not re.search(r"\[\^[^\]]+\]", m.group(2)):
            foot.setdefault(m.group(1), []).append((no, m.group(2))); i += 1; continue
        if s == r"\newpage": out.append(dict(kind="pagebreak", line=no)); i += 1; continue
        if s == r"\appendix": out.append(dict(kind="appendix", line=no)); i += 1; continue
        m = re.match(r"(#{1,4})\s+(.*)", s)
        if m:
            text, lab = m.group(2), None; lm = LABEL.search(text)
            if lm: text = text[:lm.start()]; lab = lm.group(1)
            lvl = len(m.group(1))
            # a title split over several '## ...  ' lines (markdown hard break) is one heading
            while (ln.endswith("  ") or ln.rstrip().endswith("\\")) and lab is None and i + 1 < len(lines):
                m2 = re.match(r"(#{1,4})\s+(.*)", lines[i + 1].strip())
                if not m2 or len(m2.group(1)) != lvl: break
                i += 1; ln = lines[i]; t2 = m2.group(2); lm = LABEL.search(t2)
                if lm: t2 = t2[:lm.start()]; lab = lm.group(1)
                text = text.rstrip().rstrip("\\").rstrip() + " " + t2.strip()
            out.append(dict(kind="heading", level=lvl, text=text.strip(), label=lab, line=no)); i += 1; continue
        if s.startswith("$$"):
            rest = s[2:]; j = i
            if "$$" in rest:
                tex, tail = rest.split("$$", 1)
            else:
                buf = [rest]; j = i + 1
                while j < len(lines) and "$$" not in lines[j]: buf.append(lines[j]); j += 1
                pre, tail = ((lines[j] if j < len(lines) else "").split("$$", 1) + [""])[:2]
                buf.append(pre); tex = "\n".join(buf)
            if not tail.strip() and j + 1 < len(lines) and LABEL.fullmatch(lines[j + 1].strip() or "x"):
                j += 1; tail = lines[j]
            lm = LABEL.search(tail) if tail.strip() else None
            out.append(dict(kind="equation", tex=tex.strip(), label=lm.group(1) if lm else None, line=no)); i = j + 1; continue
        m = re.match(r"!\[(.*?)\]\((.*?)\)(\{.*\})?\s*$", s)
        if m:
            attrs = m.group(3) or ""; lab = re.search(r"#([\w:.-]+)", attrs); w = re.search(r"width=([\d.]+)(%|mm)", attrs)
            out.append(dict(kind="figure", caption=m.group(1), path=m.group(2), label="#" + lab.group(1) if lab else None,
                            width=(float(w.group(1)), w.group(2)) if w else (70.0, "%"), attrs=attrs.strip("{}"), line=no)); i += 1; continue
        if s.startswith("|"):
            rows = []; j = i
            while j < len(lines) and lines[j].strip().startswith("|"): rows.append(lines[j].strip()); j += 1
            cap = None
            if out and out[-1].get("kind") == "para" and out[-1]["text"].startswith("Table:"):
                cap = out.pop()["text"][6:].strip()
            k2 = j
            while k2 < len(lines) and not lines[k2].strip() and k2 < j + 2: k2 += 1
            for k in ((k2,) if cap is None else ()):
                if 0 <= k < len(lines) and lines[k].strip().startswith("Table:"):
                    cap = lines[k].strip()[6:].strip()
                    j = k + 1
            cells = [[c.strip() for c in r.strip("|").split("|")] for r in rows]
            aligns = []; hdr = 1
            # the |---| separator may follow several header rows (multi-row header)
            sep = next((k for k, r in enumerate(cells) if k > 0 and all(re.fullmatch(r":?-+:?", c) for c in r)), None)
            if sep is not None:
                aligns = ["CENTER" if c.startswith(":") and c.endswith(":") else "RIGHT" if c.endswith(":")
                          else "LEFT" if c.startswith(":") else None for c in cells[sep]]
                cells = cells[:sep] + cells[sep + 1:]; hdr = sep
            lab, tat = None, ""
            if cap:
                lm = LABEL.search(cap)
                if lm: cap = cap[:lm.start()].strip(); lab = lm.group(1); tat = lm.group(2)
            out.append(dict(kind="table", rows=cells, aligns=aligns, caption=cap, label=lab, line=no, hdr=hdr, tattrs=tat)); i = j; continue
        if s.startswith(":::") and s[3:].strip().startswith("csv"):
            # '::: csv data.csv' (a closing ':::' is optional) + a 'Table: caption {#tbl:x}' line before or after
            path = s[3:].strip()[3:].strip(); j = i + 1
            while j < len(lines) and not lines[j].strip(): j += 1
            if j < len(lines) and re.fullmatch(r":::+[\s`'\".]*", lines[j].strip()): j += 1
            cap = None
            if out and out[-1].get("kind") == "para" and out[-1]["text"].startswith("Table:"):
                cap = out.pop()["text"][6:].strip()
            else:
                k2 = j
                while k2 < len(lines) and not lines[k2].strip() and k2 < j + 2: k2 += 1
                if k2 < len(lines) and lines[k2].strip().startswith("Table:"):
                    cap = lines[k2].strip()[6:].strip(); j = k2 + 1
            lab, tat = None, ""
            if cap:
                lm = LABEL.search(cap)
                if lm: cap = cap[:lm.start()].strip(); lab = lm.group(1); tat = lm.group(2)
            out.append(dict(kind="table", csv=path, rows=None, aligns=[], caption=cap, label=lab, line=no, hdr=1, tattrs=tat)); i = j; continue
        if s.startswith(":::"):
            head = s[3:].strip(); j = i + 1; inner = []
            # closing fence: ':::' (stray trailing punctuation such as a backtick is tolerated)
            while j < len(lines) and not re.fullmatch(r":::+[\s`'\".]*", lines[j].strip()): inner.append(lines[j]); j += 1
            if head.startswith("figures"):
                cap = head[7:].strip(); lm = LABEL.search(cap); lab = None
                if lm: cap = cap[:lm.start()].strip(); lab = lm.group(1)
                sub, f2 = parse_blocks("\n".join(inner), no)
                out.append(dict(kind="figures", caption=cap, label=lab, blocks=sub, line=no)); i = j + 1; continue
            if head.startswith("references"):
                # '[@key]' (a mistyped closing '}' is accepted too)
                refs = [(mm.group(1).strip(), mm.group(2)) for x in inner for mm in [re.match(r"\[@([^\]}]+)[\]}]\s*(.*)", x.strip())] if mm]
                out.append(dict(kind="refs", items=refs, line=no))
            else:
                sub, f2 = parse_blocks("\n".join(inner), no)
                for k, v in f2.items(): foot.setdefault(k, []).extend(v)
                out.append(dict(kind="box", title=head.split(None, 1)[1] if " " in head else "", blocks=sub, line=no))
            i = j + 1; continue
        if s.startswith("```"):
            j = i + 1; code = []
            while j < len(lines) and not lines[j].strip().startswith("```"): code.append(lines[j]); j += 1
            out.append(dict(kind="code", lines=code, line=no)); i = j + 1; continue
        m = re.match(r"(\s*)([-*+]|\d+\.)\s+(.*)", ln)
        if m:
            depth = len(m.group(1)) // 2
            out.append(dict(kind="item", depth=depth, marker=m.group(2), text=m.group(3), line=no)); i += 1; continue
        if s.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"): buf.append(lines[i].strip()[1:].strip()); i += 1
            out.append(dict(kind="quote", text=" ".join(buf), line=no)); continue
        buf = []
        while i < len(lines) and lines[i].strip() and not re.match(r"\s*(#{1,4}\s|\$\$|!\[|\||:::|```|>|[-*+]\s|\d+\.\s|\\newpage|\\appendix|Table:|\[\^[^\]]+\]:|(-{3,}|\*{3,}|_{3,})\s*$)", lines[i]):
            buf.append(lines[i].strip()); i += 1
        if not buf: buf.append(s); i += 1
        out.append(dict(kind="para", text=" ".join(buf), line=no))
    # '$$ … $$' written inside a paragraph or list item becomes its own display equation
    res = []
    for b in out:
        if b["kind"] == "para" and re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", b["text"].strip()):
            continue
        if (b["kind"] == "para" and res and res[-1]["kind"] == "table" and not res[-1].get("note")
                and re.match(r"(주|註|출처|자료|Note|Notes|Source)\s*[:)：]", b["text"])):
            res[-1]["note"] = b["text"]; continue  # '주: …' right under a table is its note  # horizontal rule: academic documents use headings / spacing instead
        if b["kind"] in ("para", "item") and re.search(r"!\[[^\]]*\]\([^)]+\)", b["text"]):
            # '![…](…){…}' inside a paragraph: split it out as a figure block
            pieces = re.split(r"(!\[[^\]]*\]\([^)]+\)(?:\{[^}]*\})?)", b["text"])
            at = len(res)
            for q, piece in enumerate(pieces):
                if q % 2:
                    fb, _ = parse_blocks(piece, b["line"] - 1)
                    for x in fb:
                        if x["kind"] != "figure": continue
                        # a wrapped picture belongs beside the paragraph it was written in
                        if "wrap=" in x.get("attrs", ""): res.insert(at, x); at += 1
                        else: res.append(x)
                elif piece.strip():
                    res.append(dict(b, text=piece.strip()) if q == 0 else dict(kind="para", text=piece.strip(), line=b["line"]))
            continue
        if b["kind"] in ("para", "item") and "$$" in b["text"]:
            parts = re.split(r"\$\$(.+?)\$\$\s*(\{(?:#[\w:.-]+|-)[^}]*\})?", b["text"])
            first = parts[0].strip()
            if first or b["kind"] == "item": res.append(dict(b, text=first))
            for k in range(1, len(parts), 3):
                lm = LABEL.search(parts[k + 1] or "")
                res.append(dict(kind="equation", tex=parts[k].strip(), label=lm.group(1) if lm else None, line=b["line"]))
                if parts[k + 2].strip(): res.append(dict(kind="para", text=parts[k + 2].strip(), line=b["line"]))
        else:
            res.append(b)
    for b in res:
        if b["kind"] == "equation" and "\\tag" in b["tex"]:
            m = re.search(r"\\tag\*?\{([^{}]*)\}", b["tex"])
            if m:
                b["tex"] = (b["tex"][:m.start()] + b["tex"][m.end():]).strip(); t = m.group(1).strip()
                if re.fullmatch(r"[\w.-]*\d[\w.-]*", t) and not re.search(r"[A-Za-z]{2}", t):
                    b["fixed_num"] = f"({t})"  # a manual number: \tag{2.3}
                elif not b.get("label"):
                    b["label"] = "#" + (t if ":" in t else "eq:" + t)  # \tag used as a label
    return res, foot


INLINE = re.compile(r"(?<!\\)\$(.+?)(?<!\\)\$|\[\^([^\]]+)\]|\[(@[^\]]+)\]|@(eq|fig|tbl|sec):([A-Za-z0-9_-]+(?:[.:][A-Za-z0-9_-]+)*)"
                    r"|\*\*(.+?)\*\*|\*(.+?)\*|\^(.+?)\^|(?<![~\w])~(?!~)(.+?)~|`(.+?)`")


# ------------------------------------------------------------------ builder
class Builder:
    def __init__(self, meta, preset, srcdir: Path):
        p = dict(PRESETS[preset]); p.update({k: v for k, v in (meta.get("page") or {}).items()})
        font = {"body": "함초롬바탕", "heading": "함초롬돋움", "size": p["body"], "line_spacing": p["line"]}
        font.update(meta.get("font") or {})
        self.meta, self.preset, self.srcdir = meta, preset, srcdir
        self.pt, self.line = float(font["size"]), int(font["line_spacing"])
        self.bodyfont, self.headfont = font["body"], font["heading"]
        self.paper = PAPER.get(str(p.get("size", "A4")), PAPER["A4"])
        self.margins = p.get("margins_mm", [25, 25, 25, 20])
        cols = int(meta.get("columns", 1))
        self.cols = cols
        tw = hu(self.paper[0] - self.margins[0] - self.margins[1])
        self.textw = (tw - 1134 * (cols - 1)) // cols
        self.fullw = tw
        self.hnum = meta.get("heading_numbers", p.get("heading_numbers", "decimal"))
        self.eqmode = meta.get("equation_numbers", "all")
        self.chapter = meta.get("chapter")
        self.h = Header((BASE / "Contents/header.xml").read_text(encoding="utf-8"))
        self.h.char_break = str(meta.get("linebreak", "word")).lower() in ("char", "글자")
        self.pid = 1000; self.oid = 1900000000
        self.warn, self.eqs, self.srcmap, self.images = [], [], [], []
        self.labels, self.cites, self.counts = {}, {}, dict(paragraphs=0, headings=0, equations=0, inline_equations=0,
                                                              figures=0, tables=0, footnotes=0, endnotes=0, citations=0)
        self.foot = {}; self.top = []; self.page_break_next = False; self.pending_anchor = None
        self.in_caption = False; self.cap_notes = []; self.note_no = {}; self.used_notes = set()
        self.newnum_next = False; self.has_cover = False
        h = self.h
        self.c_body = h.charpr(self.pt, self.bodyfont)
        self.p_body = h.parapr("JUSTIFY", indent=int(self.pt * 100), line=self.line)
        self.p_plain = h.parapr("JUSTIFY", line=self.line)
        self.s_heading = [None]
        for lv, add in ((1, 4), (2, 2), (3, 1), (4, 0)):
            c = h.charpr(self.pt + add, self.headfont, bold=True)
            pp = h.parapr("LEFT", prev=int((18 if lv == 1 else 12) * 100), nxt=600, line=self.line, keep_next=True, keep_word=True)
            self.s_heading.append((h.style(f"제목 {lv}", f"Heading {lv}", pp, c), pp, c))
        tab = h.tabpr([(self.textw // 2, "CENTER", "NONE"), (self.textw, "RIGHT", "NONE")])
        self.p_eq = h.parapr("LEFT", prev=400, nxt=400, line=self.line, tab=tab)
        self.p_eq_c = h.parapr("CENTER", prev=400, nxt=400, line=self.line)
        self.s_eq = h.style("수식", "Equation", self.p_eq, self.c_body)
        self.p_center = h.parapr("CENTER", prev=300, nxt=300, line=self.line)
        self.p_cell = h.parapr("JUSTIFY", line=130)
        self.bf_none = h.borderfill()

    # ---- ids / helpers
    def nid(self):
        self.pid += 1; return self.pid

    def obj(self):
        self.oid += 1; return self.oid

    def num(self, n):
        if isinstance(n, str): return n  # already final text (appendix 'A.1')
        return f"{self.chapter}.{n}" if self.chapter else str(n)

    def para(self, runs, pp, style=0, line=None, kind="para", top=True):
        if top and self.pending_anchor and kind == "para":
            runs = self.pending_anchor + (runs or ""); self.pending_anchor = None
        if top and self.newnum_next and self.page_break_next:  # first paragraph after the cover: page 1
            runs = '<hp:run charPrIDRef="0"><hp:ctrl><hp:newNum num="1" numType="PAGE"/></hp:ctrl><hp:t/></hp:run>' + (runs or "")
            self.newnum_next = False
        pb = "1" if (top and self.page_break_next) else "0"
        if top: self.page_break_next = False
        x = f'<hp:p id="{self.nid()}" paraPrIDRef="{pp}" styleIDRef="{style}" pageBreak="{pb}" columnBreak="0" merged="0">{runs or self.run("")}</hp:p>'
        if top:
            self.top.append(x); self.counts["paragraphs"] += 1
            if line: self.srcmap.append(dict(para=len(self.top), line=line, kind=kind))
        return x

    @staticmethod
    def run(text, cp=0):
        return f'<hp:run charPrIDRef="{cp}"><hp:t>{esc(text)}</hp:t></hp:run>' if text else f'<hp:run charPrIDRef="{cp}"/>'

    # ---- equations
    def equation(self, tex, display, line, number=None, size=None):
        script, w = convert(tex)
        self.eqs.append(dict(index=len(self.eqs), display=display, number=number, line=line, latex=tex, script=script, warnings=w))
        self.counts["equations" if display else "inline_equations"] += 1
        tall = re.search(r"over|int|sum|prod|matrix|cases|root|sqrt|eqalign", script)
        mg = 56 if display else 170  # inline: ~0.6 mm gap so the equation never touches Korean text
        size = size or self.pt  # inline math takes the size of its text (footnotes, captions, table cells)
        width = max(1000, int(len(script) * size * 40)); height = int(size * 100 * (2.2 if tall else 1.4))
        return (f'<hp:equation id="{self.obj()}" zOrder="0" numberingType="EQUATION" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" '
                f'lock="0" dropcapstyle="None" version="Equation Version 60" baseLine="65" textColor="#000000" '
                f'baseUnit="{int(size*100)}" lineMode="CHAR" font="HancomEQN"><hp:sz width="{width}" widthRelTo="ABSOLUTE" '
                f'height="{height}" heightRelTo="ABSOLUTE" protect="0"/><hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" '
                f'allowOverlap="0" holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="PARA" vertAlign="TOP" horzAlign="LEFT" '
                f'vertOffset="0" horzOffset="0"/><hp:outMargin left="{mg}" right="{mg}" top="0" bottom="0"/>'
                f'<hp:shapeComment>수식입니다.</hp:shapeComment><hp:script>{esc(script)}</hp:script></hp:equation>')

    # ---- inline text
    def fix_particles(self, text):
        """'@fig:x은' → the particle that fits how the number is read ('그림 2는', '식 (4.1)은')."""
        def batchim(v):
            for ch in reversed(v):
                if ch.isdigit(): return {"0": 1, "1": 2, "3": 1, "6": 1, "7": 2, "8": 2}.get(ch, 0)
                if "가" <= ch <= "힣":
                    j = (ord(ch) - 0xAC00) % 28; return 0 if j == 0 else 2 if j == 8 else 1
            return None  # cannot tell: keep what the author wrote
        pairs = {"은": ("은", "는"), "는": ("은", "는"), "이": ("이", "가"), "가": ("이", "가"), "을": ("을", "를"),
                 "를": ("을", "를"), "과": ("과", "와"), "와": ("과", "와"), "으로": ("으로", "로"), "로": ("으로", "로")}
        def fix(m):
            val = self.labels.get(f"#{m.group(2)}:{m.group(3)}")
            if val and m.group(2) == "sec": val = self.sec_text(val)
            k = batchim(val) if val else None
            if k is None: return m.group(0)
            yes, no = pairs[m.group(4)]
            pick = (yes if k == 1 else no) if yes == "으로" else (yes if k else no)  # ㄹ받침 + 로
            return m.group(1) + pick
        return re.sub(r"(@(eq|fig|tbl|sec):([A-Za-z0-9_-]+(?:[.:][A-Za-z0-9_-]+)*))(으로|은|는|이|가|을|를|과|와|로)(?![가-힣])",
                      fix, text)

    def inline(self, text, line, base=None, size=None):
        size = size or self.pt; base = base if base is not None else self.h.charpr(size, self.bodyfont)
        if "{#" in text and re.search(r"\{#[\w:.-]+\}", text):  # a label where none can stand (inline math, list item)
            self.warn.append(f"line {line}: label {re.search(r'[{]#[^}]*[}]', text).group(0)} ignored: labels go on display equations, captions and headings")
            text = re.sub(r"\s*\{#[\w:.-]+\}", "", text)
        if "@tbl:" in text or "@fig:" in text:  # '표 [@tbl:a]' would print '표 표 1'
            text = re.sub(r"(?<![가-힣])표\s*(?=\[?@tbl:)", "", text)
            text = re.sub(r"(?<![가-힣])그림\s*(?=\[?@fig:)", "", text)
        if "[@" in text:  # '[@tbl:x]' (pandoc-crossref style) is a cross-reference, not a citation
            text = re.sub(r"\[@((?:eq|fig|tbl|sec):[A-Za-z0-9_-]+(?:[.:][A-Za-z0-9_-]+)*)\]", r"@\1", text)
        if "@" in text: text = self.fix_particles(text)
        if "<" in text and re.search(r"</?(sup|sub|b|strong|i|em)>", text):
            # HTML inline tags (LLM / web copy) become the manuscript's own marks; math is protected,
            # and a tag that wraps nothing but math is dropped (the math stays inline)
            maths = []
            def keep(m): maths.append(m.group(0)); return f"\x00{len(maths) - 1}\x00"
            t = re.sub(r"(?<!\\)\$[^$]+(?<!\\)\$", keep, text)
            t = re.sub(r"<(sup|sub|b|strong|i|em)>\s*(\x00\d+\x00)\s*</\1>", r"\2", t)
            for tg, mk in (("sup", "^"), ("sub", "~"), ("b", "**"), ("strong", "**"), ("i", "*"), ("em", "*")):
                t = re.sub(rf"<{tg}>(.*?)</{tg}>", lambda m: mk + m.group(1) + mk, t)
            text = re.sub(r"\x00(\d+)\x00", lambda m: maths[int(m.group(1))], t)
        if "\\" in text and re.search(r"\\(SI|si|num|qty|unit|SIrange|ce)\{", text):
            # siunitx macros typed outside $…$: treat them as inline math
            text = "".join(seg if k % 2 else re.sub(r"\\(?:SI|si|num|qty|unit|SIrange|ce)(?:\{(?:[^{}]|\{[^{}]*\})*\})+", lambda m: f"${m.group(0)}$", seg)
                           for k, seg in enumerate(re.split(r"((?<!\\)\$[^$]+(?<!\\)\$)", text)))
        out, pos, last_eq = [], 0, -1
        for m in INLINE.finditer(text):
            if m.start() > pos: out.append(self.run(text[pos:m.start()].replace("\\$", "$"), base))
            pos = m.end()
            if m.group(1) is not None:
                out.append(f'<hp:run charPrIDRef="{base}">{self.equation(m.group(1), False, line, size=size)}<hp:t/></hp:run>')
                last_eq = m.end()
            elif m.group(2):
                if last_eq == m.start():  # 'mc^2' + '4)' would read as an exponent: keep a space between
                    out.append(self.run(" ", base))
                if self.in_caption:  # Hancom drops notes inside captions: become a note under the object
                    body = self.note_body(m.group(2), line)
                    self.cap_notes.append(body); out.append(self.run("*" * len(self.cap_notes), self.h.charpr(size, self.bodyfont, sup=True)))
                    continue
                out.append(self.footnote(m.group(2), line, size, base))
            elif m.group(3):
                keys, nums = [], []
                for k in m.group(3).split(";"):
                    # '[@lee, p. 12]' / '[@lee 12쪽]': key, then a locator printed after the number
                    km = re.match(r"\s*@?([^\s,]+)\s*,?\s*(.*)$", k)
                    k, loc = km.group(1), km.group(2).strip()
                    keys.append(k)
                    if k not in self.cites: self.cites[k] = len(self.cites) + 1
                    nums.append(str(self.cites[k]) + (f", {loc}" if loc else ""))
                self.counts["citations"] += len(keys)
                out.append(self.run("[" + ", ".join(nums) + "]", base))
            elif m.group(4):
                lab = f"#{m.group(4)}:{m.group(5)}"
                val = self.labels.get(lab)
                if val is None: self.warn.append(f"line {line}: undefined reference {lab[1:]}"); val = "??"
                elif m.group(4) == "sec" and not re.match(r"\s*(절|장|항|부록)", text[m.end():]):
                    val = self.sec_text(val)
                out.append(self.run(val, base))
            else:
                bold, ital, sup, sub, code = m.group(6), m.group(7), m.group(8), m.group(9), m.group(10)
                t = bold or ital or sup or sub or code
                cp = self.h.charpr(size * (0.9 if code else 1), "함초롬돋움" if code else self.bodyfont,
                                   bold=bool(bold), italic=bool(ital), sup=bool(sup), sub=bool(sub))
                if (bold or ital) and re.search(r"(?<!\\)\$.+?(?<!\\)\$|\[\^|\[@|@(eq|fig|tbl|sec):", t):
                    out.append(self.inline(t, line, cp, size))  # '**$x$ 에 대해:**' : math/notes inside bold
                else:
                    out.append(self.run(t, cp))
        if pos < len(text): out.append(self.run(text[pos:].replace("\\$", "$"), base))
        return "".join(out)

    @staticmethod
    def sec_text(val):
        """'@sec:x' reads as '2절' / '2.1절' / '부록 A' (unless the author already wrote 절/장 after it)."""
        if re.fullmatch(r"[A-Z]", val): return f"부록 {val}"
        return f"{val}절" if re.fullmatch(r"[\dA-Z][\d.]*", val) else val

    def note_body(self, fid, line):
        defs = self.foot.get(fid) or []
        self.used_notes.add(fid)
        # nearest definition at/after the reference, else the last one before it
        body = next((t for ln, t in defs if ln >= line), defs[-1][1] if defs else None)
        if body is None: self.warn.append(f"line {line}: footnote [^{fid}] has no definition"); body = "??"
        return body

    def footnote(self, fid, line, size=None, base=None):
        """A run holding a footnote / endnote. Referring to the same note again (same id, same text)
        repeats its number as a superscript mark instead of printing the note twice."""
        # endnote when the document sets `notes: endnotes`, or per note with an id like [^e:1]
        end = fid.startswith("e:") or str(self.meta.get("notes", "")).lower().startswith("end")
        key = "endnotes" if end else "footnotes"
        body = self.note_body(fid, line)
        prev = self.note_no.get((key, fid))
        if prev and prev[1] == body and body != "??":
            n = prev[0]
            mark = self.roman(n) if end and self.counts["footnotes"] else str(n)
            return self.run(f"{mark})", self.h.charpr(size or self.pt, self.bodyfont, sup=True))
        self.counts[key] += 1
        self.note_no[(key, fid)] = (self.counts[key], body)
        return f'<hp:run charPrIDRef="{base}"><hp:ctrl>{self._note(fid, line, end, key, body)}</hp:ctrl><hp:t/></hp:run>'

    @staticmethod
    def roman(n):
        out = ""
        for v, r in ((10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
            while n >= v: out += r; n -= v
        return out

    def _note(self, fid, line, end, key, body):
        cp = self.h.charpr(self.pt - 1, self.bodyfont)
        inner = self.inline(" " + body, line, cp, self.pt - 1)
        n = self.counts[key]
        tag, nt, st = ("endNote", "ENDNOTE", 16) if end else ("footNote", "FOOTNOTE", 15)
        return (f'<hp:{tag} number="{n}" suffixChar="41" instId="{self.obj()}">' + self.sublist(
            f'<hp:p id="0" paraPrIDRef="10" styleIDRef="{st}" pageBreak="0" columnBreak="0" merged="0"><hp:run charPrIDRef="{cp}">'
            f'<hp:ctrl><hp:autoNum num="{n}" numType="{nt}"><hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" '
            f'suffixChar=")" supscript="0"/></hp:autoNum></hp:ctrl></hp:run>{inner}</hp:p>') + f"</hp:{tag}>")

    @staticmethod
    def sublist(paras, valign="TOP", w=0, h=0):
        return (f'<hp:subList id="" textDirection="HORIZONTAL" lineWrap="BREAK" vertAlign="{valign}" linkListIDRef="0" '
                f'linkListNextIDRef="0" textWidth="{w}" textHeight="{h}" hasTextRef="0" hasNumRef="0">{paras}</hp:subList>')

    def caption(self, kind, n, text, side, width, line):
        label = {"TABLE": "표", "PICTURE": "그림"}[kind]
        cp = self.h.charpr(self.pt - 0.5, self.bodyfont)
        lab = self.run(f"{label} ", cp)
        num = (self.run(self.num(n), cp) if self.chapter or isinstance(n, str) else
               f'<hp:run charPrIDRef="{cp}"><hp:ctrl><hp:autoNum num="{n}" numType="{kind}"><hp:autoNumFormat type="DIGIT" '
               f'userChar="" prefixChar="" suffixChar="" supscript="0"/></hp:autoNum></hp:ctrl></hp:run>')
        self.in_caption = True
        body = self.inline(f". {text}" if text else "", line, cp, self.pt - 0.5)
        self.in_caption = False
        pp = self.h.parapr("CENTER", line=130, nxt=0)  # captions centred under/over the object
        p = f'<hp:p id="0" paraPrIDRef="{pp}" styleIDRef="22" pageBreak="0" columnBreak="0" merged="0">{lab}{num}{body}</hp:p>'
        return f'<hp:caption side="{side}" fullSz="0" width="8504" gap="567" lastWidth="{width}">{self.sublist(p)}</hp:caption>'

    # ---- tables
    def table(self, rows, aligns, line, caption=None, n=None, box=False, cell_paras=None, hdr=1, attrs=""):
        nr, nc = len(rows), max(len(r) for r in rows)
        rows = [r + [""] * (nc - len(r)) for r in rows]
        style = (re.search(r"style=(\w+)", attrs or "") or re.search(r"(\w+)", str(self.meta.get("table_style", "lines")))).group(1)
        grid = style.lower() in ("grid", "격자")
        # merged cells: '^^' joins the cell above, '<<' joins the cell to the left
        owner = [[(r, c) for c in range(nc)] for r in range(nr)]
        if not box:
            for r in range(nr):
                for c in range(nc):
                    v = rows[r][c].strip()
                    if v == "<<" and c > 0: owner[r][c] = owner[r][c - 1]
                    elif v == "^^" and r > 0: owner[r][c] = owner[r - 1][c]
        span = {}
        for r in range(nr):
            for c in range(nc):
                o = owner[r][c]; r0, c0, r1, c1 = span.get(o, (r, c, r, c))
                span[o] = (min(r0, r), min(c0, c), max(r1, r), max(c1, c))
        num = re.compile(r"[-+−]?(\d[\d,]*\.?\d*|\.\d+)([eE][-+]?\d+)?\s*(±|\\pm|\+-)?\s*[\d.]*\s*%?")
        def is_num(cell):
            t = re.sub(r"^\$|\$$", "", cell.strip())
            return bool(num.fullmatch(t))
        size = self.pt - 0.5
        if box:
            widths = [self.textw]
        else:
            # column widths from the printed text (math included): every column keeps its natural width
            # when the table fits; otherwise only the long-text columns shrink, never below their longest
            # word; if even that does not fit the table type gets smaller
            def ems(t):
                def math(m):
                    x = re.sub(r"\\[A-Za-z]+", "x", m.group(1)); return re.sub(r"[{}^_\s]", "", x) + "xx"
                t = re.sub(r"\$(.+?)\$", math, t)
                t = re.sub(r"[*`~]|<br\s*/?>", "", t)
                return sum(1.0 if ord(ch) > 0x2E7F else 0.55 for ch in t)
            def words(t):
                t = re.sub(r"\$(.+?)\$", lambda m: m.group(0).replace(" ", ""), t)
                return [w for w in re.split(r"\s+|<br\s*/?>", t) if w] or [""]
            pad = 1020 + 400
            own = [[rows[r][c] for r in range(nr) if owner[r][c] == (r, c) and span[(r, c)][1] == span[(r, c)][3]] for c in range(nc)]
            for _ in range(3):
                em = size * 100
                nat = [int(max([max(ems(x) for x in re.split(r"<br\s*/?>", t)) for t in col] or [0]) * em) + pad for col in own]
                mn = [int(max([ems(w) for t in col for w in words(t)] or [0]) * em) + pad for col in own]
                if sum(mn) <= self.textw or size <= self.pt - 2.5: break
                size -= 1  # wide table: smaller type before squeezing words
            nat = [max(w, int(self.textw * 0.08)) for w in nat]
            widths = list(nat)
            if sum(widths) > self.textw:
                # short columns (numbers, units, '5 min') keep their natural width; only the long-text
                # columns give way, so a step-time column does not wrap to '5 / min'
                short = [c for c in range(nc) if nat[c] <= self.textw * 0.2]
                rest = self.textw - sum(nat[c] for c in short)
                long_ = [c for c in range(nc) if c not in short]
                if long_ and rest > 0 and all(nat[c] * rest / sum(nat[d] for d in long_) >= mn[c] for c in long_):
                    for c in long_: widths[c] = int(nat[c] * rest / sum(nat[d] for d in long_))
            if sum(widths) > self.textw:
                fixed = set()
                for _ in range(nc):
                    rest = self.textw - sum(mn[c] for c in fixed)
                    flex = [c for c in range(nc) if c not in fixed]
                    k = rest / max(1, sum(nat[c] for c in flex))
                    low = [c for c in flex if nat[c] * k < mn[c]]
                    if not low:
                        for c in flex: widths[c] = int(nat[c] * k)
                        for c in fixed: widths[c] = mn[c]
                        break
                    fixed.update(low)
                else:
                    k = self.textw / sum(mn); widths = [int(m * k) for m in mn]
            m = re.search(r"width=(\d+)%", attrs or "")
            if m:  # stretch / shrink to the asked share of the text width
                want = self.textw * int(m.group(1)) // 100; k = want / sum(widths); widths = [int(w * k) for w in widths]
        if n and caption and not box:
            lab = len(f"표 {n}. ") * 0.55
            need = int((ems(caption) + lab) * (self.pt - 0.5) * 100) + 600
            if sum(widths) < need:
                k = min(self.textw, need) / sum(widths); widths = [int(w * k) for w in widths]
        tw = sum(widths); self.last_tw = tw
        auto = [None if c < len(aligns) and aligns[c] else
                ("CENTER" if any(owner[r][c] == (r, c) and rows[r][c].strip() for r in range(hdr, nr)) and
                 all(is_num(rows[r][c]) for r in range(hdr, nr) if owner[r][c] == (r, c) and rows[r][c].strip()) else "LEFT")
                for c in range(nc)]
        thin, thick = "SOLID:0.12 mm", "SOLID:0.4 mm"
        trs = []
        for r in range(nr):
            tcs = []
            for c in range(nc):
                if owner[r][c] != (r, c):
                    continue  # covered by a merged cell
                _, _, r1, c1 = span[(r, c)]; cs, rs = c1 - c + 1, r1 - r + 1
                if box:
                    bf = self.h.borderfill(thin, thin, thin, thin, fill="#F2F2F2")
                    paras = cell_paras
                else:
                    head = r < hdr
                    if grid:  # full grid, shaded header block
                        bf = self.h.borderfill(thin, thin, thin, thin, fill="#EDEDED" if head else None)
                    else:
                        # three-line table: thick top/bottom, thin rule under the header block, and a
                        # partial thin rule under a header cell that spans several columns (cmidrule)
                        top = thick if r == 0 else "NONE"
                        bot = (thick if r1 == nr - 1 else thin if r1 == hdr - 1
                               else thin if head and cs > 1 else "NONE")
                        bf = self.h.borderfill(top, bot)
                    al = "CENTER" if head or cs > 1 else (aligns[c] if c < len(aligns) and aligns[c] else auto[c])
                    cp = self.h.charpr(size, self.bodyfont, bold=head)
                    pp = self.h.parapr(al, line=130, keep_word=True)
                    paras = "".join(f'<hp:p id="0" paraPrIDRef="{pp}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">'
                                    f'{self.inline(part.strip(), line, cp, size) or self.run("", cp)}</hp:p>'
                                    for part in re.split(r"<br\s*/?>", rows[r][c]))
                tcs.append(f'<hp:tc name="" header="{int(r < hdr and not box)}" hasMargin="0" protect="0" editable="0" dirty="0" '
                           f'borderFillIDRef="{bf}">{self.sublist(paras, "CENTER")}<hp:cellAddr colAddr="{c}" rowAddr="{r}"/>'
                           f'<hp:cellSpan colSpan="{cs}" rowSpan="{rs}"/><hp:cellSz width="{sum(widths[c:c + cs])}" height="{1000 * rs}"/>'
                           f'<hp:cellMargin left="510" right="510" top="141" bottom="141"/></hp:tc>')
            trs.append("<hp:tr>" + "".join(tcs) + "</hp:tr>")
        cap = self.caption("TABLE", n, caption, "TOP", tw, line) if n else ""
        im = "850" if box else "141"
        # a long table must be able to break across pages: an inline ('treat as character') table
        # cannot, so tables of more than 15 rows float in the column and split by rows with the
        # header rows repeated
        split = not box and nr > 15
        pos = ('<hp:pos treatAsChar="0" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" '
               f'vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP" horzAlign="CENTER" vertOffset="0" horzOffset="0"/>'
               if split else
               '<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" '
               f'vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/>')
        # only captioned tables take part in Hancom's table count: a box or an uncaptioned table with
        # numberingType="TABLE" silently shifts every later '표 n' (render-verified)
        ntype = "TABLE" if n and not box else "NONE"
        return (f'<hp:tbl id="{self.obj()}" zOrder="0" numberingType="{ntype}" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" '
                f'lock="0" dropcapstyle="None" pageBreak="CELL" repeatHeader="1" rowCnt="{nr}" colCnt="{nc}" cellSpacing="0" '
                f'borderFillIDRef="{self.bf_none}" noAdjust="0"><hp:sz width="{tw}" widthRelTo="ABSOLUTE" height="{1000*nr}" '
                f'heightRelTo="ABSOLUTE" protect="0"/>{pos}<hp:outMargin left="283" right="283" top="283" bottom="283"/>{cap}'
                f'<hp:inMargin left="510" right="510" top="{im}" bottom="{im}"/>' + "".join(trs) + "</hp:tbl>")

    # ---- figures
    def load_image(self, b):
        """Read an image for embedding; applies crop / rotate / border from the attributes and turns
        vector or uncommon formats (svg, pdf, gif, bmp, tif, webp) into PNG. Returns (bid, px_w, px_h) or None."""
        path = (self.srcdir / b["path"]).resolve()
        if not path.exists():
            self.warn.append(f"line {b['line']}: image not found {b['path']}")
            return None
        from PIL import Image, ImageOps
        a = b.get("attrs", "")
        ext = path.suffix.lower().lstrip(".").replace("jpeg", "jpg")
        if ext in ("svg", "pdf"):
            import fitz
            doc = fitz.open(path); pix = doc[0].get_pixmap(dpi=300, alpha=False)
            im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            if ext == "pdf": im = im.crop(ImageOps.invert(im.convert("L")).getbbox() or (0, 0, *im.size))  # trim page margins
            ext = "png"
        else:
            im = Image.open(path); im.load()
        changed = path.suffix.lower() not in (".png", ".jpg", ".jpeg") or im.mode not in ("RGB", "RGBA", "L", "P")
        m = re.search(r"crop=([\d.]+),([\d.]+),([\d.]+),([\d.]+)", a)
        if m:  # percent cut from left, top, right, bottom
            l, t, r, btm = (float(x) / 100 for x in m.groups()); W, H = im.size
            im = im.crop((int(W * l), int(H * t), int(W * (1 - r)), int(H * (1 - btm)))); changed = True
        m = re.search(r"rotate=(-?\d+)", a)
        if m and int(m.group(1)) % 360:  # clockwise degrees
            im = im.rotate(-int(m.group(1)), expand=True, fillcolor="white" if im.mode in ("RGB", "L") else None); changed = True
        if re.search(r"(^|\s)border(\s|$|=)", a):  # thin frame about 0.25 mm wide when printed
            val, unit = b["width"]; wmm = (self.textw * val / 100 / 283.465) if unit == "%" else val
            px = max(1, round(im.size[0] * 0.25 / max(wmm, 1)))
            im = ImageOps.expand(im.convert("RGB"), border=px, fill="black"); changed = True
        if changed:
            import io as _io
            buf = _io.BytesIO()
            if ext == "jpg" and im.mode in ("RGB", "L"): im.save(buf, "JPEG", quality=92)
            else: im.save(buf, "PNG"); ext = "png"
            data = buf.getvalue()
        else:
            data = path.read_bytes()
        bid = f"image{len(self.images)+1}"; self.images.append((bid, ext, data))
        return bid, im.size[0], im.size[1]

    def pic_xml(self, bid, pw, ph, w, cap="", numbered=True, wrap=None):
        h = int(w * ph / pw); ow, oh = pw * 75, ph * 75
        if wrap:  # text flows around the picture on the other side (Hancom: 어울림)
            tw, pos = "SQUARE", (f'<hp:pos treatAsChar="0" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" '
                                 f'vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP" horzAlign="{wrap.upper()}" vertOffset="0" '
                                 f'horzOffset="0"/>')
            om = (f'<hp:outMargin left="{567 if wrap == "right" else 0}" right="{567 if wrap == "left" else 0}" top="0" bottom="283"/>')
        else:
            tw, pos = "TOP_AND_BOTTOM", ('<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" '
                                         'holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP" '
                                         'horzAlign="LEFT" vertOffset="0" horzOffset="0"/>')
            om = '<hp:outMargin left="0" right="0" top="0" bottom="0"/>'
        return (f'<hp:pic id="{self.obj()}" zOrder="0" numberingType="{"PICTURE" if numbered else "NONE"}" textWrap="{tw}" textFlow="BOTH_SIDES" '
               f'lock="0" dropcapstyle="None" href="" groupLevel="0" instid="{self.obj()}" reverse="0"><hp:offset x="0" y="0"/>'
               f'<hp:orgSz width="{ow}" height="{oh}"/><hp:curSz width="{w}" height="{h}"/><hp:flip horizontal="0" vertical="0"/>'
               f'<hp:rotationInfo angle="0" centerX="{w//2}" centerY="{h//2}" rotateimage="1"/><hp:renderingInfo>'
               f'<hc:transMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/><hc:scaMatrix e1="{w/ow:.6f}" e2="0" e3="0" e4="0" '
               f'e5="{h/oh:.6f}" e6="0"/><hc:rotMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/></hp:renderingInfo>'
               f'<hc:img binaryItemIDRef="{bid}" bright="0" contrast="0" effect="REAL_PIC" alpha="0"/><hp:imgRect>'
               f'<hc:pt0 x="0" y="0"/><hc:pt1 x="{ow}" y="0"/><hc:pt2 x="{ow}" y="{oh}"/><hc:pt3 x="0" y="{oh}"/></hp:imgRect>'
               f'<hp:imgClip left="0" right="{ow}" top="0" bottom="{oh}"/><hp:inMargin left="0" right="0" top="0" bottom="0"/>'
               f'<hp:imgDim dimwidth="{ow}" dimheight="{oh}"/><hp:effects/><hp:sz width="{w}" widthRelTo="ABSOLUTE" height="{h}" '
               f'heightRelTo="ABSOLUTE" protect="0"/>{pos}{om}<hp:shapeComment>그림입니다.</hp:shapeComment>'
               f'{cap}</hp:pic>')

    def fig_width(self, b, avail=None):
        val, unit = b["width"]; avail = avail or self.textw
        return int(avail * val / 100) if unit == "%" else hu(val)

    def figure(self, b, n):
        img = self.load_image(b)
        if img is None:
            return self.para(self.run(f"[그림 없음: {b['path']}]"), self.p_center, line=b["line"], kind="figure")
        bid, pw, ph = img
        w = min(self.fig_width(b), self.textw)
        cap = self.caption("PICTURE", n, b["caption"], "BOTTOM", w, b["line"])
        m = re.search(r"wrap=(left|right)", b.get("attrs", ""))
        pic = self.pic_xml(bid, pw, ph, w, cap, wrap=m.group(1) if m else None)
        if m:  # anchor in the next body paragraph so its text flows beside the picture
            self.pending_anchor = f'<hp:run charPrIDRef="0">{pic}<hp:t/></hp:run>'
            return None
        return self.para(f'<hp:run charPrIDRef="0">{pic}<hp:t/></hp:run>', self.p_center, line=b["line"], kind="figure")

    def figure_group(self, b, n):
        """Sub-figures side by side: a borderless one-row table, each cell a picture + '(a) …' line;
        the table carries the numbered figure caption (numberingType PICTURE keeps Hancom's count)."""
        subs = [x for x in b["blocks"] if x["kind"] == "figure"]
        cells, widths = [], []
        cp = self.h.charpr(self.pt - 1, self.bodyfont)
        pp_c = self.h.parapr("CENTER", line=130)
        for k, f in enumerate(subs):
            wcell = min(self.fig_width(f), self.textw)
            img = self.load_image(f)
            letter = f"({chr(97 + k)})"
            capt = f["caption"].strip()
            if not re.match(r"\(\w\)", capt): capt = f"{letter} {capt}".strip()
            if img:
                bid, pw, ph = img
                picp = f'<hp:p id="0" paraPrIDRef="{pp_c}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0"><hp:run charPrIDRef="0">{self.pic_xml(bid, pw, ph, wcell - 1020, numbered=False)}<hp:t/></hp:run></hp:p>'
            else:
                picp = f'<hp:p id="0" paraPrIDRef="{pp_c}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">{self.run("[그림 없음: " + f["path"] + "]", cp)}</hp:p>'
            capp = f'<hp:p id="0" paraPrIDRef="{pp_c}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">{self.inline(capt, f["line"], cp, self.pt - 1)}</hp:p>'
            cells.append(picp + capp); widths.append(wcell)
        if sum(widths) > self.textw:
            k = self.textw / sum(widths); widths = [int(x * k) for x in widths]
        tw = sum(widths)
        tcs = "".join(f'<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="{self.bf_none}">'
                      f'{self.sublist(c, "BOTTOM")}<hp:cellAddr colAddr="{k}" rowAddr="0"/><hp:cellSpan colSpan="1" rowSpan="1"/>'
                      f'<hp:cellSz width="{w}" height="1000"/><hp:cellMargin left="510" right="510" top="141" bottom="141"/></hp:tc>'
                      for k, (c, w) in enumerate(zip(cells, widths)))
        cap = self.caption("PICTURE", n, b["caption"], "BOTTOM", tw, b["line"])
        t = (f'<hp:tbl id="{self.obj()}" zOrder="0" numberingType="PICTURE" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" '
             f'lock="0" dropcapstyle="None" pageBreak="NONE" repeatHeader="0" rowCnt="1" colCnt="{len(cells)}" cellSpacing="0" '
             f'borderFillIDRef="{self.bf_none}" noAdjust="0"><hp:sz width="{tw}" widthRelTo="ABSOLUTE" height="1000" '
             f'heightRelTo="ABSOLUTE" protect="0"/><hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" '
             f'holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" '
             f'horzOffset="0"/><hp:outMargin left="283" right="283" top="283" bottom="283"/>{cap}'
             f'<hp:inMargin left="510" right="510" top="141" bottom="141"/><hp:tr>{tcs}</hp:tr></hp:tbl>')
        return self.para(f'<hp:run charPrIDRef="0">{t}<hp:t/></hp:run>', self.p_center, line=b["line"], kind="figure")

    # ---- numbering pre-pass
    def number(self, blocks):
        cnt = dict(eq=0, fig=0, tbl=0); hn = [0, 0, 0, 0, 0]
        heads = [b["text"] for b in blocks if b["kind"] == "heading"]
        manual = [t for t in heads if re.match(r"(§\s*\d+\.?|\d+(\.\d+)*\.?|[IVXⅠ-Ⅻ]+\.|제\s*\d+\s*[장절])\s", t)]
        if heads and len(manual) * 2 >= len(heads) and self.hnum != "none" and not self.meta.get("heading_numbers"):
            self.hnum = "none"
            self.warn.append("note: headings already carry their own numbers: automatic heading numbers turned off")
        # with `chapter: N`, section numbers carry the chapter like the equations do (4.1, 4.1.1).
        # A single leading '#' heading followed by '##' sections is the chapter title itself: it
        # gets "N" and the '##' sections 4.1, 4.2, ...
        ch = self.chapter
        h1 = [b for b in blocks if b["kind"] == "heading" and b["level"] == 1]
        ch_title = bool(ch) and len(h1) == 1 and next(b for b in blocks if b["kind"] == "heading") is h1[0]
        app = {"on": False, "n": 0}  # after '\appendix': 부록 A, A.1, (A.1), 그림 A.1
        def anum(c):
            return f"{chr(64 + app['n'])}.{c}" if app["on"] else self.num(c)
        def walk(bs):
            for b in bs:
                k = b["kind"]
                if k == "appendix":
                    app["on"] = True; continue
                if app["on"] and k == "heading" and b["level"] == 1 and self.hnum != "none" and b.get("label") != "-":
                    app["n"] += 1; L = chr(64 + app["n"]); hn[1] = app["n"]
                    for q in range(2, 5): hn[q] = 0
                    for q in cnt: cnt[q] = 0
                    b["num"] = f"부록 {L}."
                    if b["label"]: self.labels[b["label"]] = f"부록 {L}"
                    continue
                if app["on"] and k == "heading" and self.hnum != "none" and b.get("label") != "-":
                    lv = b["level"]; hn[lv] += 1
                    for q in range(lv + 1, 5): hn[q] = 0
                    b["num"] = ".".join([chr(64 + app["n"])] + [str(x) for x in hn[2:lv + 1]])
                    if b["label"]: self.labels[b["label"]] = b["num"]
                    continue
                if k == "heading" and b["label"] != "{-}" and b.get("label") != "-":
                    if b["label"] == "-" or self.hnum == "none": b["num"] = ""; continue
                    lv = b["level"]; hn[lv] += 1
                    for j in range(lv + 1, 5): hn[j] = 0
                    if self.hnum == "korean":
                        n = hn[lv]; b["num"] = [None, f"{ROMAN[n-1] if n <= 12 else n}.", f"{n}.", f"{n})", f"({n})"][lv]
                    else:
                        if ch_title:
                            b["num"] = ".".join([str(ch)] + [str(x) for x in hn[2:lv + 1]])
                        elif ch:
                            b["num"] = ".".join([str(ch)] + [str(x) for x in hn[1:lv + 1]])
                        else:
                            b["num"] = ".".join(str(x) for x in hn[1:lv + 1])
                    if b["label"]: self.labels[b["label"]] = b["num"].rstrip(".")
                elif k == "equation":
                    numbered = b["label"] != "-" and (self.eqmode == "all" or (self.eqmode == "labeled" and b["label"]))
                    if numbered:
                        if b.get("fixed_num"): b["num"] = b["fixed_num"]
                        else: cnt["eq"] += 1; b["num"] = f"({anum(cnt['eq'])})"
                        if b["label"]: self.labels[b["label"]] = b["num"]
                elif k in ("figure", "figures"):
                    cnt["fig"] += 1; b["n"] = cnt["fig"]
                    if app["on"]: b["ntext"] = anum(cnt["fig"])
                    if b["label"]: self.labels[b["label"]] = f"그림 {anum(cnt['fig'])}"
                    if k == "figures":  # sub-figure labels: '그림 2(a)'
                        subs = [x for x in b["blocks"] if x["kind"] == "figure"]
                        for q, f in enumerate(subs):
                            if f.get("label"): self.labels[f["label"]] = f"그림 {anum(cnt['fig'])}({chr(97 + q)})"
                elif k == "table":
                    cnt["tbl"] += 1; b["n"] = cnt["tbl"]
                    if app["on"]: b["ntext"] = anum(cnt["tbl"])
                    if b["label"]: self.labels[b["label"]] = f"표 {anum(cnt['tbl'])}"
                elif k == "box":
                    walk(b["blocks"])
        walk(blocks)

    # ---- block rendering
    def flush_cap_notes(self, ln, top):
        """Notes written in a figure caption, set small and centred under the figure."""
        notes, self.cap_notes = self.cap_notes, []
        cpn = self.h.charpr(self.pt - 1.5, self.bodyfont)
        return [self.para(self.inline(f"{'*' * (i + 1)} {t}", ln, cpn, self.pt - 1.5),
                          self.h.parapr("CENTER", nxt=400 if i == len(notes) - 1 else 0, line=130), 0, ln, "note", top)
                for i, t in enumerate(notes)]

    def blocks_xml(self, blocks, top=True):
        out = []
        for b in blocks:
            k, ln = b["kind"], b["line"]
            if k == "pagebreak": self.page_break_next = True; continue
            if k == "appendix": continue
            if k == "heading":
                sid, pp, cp = self.s_heading[b["level"]]
                txt = (b.get("num", "") + " " if b.get("num") else "") + b["text"]
                self.counts["headings"] += 1
                out.append(self.para(self.inline(txt, ln, cp, self.pt), pp, sid, ln, "heading", top))
            elif k == "para":
                out.append(self.para(self.inline(b["text"], ln, self.c_body), self.p_body if top else self.p_plain, 0, ln, "para", top))
            elif k == "equation":
                eq = f'<hp:run charPrIDRef="{self.c_body}">{self.equation(b["tex"], True, ln, b.get("num"))}<hp:t/></hp:run>'
                if b.get("num"):
                    tab = '<hp:tab width="0" leader="0" type="0"/>'
                    runs = (f'<hp:run charPrIDRef="{self.c_body}"><hp:t>{tab}</hp:t></hp:run>' + eq +
                            f'<hp:run charPrIDRef="{self.c_body}"><hp:t>{tab}{esc(b["num"])}</hp:t></hp:run>')
                    out.append(self.para(runs, self.p_eq, self.s_eq, ln, "equation", top))
                else:
                    out.append(self.para(eq, self.p_eq_c, self.s_eq, ln, "equation", top))
            elif k == "figure":
                self.counts["figures"] += 1
                x = self.figure(b, b.get("ntext") or b["n"])
                if x is not None: out.append(x)
                out.extend(self.flush_cap_notes(ln, top))
            elif k == "figures":
                self.counts["figures"] += 1
                out.append(self.figure_group(b, b.get("ntext") or b["n"]))
                out.extend(self.flush_cap_notes(ln, top))
            elif k == "table":
                self.counts["tables"] += 1
                t = self.table(b["rows"], b["aligns"], ln, b["caption"] or "", b.get("ntext") or b["n"], hdr=b.get("hdr", 1),
                               attrs=b.get("tattrs", ""))
                out.append(self.para(f'<hp:run charPrIDRef="0">{t}<hp:t/></hp:run>', self.p_center, 0, ln, "table", top))
                notes = [f"{'*' * (i + 1)} {t}" for i, t in enumerate(self.cap_notes)] + ([b["note"]] if b.get("note") else [])
                self.cap_notes = []
                ind = max(0, (self.textw - self.last_tw) // 2 + 283)
                cpn = self.h.charpr(self.pt - 1.5, self.bodyfont)
                for i, t in enumerate(notes):  # small notes aligned with the table's left edge
                    out.append(self.para(self.inline(t, ln, cpn, self.pt - 1.5),
                                         self.h.parapr("LEFT", left=ind, right=ind, prev=0, nxt=400 if i == len(notes) - 1 else 0,
                                                       line=130), 0, ln, "note", top))
            elif k == "item":
                d = b["depth"]; mk = ("•" if d == 0 else "–") if not b["marker"][0].isdigit() else b["marker"]
                pp = self.h.parapr("JUSTIFY", indent=-hu(4), left=hu(6 * (d + 1)), line=self.line)
                out.append(self.para(self.inline(f"{mk} {b['text']}", ln, self.c_body), pp, 0, ln, "item", top))
            elif k == "quote":
                pp = self.h.parapr("JUSTIFY", left=hu(10), right=hu(10), prev=300, nxt=300, line=self.line)
                cp = self.h.charpr(self.pt - 0.5, self.bodyfont)
                out.append(self.para(self.inline(b["text"], ln, cp, self.pt - 0.5), pp, 0, ln, "quote", top))
            elif k == "code":
                cp = self.h.charpr(9, "함초롬돋움"); pp = self.h.parapr("LEFT", line=130)
                paras = "".join(f'<hp:p id="0" paraPrIDRef="{pp}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">'
                                f'{self.run(l.replace(" ", " "), cp)}</hp:p>' for l in (b["lines"] or [""]))
                t = self.table([[""]], [], ln, box=True, cell_paras=paras)
                out.append(self.para(f'<hp:run charPrIDRef="0">{t}<hp:t/></hp:run>', self.p_center, 0, ln, "code", top))
            elif k == "box":
                cp = self.h.charpr(self.pt, self.headfont, bold=True)
                title = (f'<hp:p id="0" paraPrIDRef="{self.p_plain}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">'
                         f'{self.run(b["title"], cp)}</hp:p>' if b["title"] else "")
                inner = title + "".join(self.blocks_xml(b["blocks"], top=False))
                t = self.table([[""]], [], ln, box=True, cell_paras=inner)
                out.append(self.para(f'<hp:run charPrIDRef="0">{t}<hp:t/></hp:run>', self.p_center, 0, ln, "box", top))
            elif k == "refs":
                items = dict(b["items"])
                order = sorted(items, key=lambda key: self.cites.get(key, 10**6))
                self.uncited = [key for key in order if key not in self.cites]
                for key in order:
                    if key not in self.cites: self.cites[key] = len(self.cites) + 1
                for key in sorted(order, key=lambda key: self.cites[key]):
                    pp = self.h.parapr("JUSTIFY", indent=-hu(8), left=hu(8), line=self.line)
                    cp = self.h.charpr(self.pt - 0.5, self.bodyfont)
                    out.append(self.para(self.inline(f"[{self.cites[key]}] {items[key]}", ln, cp, self.pt - 0.5), pp, 0, ln, "reference", top))
                self.refkeys = set(items)
        return out

    def kv_table(self, rows, keyw, valw):
        """Borderless two-column table (cover page fields)."""
        cp = self.h.charpr(self.pt + 1.5, self.bodyfont)
        ppk, ppv = self.h.parapr("DISTRIBUTE", line=160), self.h.parapr("LEFT", line=160)
        trs = ""
        for r, (k, v) in enumerate(rows):
            cells = ""
            for c, (txt, pp, w) in enumerate(((str(k), ppk, keyw), (f": {v}", ppv, valw))):
                para = f'<hp:p id="0" paraPrIDRef="{pp}" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">{self.run(txt, cp)}</hp:p>'
                cells += (f'<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="{self.bf_none}">'
                          f'{self.sublist(para, "CENTER")}<hp:cellAddr colAddr="{c}" rowAddr="{r}"/><hp:cellSpan colSpan="1" rowSpan="1"/>'
                          f'<hp:cellSz width="{w}" height="1600"/><hp:cellMargin left="283" right="283" top="283" bottom="283"/></hp:tc>')
            trs += f"<hp:tr>{cells}</hp:tr>"
        return (f'<hp:tbl id="{self.obj()}" zOrder="0" numberingType="NONE" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" '
                f'lock="0" dropcapstyle="None" pageBreak="NONE" repeatHeader="0" rowCnt="{len(rows)}" colCnt="2" cellSpacing="0" '
                f'borderFillIDRef="{self.bf_none}" noAdjust="0"><hp:sz width="{keyw + valw}" widthRelTo="ABSOLUTE" height="{1600 * len(rows)}" '
                f'heightRelTo="ABSOLUTE" protect="0"/><hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" '
                f'holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" '
                f'horzOffset="0"/><hp:outMargin left="0" right="0" top="0" bottom="0"/>'
                f'<hp:inMargin left="283" right="283" top="283" bottom="283"/>{trs}</hp:tbl>')

    def cover_page(self):
        """Cover page: title, subtitle, then the `cover:` fields; no header / page number on it, and the
        page after it is numbered 1."""
        m = self.meta; h = self.h; cov = m.get("cover")
        self.para(self.run(str(m.get("title", "")), h.charpr(self.pt + 12, self.headfont, bold=True)),
                  h.parapr("CENTER", prev=hu(45), nxt=900, line=140, keep_word=True))
        if m.get("subtitle"):
            self.para(self.run(str(m["subtitle"]), h.charpr(self.pt + 4, self.headfont)), h.parapr("CENTER", nxt=600, line=140, keep_word=True))
        rows = list(cov.items()) if isinstance(cov, dict) else []
        if not rows:
            if m.get("authors"): rows.append(("작성자", ", ".join(map(str, m["authors"]))))
            if m.get("date"): rows.append(("날짜", m["date"]))
        if rows:
            keyw = max(hu(24), hu(5.5 * max(len(str(k)) for k, _ in rows)))
            valw = hu(min(85, max(45, 4.6 * max(len(str(v)) for _, v in rows))))
            t = self.kv_table(rows, keyw, valw)
            self.para(f'<hp:run charPrIDRef="0">{t}<hp:t/></hp:run>', h.parapr("CENTER", prev=hu(75), line=self.line))
        self.page_break_next = True; self.newnum_next = True; self.has_cover = True

    def title_block(self):
        m = self.meta; h = self.h
        if m.get("cover"):
            self.cover_page()
            m = {k: v for k, v in m.items() if k not in ("title", "subtitle", "authors", "date")}
        if m.get("title"):
            self.para(self.inline(str(m["title"]), 0, h.charpr(self.pt + 8, self.headfont, bold=True), self.pt + 8), h.parapr("CENTER", nxt=600, line=140, keep_word=True))
        if m.get("subtitle"):
            self.para(self.inline(str(m["subtitle"]), 0, h.charpr(self.pt + 2, self.headfont), self.pt + 2), h.parapr("CENTER", nxt=600, line=140, keep_word=True))
        for a in m.get("authors") or []:
            self.para(self.run(str(a), self.c_body), h.parapr("CENTER", line=self.line))
        if m.get("date"):
            self.para(self.run(str(m["date"]), self.c_body), h.parapr("CENTER", nxt=800, line=self.line))
        if m.get("abstract"):
            pp = h.parapr("JUSTIFY", left=hu(10), right=hu(10), line=self.line)
            self.para(self.run("초록", h.charpr(self.pt, self.headfont, bold=True)), h.parapr("LEFT", left=hu(10), prev=400, line=self.line))
            for ptxt in str(m["abstract"]).strip().split("\n\n"):
                self.para(self.inline(" ".join(ptxt.split()), 0, self.c_body), pp)
        if m.get("keywords"):
            kw = m["keywords"]; kw = ", ".join(kw) if isinstance(kw, list) else str(kw)
            self.para(self.run(f"주제어: {kw}", self.c_body), h.parapr("JUSTIFY", left=hu(10), right=hu(10), nxt=800, line=self.line))

    def toc(self, blocks):
        """Table of contents: entries end in a right tab with dot leader and the placeholder
        @@TOC@@, which finalize.py replaces with the page number found in a first render."""
        t = self.meta.get("toc")
        lists = [(key, ttl) for key, ttl in (("lof", "그림 차례"), ("lot", "표 차례")) if self.meta.get(key)]
        if not t and not lists:
            return
        depth = int(t) if str(t).isdigit() and int(t) > 0 else 2
        heads = [b for b in blocks if b["kind"] == "heading" and b["level"] <= depth] if t else []
        h = self.h
        tab = h.tabpr([(self.fullw, "RIGHT", "DOT")])
        tabx = '<hp:tab width="0" leader="0" type="0"/>'
        def clean(txt):
            txt = re.sub(r"\$([^$]*)\$", r"\1", txt)
            txt = re.sub(r"\\[A-Za-z]+|[*`{}^~_]", "", txt)
            return re.sub(r"\[\^[^\]]*\]|\[@[^\]]*\]", "", txt).strip()
        def caption_list(key, ttl):
            kinds = ("figure", "figures") if key == "lof" else ("table",)
            items = []
            def walk(bs):
                for b in bs:
                    if b["kind"] in kinds and b.get("n") and (b.get("caption") or "").strip():
                        n = b.get("ntext") or self.num(b["n"])
                        items.append(f"{'그림' if key == 'lof' else '표'} {n}. {clean(b['caption'])}")
                    if b["kind"] == "box": walk(b["blocks"])
            walk(blocks)
            if not items: return
            self.para(self.run(ttl, h.charpr(self.pt + 4, self.headfont, bold=True)),
                      h.parapr("CENTER", prev=900, nxt=900, line=self.line))
            cp = h.charpr(self.pt, self.bodyfont); pp = h.parapr("LEFT", line=self.line, tab=tab)
            for it in items:
                self.para(f'<hp:run charPrIDRef="{cp}"><hp:t>{esc(it)}{tabx}@@TOC@@</hp:t></hp:run>', pp, kind="toc")
        if not heads:
            for key, ttl in lists: caption_list(key, ttl)
            self.page_break_next = True
            return
        title = str(self.meta.get("toc_title", "차례"))
        self.para(self.run(title, h.charpr(self.pt + 4, self.headfont, bold=True)),
                  h.parapr("CENTER", prev=600, nxt=900, line=self.line))
        for b in heads:
            lv = b["level"]
            txt = (b.get("num", "") + " " if b.get("num") else "") + b["text"]
            txt = clean(txt)
            cp = h.charpr(self.pt + (0.5 if lv == 1 else 0), self.headfont if lv == 1 else self.bodyfont, bold=(lv == 1))
            pp = h.parapr("LEFT", left=hu(6) * (lv - 1), prev=(300 if lv == 1 else 0), line=self.line, tab=tab)
            self.para(f'<hp:run charPrIDRef="{cp}"><hp:t>{esc(txt)}{tabx}@@TOC@@</hp:t></hp:run>', pp, kind="toc")
        for key, ttl in lists: caption_list(key, ttl)
        self.page_break_next = True

    def section_xml(self):
        x = (BASE / "Contents/section0.xml").read_text(encoding="utf-8")
        # endnotes: thin 5 cm rule, a little space between notes, and roman numerals when the document
        # also has footnotes (two series of "1)" would be confused); placed right after the text
        efmt = "ROMAN_SMALL" if self.counts["footnotes"] and self.counts["endnotes"] else "DIGIT"
        x = re.sub(r"<hp:endNotePr>.*?</hp:endNotePr>",
                   f'<hp:endNotePr><hp:autoNumFormat type="{efmt}" userChar="" prefixChar="" suffixChar=")" supscript="0"/>'
                   '<hp:noteLine length="14173" type="SOLID" width="0.12 mm" color="#000000"/>'
                   '<hp:noteSpacing betweenNotes="283" belowLine="567" aboveLine="850"/>'
                   '<hp:numbering type="CONTINUOUS" newNum="1"/><hp:placement place="END_OF_DOCUMENT" beneathText="0"/>'
                   '</hp:endNotePr>', x, flags=re.S)
        x = re.sub(r"<hp:linesegarray>.*?</hp:linesegarray>", "", x, flags=re.S)
        W, H = hu(self.paper[0]), hu(self.paper[1]); l, r, t, btm = (hu(v) for v in self.margins)
        x = re.sub(r'(<hp:pagePr [^>]*)width="\d+" height="\d+"', rf'\1width="{W}" height="{H}"', x)
        x = re.sub(r'left="\d+" right="\d+" top="\d+" bottom="\d+"/></hp:pagePr>',
                   f'left="{l}" right="{r}" top="{t}" bottom="{btm}"/></hp:pagePr>', x)
        if self.cols > 1 and getattr(self, "title_end", 0) > 0:
            # title block spans the page; the body switches to N columns with a colPr control
            col = (f'<hp:p id="0" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">'
                   f'<hp:run charPrIDRef="0"><hp:ctrl><hp:colPr id="" type="NEWSPAPER" layout="LEFT" '
                   f'colCount="{self.cols}" sameSz="1" sameGap="1134"/></hp:ctrl><hp:t/></hp:run></hp:p>')
            self.top.insert(self.title_end, col)
        else:
            x = x.replace('colCount="1" sameSz="1" sameGap="0"', f'colCount="{self.cols}" sameSz="1" sameGap="1134"')
        ctrls = ""
        if self.has_cover:
            x = x.replace('hideFirstHeader="0" hideFirstFooter="0" hideFirstMasterPage="0"', 'hideFirstHeader="1" hideFirstFooter="1" hideFirstMasterPage="1"')
            x = x.replace('hideFirstPageNum="0"', 'hideFirstPageNum="1"')
        if self.meta.get("header"):
            cp = self.h.charpr(self.pt - 1.5, self.bodyfont)
            hp = (f'<hp:p id="0" paraPrIDRef="9" styleIDRef="14" pageBreak="0" columnBreak="0" merged="0">'
                  f'{self.run(str(self.meta["header"]), cp)}</hp:p>')
            ctrls += f'<hp:ctrl><hp:header id="1" applyPageType="BOTH">{self.sublist(hp, "TOP", self.textw, 4252)}</hp:header></hp:ctrl>'
        if self.meta.get("page_numbers", True):
            ctrls += '<hp:ctrl><hp:pageNum pos="BOTTOM_CENTER" formatType="DIGIT" sideChar="-"/></hp:ctrl>'
        x = x.replace('</hp:run><hp:run charPrIDRef="0"><hp:t/></hp:run></hp:p>',
                      f'</hp:run><hp:run charPrIDRef="0">{ctrls}<hp:t/></hp:run></hp:p>', 1)
        if self.pending_anchor:  # a wrapped picture with no paragraph after it
            self.para(self.pending_anchor.replace("<hp:t/></hp:run>", "<hp:t/></hp:run>", 1), self.p_plain, kind="para")
        body = "".join(self.top)
        if efmt != "DIGIT":
            body = body.replace('numType="ENDNOTE"><hp:autoNumFormat type="DIGIT"', f'numType="ENDNOTE"><hp:autoNumFormat type="{efmt}"')
        return x.replace("</hs:sec>", body + "</hs:sec>")


def load_csv_tables(blocks, base: Path):
    """Fill '::: csv file' table blocks from the file; numeric columns are right-aligned."""
    import csv
    warns = []
    for b in blocks:
        if b["kind"] == "box": warns += load_csv_tables(b["blocks"], base)
        if b["kind"] != "table" or not b.get("csv"): continue
        p = (base / b["csv"]).resolve()
        if not p.exists():
            warns.append(f"line {b['line']}: csv file not found {b['csv']}"); b["rows"] = [[f"[CSV 없음: {b['csv']}]"]]; continue
        for enc in ("utf-8-sig", "cp949"):
            try:
                text = p.read_text(encoding=enc); break
            except UnicodeDecodeError:
                continue
        dialect = "excel-tab" if p.suffix.lower() == ".tsv" else "excel"
        rows = [r for r in csv.reader(text.splitlines(), dialect=dialect) if any(c.strip() for c in r)]
        if not rows:
            warns.append(f"line {b['line']}: csv file is empty {b['csv']}"); b["rows"] = [[""]]; continue
        nc = max(len(r) for r in rows)
        b["aligns"] = [None] * nc  # numeric columns are centred by table()
        b["rows"] = rows
    return warns


def build(src_path: Path, out_path: Path, preset_cli=None):
    src = src_path.read_text(encoding="utf-8")
    meta, body, off = parse_front(src)
    front_warn = meta.pop("_warn", None)
    preset = preset_cli or meta.get("preset", "paper")
    if preset not in PRESETS: raise ValueError(f"unknown preset {preset}")
    # HTML comments (page markers etc.) never print; keep the line count for srcmap
    body = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), body, flags=re.S)
    # LaTeX delimiters \( … \) and \[ … \] (common in LLM and LaTeX copy) become $ … $ and $$ … $$
    if "\\(" in body or "\\[" in body:
        body = re.sub(r"(?m)^(\s*)\\\[\s*$|^(\s*)\\\]\s*(\{#[^}]*\})?\s*$", lambda m: (m.group(1) or m.group(2) or "") + "$$" + (" " + m.group(3) if m.group(3) else ""), body)
        body = re.sub(r"(?m)^(\s*)\\\[(.+?)\\\]\s*(\{#[^}]*\})?\s*$", lambda m: f"{m.group(1)}$$ {m.group(2).strip()} $$" + (" " + m.group(3) if m.group(3) else ""), body)
        body = re.sub(r"\\\((.+?)\\\)", lambda m: "$" + m.group(1).strip() + "$", body)
    # a label on the line after a display equation, and '$$ … \\]' / '\\[ … $$' mixed delimiters
    body = re.sub(r"(\$\$[ \t]*)\n((?:[ \t]*\n)?)[ \t]*(\{#eq:[^}\n]*\})[ \t]*(?=\n|$)", r"\1 \3\n\2", body)
    body = re.sub(r"(?m)^(\s*\$\$.*?)\\[\])]\s*(\{#[^}]*\})?\s*$", lambda m: m.group(1).rstrip() + " $$" + (" " + m.group(2) if m.group(2) else ""), body)
    # Korean-style caption line '표 1: 제목 {#tbl:x}' / 'Table 1. 제목 {#tbl:x}' is the table caption
    body = re.sub(r"(?m)^\s*(?:표|Table)\s*\d*\s*[:.]\s*(.+?)\s*(\{#tbl:[^}]*\})\s*$", r"Table: \1 \2", body)
    # a label after the last table row ('| … | {#tbl:x}') belongs to the table caption above or below it
    if re.search(r"(?m)^\s*\|.*\|\s*\{#tbl:[^}]*\}\s*$", body):
        ls_ = body.split("\n")
        for k_, l_ in enumerate(ls_):
            mm = re.match(r"(\s*\|.*\|)\s*(\{#tbl:[^}]*\})\s*$", l_)
            if not mm: continue
            ls_[k_] = mm.group(1); j_ = k_
            while j_ > 0 and (ls_[j_ - 1].strip().startswith("|") or not ls_[j_ - 1].strip()): j_ -= 1
            up = j_ - 1 if j_ > 0 and ls_[j_ - 1].lstrip().startswith("Table:") else None
            dn = k_ + 1
            while dn < len(ls_) and not ls_[dn].strip(): dn += 1
            dn = dn if dn < len(ls_) and ls_[dn].lstrip().startswith("Table:") else None
            cap = up if up is not None else dn
            if cap is not None and "{#" not in ls_[cap]: ls_[cap] = ls_[cap].rstrip() + " " + mm.group(2)
            elif cap is None: ls_[k_] += "\n\nTable: " + mm.group(2)
        body = "\n".join(ls_)
    # a bare LaTeX display environment outside $$ … $$
    body = re.sub(r"(?ms)^(\s*)(\\begin\{(equation|align|gather|multline|eqnarray)\*?\}.*?\\end\{\3\*?\})[ \t]*(\{#eq:[^}]*\})?",
                  lambda m: m.group(1) + "$$ " + m.group(2).replace("\n", " ") + " $$" + (" " + m.group(4) if m.group(4) else "")
                  if not re.search(r"\$\$\s*$", body[:m.start()].rstrip(" \t")[-3:] or "") else m.group(0), body)
    # '$x$ {#eq:a}' alone on a line: a display equation written with single dollars
    body = re.sub(r"(?m)^(\s*)(?<!\$)\$([^$\n]+)\$\s*(\{#eq:[^}]*\})\s*$", r"\1$$ \2 $$ \3", body)
    blocks, foot = parse_blocks(body, off)
    csv_warn = load_csv_tables(blocks, src_path.parent)
    # documents that start at '##' get 1, 2, ... rather than 0.1, 0.2
    hl = [b["level"] for b in blocks if b["kind"] == "heading"]
    if hl and min(hl) > 1:
        for b in blocks:
            if b["kind"] == "heading": b["level"] -= min(hl) - 1
    b = Builder(meta, preset, src_path.parent); b.foot = foot
    if front_warn: b.warn.append(front_warn)
    b.warn.extend(csv_warn)
    # a text-wrapped figure sits beside the next paragraphs; when Hancom pushes it to the next page it can
    # land beside a display equation, whose number then drops below it (render-verified)
    for j, fb in enumerate(blocks):
        if fb["kind"] == "figure" and "wrap=" in fb.get("attrs", ""):
            near = [x["kind"] for x in blocks[j + 1:j + 3]]
            if "equation" in near or "table" in near:
                b.warn.append(f"line {fb['line']}: wrap figure is followed closely by a display equation or table: "
                              "keep at least 2 plain paragraphs after it, or drop wrap")
    b.number(blocks)
    # citations numbered by first appearance in the source (footnote definitions excluded), so the
    # references block may stand anywhere and the warning about uncited entries is right
    for m_ in re.finditer(r"\[(@[^\]}]+)[\]}]", "\n".join(l for l in body.splitlines() if not l.lstrip().startswith("[^"))):
        for k_ in m_.group(1).split(";"):
            k_ = re.split(r"[\s,]", k_.strip().lstrip("@").strip())[0]
            if k_ and k_ not in b.cites and k_ not in b.labels and not re.match(r"(fig|tbl|eq|sec|lst|app|thm|ex):", k_): b.cites[k_] = len(b.cites) + 1
    b.title_block(); b.toc(blocks); b.title_end = len(b.top); b.blocks_xml(blocks)
    used = set(b.cites) - getattr(b, "refkeys", set())
    for k in used: b.warn.append(f"citation @{k} has no entry in ::: references")
    unused = sorted(set(b.foot) - b.used_notes)
    if unused: b.warn.append(f"note: footnotes defined but never referenced: {', '.join('[^' + u + ']' for u in unused)}")
    uncited = getattr(b, "uncited", [])
    if uncited: b.warn.append(f"note: references never cited in the text: {', '.join(sorted(uncited))}")
    section = b.section_xml(); header = b.h.render()
    hpf = (BASE / "Contents/content.hpf").read_text(encoding="utf-8")
    if meta.get("title"): hpf = re.sub(r"<opf:title>.*?</opf:title>|<opf:title/>", lambda _m: f"<opf:title>{esc(str(meta['title']))}</opf:title>", hpf)
    items = "".join(f'<opf:item id="{bid}" href="BinData/{bid}.{ext}" media-type="image/{ext}" isEmbeded="1"/>' for bid, ext, _ in b.images)
    hpf = hpf.replace('media-type="application/xml"/>', 'media-type="application/xml"/>' + items, 1)
    plain = re.sub(r"<[^>]+>", "", "".join(re.findall(r"<hp:t>(.*?)</hp:t>", section)))[:1000]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", (BASE / "mimetype").read_bytes(), compress_type=zipfile.ZIP_STORED)
        for rel in ["version.xml", "META-INF/container.xml", "META-INF/container.rdf", "META-INF/manifest.xml",
                    "settings.xml", "Preview/PrvImage.png"]:
            z.writestr(rel, (BASE / rel).read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("Contents/content.hpf", hpf, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("Contents/header.xml", header, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("Contents/section0.xml", section, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("Preview/PrvText.txt", plain, compress_type=zipfile.ZIP_DEFLATED)
        for bid, ext, data in b.images:
            z.writestr(f"BinData/{bid}.{ext}", data, compress_type=zipfile.ZIP_STORED)
    out_path.write_bytes(buf.getvalue())
    for e in b.eqs:
        for w in e["warnings"]: b.warn.append(f"line {e['line']}: equation: {w}")
    return dict(ok=True, output=str(out_path), preset=preset, counts=b.counts,
                labels={k.lstrip("#"): v for k, v in b.labels.items()}, warnings=b.warn, equations=b.eqs, srcmap=b.srcmap)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("src", type=Path); ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--preset"); a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        rep = build(a.src, a.out or a.src.with_suffix(".hwpx"), a.preset)
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    except Exception as e:  # noqa: BLE001
        import traceback; traceback.print_exc()
        print(json.dumps({"ok": False, "error": repr(e)}, ensure_ascii=False)); sys.exit(1)
