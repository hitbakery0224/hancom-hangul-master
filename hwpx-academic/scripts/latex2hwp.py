"""LaTeX math -> Hancom (한글) equation script.

Usage as module:  from latex2hwp import convert;  script, warnings = convert(r"\frac{a}{b}")
CLI:              python latex2hwp.py "\frac{a}{b}"      (prints script, warnings on stderr)

Design notes
- Hancom joins adjacent letters into one "word" and recognises keywords inside it
  (e.g. 'pi', 'in', 'to'), so every run of plain letters is emitted one letter at a time.
- Hancom ignores ordinary spaces; real spacing comes from '~' (space) and '`' (thin space).
- Anything the converter cannot map is kept as plain text and reported in warnings,
  so QA can flag it instead of silently producing a wrong formula.
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path

# ---------------------------------------------------------------- tables
GREEK = {  # lower case
    "alpha": "alpha", "beta": "beta", "gamma": "gamma", "delta": "delta", "epsilon": "epsilon",
    "varepsilon": "varepsilon", "zeta": "zeta", "eta": "eta", "theta": "theta", "vartheta": "vartheta",
    "iota": "iota", "kappa": "kappa", "lambda": "lambda", "mu": "mu", "nu": "nu", "xi": "xi",
    "omicron": "omicron", "pi": "pi", "varpi": "varpi", "rho": "rho", "varrho": "rho", "sigma": "sigma",
    "varsigma": "varsigma", "tau": "tau", "upsilon": "upsilon", "phi": "phi", "varphi": "varphi",
    "chi": "chi", "psi": "psi", "omega": "omega",
}
GREEK_UP = {  # upper case: Hancom uses all-caps keywords
    "Gamma": "GAMMA", "Delta": "DELTA", "Theta": "THETA", "Lambda": "LAMBDA", "Xi": "XI", "Pi": "PI",
    "Sigma": "SIGMA", "Upsilon": "UPSILON", "Phi": "PHI", "Psi": "PSI", "Omega": "OMEGA",
}
SYMBOLS = {
    # operators
    "times": "times", "cdot": "cdot", "div": "div", "pm": "+-", "mp": "-+", "ast": "*", "star": "star",
    "circ": "circ", "bullet": "bullet", "oplus": "oplus", "otimes": "otimes", "odot": "odot",
    "cup": "cup", "cap": "cap", "setminus": "setminus", "wedge": "wedge", "vee": "vee",
    "land": "wedge", "lor": "vee", "neg": "neg", "lnot": "neg",
    # relations
    "leq": "<=", "le": "<=", "geq": ">=", "ge": ">=", "leqq": "<=", "geqq": ">=",
    "leqslant": "<=", "geqslant": ">=", "neq": "!=", "ne": "!=", "approx": "approx",
    "equiv": "equiv", "sim": "sim", "simeq": "simeq", "cong": "cong", "propto": "propto", "lesssim": "≲", "gtrsim": "≳",
    "ll": "<<", "gg": ">>", "in": "in", "ni": "owns", "notin": "notin", "subset": "subset",
    "supset": "supset", "subseteq": "subseteq", "supseteq": "supseteq", "perp": "bot",
    "parallel": "parallel", "mid": "|", "doteq": "doteq",
    # arrows
    "to": "->", "rightarrow": "->", "leftarrow": "<-", "leftrightarrow": "<->",
    "Rightarrow": "` RARROW `", "Leftarrow": "` LARROW `", "Leftrightarrow": "` LRARROW `",
    "implies": "` RARROW `", "iff": "` LRARROW `", "Longrightarrow": "` RARROW `",
    "Longleftrightarrow": "` LRARROW `", "longleftrightarrow": "<->",
    "mapsto": "` MAPSTO `", "uparrow": "uparrow", "downarrow": "downarrow",
    "longrightarrow": "->", "longleftarrow": "<-",
    # misc
    "infty": "inf", "partial": "partial", "nabla": "nabla", "forall": "FORALL", "exists": "EXIST", "nexists": "not EXIST",
    "emptyset": "emptyset", "varnothing": "emptyset", "hbar": "hbar", "ell": "ell", "Re": "rm Re it`",
    "Im": "rm Im it`", "angle": "angle", "prime": "prime", "degree": "deg", "therefore": "therefore",
    "because": "because", "dagger": "dagger", "aleph": "aleph", "wp": "wp",
    "ldots": "cdots", "dots": "cdots", "cdots": "cdots", "vdots": "vdots", "ddots": "ddots",
    "langle": "⟨", "rangle": "⟩", "lbrace": "lbrace", "rbrace": "rbrace",
    "{": "lbrace", "}": "rbrace", "|": "||", "lvert": "|", "rvert": "|", "lVert": "||", "rVert": "||",
    "vert": "|", "Vert": "||", "triangle": "triangle", "square": "square", "%": "%", "#": "#", "&": "&",
    "_": "_", "$": "$",
}
FUNCS = ["sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan", "sinh", "cosh",
         "tanh", "coth", "log", "ln", "lg", "exp", "det", "max", "min", "sup", "inf", "arg", "deg",
         "dim", "ker", "gcd", "mod", "Pr", "hom", "lim", "liminf", "limsup"]
BIGOPS = {"sum": "sum", "prod": "prod", "coprod": "coprod", "int": "int", "iint": "dint",
          "iiint": "tint", "oint": "oint", "bigcup": "union", "bigcap": "inter", "lim": "lim",
          "max": "max", "min": "min", "sup": "sup", "inf": "inf", "limsup": "limsup", "liminf": "liminf"}
ACCENTS = {"hat": "hat", "widehat": "hat", "check": "check", "tilde": "tilde", "widetilde": "tilde",
           "acute": "acute", "grave": "grave", "dot": "dot", "ddot": "ddot", "bar": "bar",
           "overline": "bar", "vec": "vec", "overrightarrow": "vec", "underline": "under",
           "overleftrightarrow": "dyad"}
FONTS = {"mathrm": "rm", "textrm": "rm", "mathit": "it", "textit": "it", "mathbf": "bold",
         "textbf": "bold", "boldsymbol": "bold", "bm": "bold", "mathsf": "rm", "mathtt": "rm",
         "mathcal": "rm", "mathbb": "bold", "mathfrak": "rm", "operatorname": "rm"}
SPACES = {",": "`", ":": "`", ">": "`", ";": "~", "quad": "~~", "qquad": "~~~~", "!": "",
          " ": "~", "enspace": "~", "thinspace": "`"}
MATRIX_ENVS = {"array": "matrix", "matrix": "matrix", "smallmatrix": "matrix", "pmatrix": "pmatrix",
               "bmatrix": "bmatrix", "vmatrix": "dmatrix", "Vmatrix": "dmatrix", "Bmatrix": "matrix"}
ALIGN_ENVS = {"aligned", "align", "align*", "split", "gathered", "gather", "gather*", "eqnarray",
              "eqnarray*", "alignat", "alignedat", "multline", "multline*"}
DELIMS = {"/": "/", "(": "(", ")": ")", "[": "[", "]": "]", "\\{": "lbrace", "\\}": "rbrace", "|": "|",
          "\\|": "||", "\\langle": "langle", "\\rangle": "rangle", "\\lvert": "|", "\\rvert": "|",
          "\\lVert": "||", "\\rVert": "||", "\\vert": "|", "\\Vert": "||", ".": "", "\\lfloor": "lfloor",
          "\\rfloor": "rfloor", "\\lceil": "lceil", "\\rceil": "rceil", "<": "langle", ">": "rangle"}

# Optional overrides learned from Hancom render tests (data/latex_overrides.json)
_OVR = Path(__file__).with_name("latex_overrides.json")
if _OVR.exists():
    _o = json.loads(_OVR.read_text(encoding="utf-8"))
    for name, table in (("symbols", SYMBOLS), ("greek", GREEK), ("greek_up", GREEK_UP),
                        ("accents", ACCENTS), ("fonts", FONTS), ("bigops", BIGOPS)):
        table.update(_o.get(name, {}))

# ---------------------------------------------------------------- tokenizer
TOK = re.compile(r"\\[A-Za-z]+\*?|\\.|[A-Za-z]|[0-9]+(?:\.[0-9]+)?|\s+|.", re.S)


def tokenize(s: str) -> list[str]:
    s = re.sub(r"(?<!\\)%.*", "", s)  # LaTeX comments
    return [t for t in TOK.findall(s)]


class Parser:
    def __init__(self, src: str):
        self.t = tokenize(src)
        self.i = 0
        self.warn: list[str] = []

    # -- helpers
    def peek(self, skip_ws=True):
        j = self.i
        while skip_ws and j < len(self.t) and self.t[j].isspace():
            j += 1
        return self.t[j] if j < len(self.t) else None

    def next(self, skip_ws=True):
        while skip_ws and self.i < len(self.t) and self.t[self.i].isspace():
            self.i += 1
        if self.i >= len(self.t):
            return None
        tok = self.t[self.i]
        self.i += 1
        return tok

    def group_raw(self) -> str:
        """Return raw text of the next {...} group (or single token)."""
        tok = self.next()
        if tok != "{":
            return tok or ""
        depth, out = 1, []
        while self.i < len(self.t):
            tok = self.t[self.i]; self.i += 1
            if tok == "{": depth += 1
            elif tok == "}":
                depth -= 1
                if depth == 0: break
            out.append(tok)
        return "".join(out)

    def arg(self) -> str:
        """Parse the next argument (group or single atom) and return Hancom script."""
        tok = self.peek()
        if tok == "{":
            self.next()
            return "{" + self.seq(stop="}") + "}"
        if tok is None:
            return "{}"
        if re.fullmatch(r"[0-9]{2,}(?:\.[0-9]+)?", tok):  # \frac12 -> first digit only
            self.next(); self.t.insert(self.i, tok[1:])
            return "{" + tok[0] + "}"
        return "{" + self.atom(scripts=False) + "}"

    def opt_arg(self) -> str | None:
        if self.peek() == "[":
            self.next()
            return self.seq(stop="]")
        return None

    # -- grammar
    def seq(self, stop: str | None = None, stop_cmds=()) -> str:
        parts: list[str] = []
        while True:
            tok = self.peek()
            if tok is None:
                if stop: self.warn.append(f"unclosed group (expected '{stop}')")
                break
            if stop and tok == stop:
                self.next(); break
            if tok in stop_cmds:
                break
            parts.append(self.atom())
        return " ".join(p for p in parts if p != "").strip()

    def scripts(self, base: str) -> str:
        """Attach ^ and _ that follow an atom."""
        out = base
        while self.peek() in ("^", "_"):
            op = self.next()
            if self.peek() == "\\limits" or self.peek() == "\\nolimits":
                self.next()
            out += f" {op}{self.arg()}"
        # prime marks: f'(x)
        return out

    def atom(self, scripts: bool = True) -> str:
        if not scripts:
            saved = self.scripts
            self.scripts = lambda b: b
            try:
                return self.atom()
            finally:
                self.scripts = saved
        tok = self.next()
        if tok is None:
            return ""
        if tok == "{":
            return self.scripts("{" + self.seq(stop="}") + "}")
        if tok in ("^", "_"):  # script with empty base
            return f"{{}} {tok}{self.arg()}"
        if tok == "'":
            n = 1
            while self.peek(skip_ws=False) == "'":
                self.next(); n += 1
            return "prime " * n
        if tok == "~":
            return "~"
        if tok == "&":
            return "&"
        if tok in ("\\\\", "\\cr"):
            if self.peek() == "[": self.opt_arg()
            return "#"
        if re.fullmatch(r"[A-Za-z]", tok):
            return self.scripts(tok)
        if re.fullmatch(r"[0-9.]+", tok):
            return self.scripts(tok)
        if tok.startswith("\\"):
            return self.command(tok[1:])
        if tok in "()[]":
            return self.scripts(tok)
        if tok == "<": return self.scripts("<")
        if tok == ">": return self.scripts(">")
        if tok == "|": return self.scripts("|")
        if tok == "}":
            self.warn.append("unbalanced '}'"); return ""
        if tok in "+-=*/!,;:.?" or not tok.isascii():
            return self.scripts(tok)
        if tok.isspace():
            return ""
        return self.scripts(tok)

    def command(self, name: str) -> str:
        star = name.endswith("*")
        base = name.rstrip("*")
        if base in ("frac", "dfrac", "tfrac", "cfrac"):
            a = self.arg(); b = self.arg()
            return self.scripts(f"{{{a} over {b}}}")
        if base in ("binom", "dbinom", "tbinom"):
            a = self.arg(); b = self.arg()
            return self.scripts(f"{{{a} choose {b}}}")
        if base == "sqrt":
            n = self.opt_arg(); x = self.arg()
            return self.scripts(f"root {{{n}}} of {x}" if n else f"sqrt {x}")
        if base in ("left", "bigl", "Bigl", "biggl", "Biggl"):
            d = self.delim()
            return f"left {d}" if base == "left" else d
        if base in ("right", "bigr", "Bigr", "biggr", "Biggr"):
            d = self.delim()
            return self.scripts(f"right {d}" if base == "right" else d)
        if base in ("big", "Big", "bigg", "Bigg", "middle", "bigm", "Bigm"):
            return self.delim()
        if base in ("text", "textnormal", "mbox", "hbox", "textup", "textsf", "texttt"):
            raw = self.group_raw()
            return self.scripts(self.text_literal(raw))
        if base in FONTS:
            f = FONTS[base]
            if base == "operatorname":
                raw = self.group_raw()
                return self.scripts(f"rm {{{self.word(raw)}}} it")
            inner = self.arg()
            if f == "rm":
                # no braces: '{rm e it}^{x}' floats the superscript (render-verified)
                return self.scripts(f"rm {self.rm_word(inner)} it")
            return self.scripts(f"{{{f} {inner}}}")
        if base in ACCENTS:
            return self.scripts(f"{ACCENTS[base]} {self.arg()}")
        if base in ("overset", "stackrel"):
            top = self.arg(); bot = self.arg()
            return self.scripts(f"{{{bot}}} ^{top}")
        if base == "underset":
            bot = self.arg(); top = self.arg()
            return self.scripts(f"{{{top}}} _{bot}")
        if base in ("overbrace", "underbrace"):
            x = self.arg()
            self.warn.append(f"\\{base} approximated")
            return self.scripts(x)
        if base == "begin":
            return self.environment(self.group_raw())
        if base in ("label", "tag", "nonumber", "notag", "displaystyle", "textstyle",
                    "scriptstyle", "limits", "nolimits", "noindent"):
            if base in ("label", "tag"): self.group_raw()
            return ""
        if base in SPACES:
            return SPACES[base]
        if base in BIGOPS:
            out = self.scripts(BIGOPS[base])
            # Hancom sets max/min/sup/inf limits to the RIGHT, so 'max_i a_i' collides (render-verified)
            if base in ("max", "min", "sup", "inf", "limsup", "liminf") and out != BIGOPS[base]:
                out += " `"  # one thin space (user picked it over `` and ~ in a render comparison)
            return out
        if base in FUNCS:
            # Hancom: a bare 'cos' after a Greek letter renders italic, and 'sin x' loses its
            # gap (render-verified). 'rm sin it' + thin space is reliable.
            nxt = self.peek()
            gap = "" if nxt in ("(", "\\left", "^", "_", "\\!", "[") else "`"
            return self.scripts(f"rm {base} it") + gap
        if base in GREEK:
            return self.scripts(GREEK[base])
        if base in GREEK_UP:
            return self.scripts(GREEK_UP[base])
        if base in SYMBOLS:
            return self.scripts(SYMBOLS[base])
        if base in ("hline", "cline", "toprule", "midrule", "bottomrule", "hdashline"):
            if base == "cline": self.group_raw()
            return ""  # rules inside array: Hancom matrices have no lines
        if base == "color":
            self.group_raw(); self.warn.append("\\color ignored"); return ""
        if base in ("not",):
            nxt = self.atom()
            return {"=": "!=", "in": "notin", "<=": "not <="}.get(nxt.strip(), f"not {nxt}")
        if base in ("cancel", "boxed", "phantom", "hphantom", "vphantom", "mathstrut"):
            x = self.arg(); self.warn.append(f"\\{base} dropped (content kept)")
            return "" if "phantom" in base else self.scripts(x)
        self.warn.append(f"unknown command \\{name}")
        return self.scripts(self.text_literal(base))

    def delim(self) -> str:
        tok = self.next()
        if tok is None:
            return ""
        d = DELIMS.get(tok)
        if d is None:
            self.warn.append(f"unknown delimiter {tok}"); d = tok
        return d if d else "."  # Hancom: 'left .' = invisible (verify)

    def environment(self, env: str) -> str:
        env_base = env.strip()
        if env_base == "array" or env_base.startswith("alignat") or env_base == "alignedat":
            self.group_raw()  # column spec / count
        body = self.seq_until_end(env_base)
        body = re.sub(r"\s*#\s*$", "", body)  # a trailing '\\' would add an empty row
        if env_base in MATRIX_ENVS:
            kw = MATRIX_ENVS[env_base]
            # Hancom's matrix columns nearly touch ('a11 a12'); a thin space each side reads right (render-verified)
            body = re.sub(r"(^| )&( |$)", r"\1` & `\2", body)
            s = f"{kw}{{{body}}}"
            if env_base == "Bmatrix": s = f"left lbrace {s} right rbrace"
            return self.scripts(s)
        if env_base in ("cases", "dcases", "rcases"):
            # '&' column alignment misrenders in Hancom cases; a fixed gap looks right
            body = re.sub(r"(^| )&( |$)", r"\1~~~\2", body)
            return self.scripts(f"cases{{{body}}}")
        if env_base in ALIGN_ENVS:
            return f"eqalign{{{body}}}"
        self.warn.append(f"unknown environment {env}")
        return body

    def seq_until_end(self, env: str) -> str:
        parts = []
        while True:
            tok = self.peek()
            if tok is None:
                self.warn.append(f"missing \\end{{{env}}}"); break
            if tok == "\\end":
                self.next(); self.group_raw(); break
            parts.append(self.atom())
        return " ".join(p for p in parts if p).strip()

    # -- text helpers
    @staticmethod
    def text_literal(raw: str) -> str:
        # Hancom drops spaces and italicises quoted text: emit upright words joined by ~
        words = raw.replace('"', "'").split()
        if not words:
            return "~"
        body = " ~ ".join(f'"{w}"' for w in words)
        lead = "~ " if raw[:1].isspace() else ""
        trail = " ~" if raw[-1:].isspace() else ""
        return f"{lead}rm {body} it{trail}"

    @staticmethod
    def word(raw: str) -> str:
        raw = re.sub(r"\\,|\\ |~", " ", raw).strip()
        return f'"{raw}"' if re.search(r"[^A-Za-z0-9]", raw) or len(raw) > 1 else raw

    @staticmethod
    def rm_word(inner: str) -> str:
        r"""\mathrm{d} -> inner arrives as '{d}'; join split letters back into one word."""
        m = re.fullmatch(r"\{((?:[A-Za-z] ?)+)\}", inner)
        if m:
            w = m.group(1).replace(" ", "")
            return w if len(w) == 1 else f'"{w}"'
        return inner


# Relations Hancom sets with no side bearing (render-verified: 'x∈A', 'a→b⇒c', 'g∝h' touch).
# '=', '<', '<=', '!=', approx, equiv... are already spaced by Hancom and are left alone.
TIGHT_RELS = {"in", "notin", "owns", "propto", "->", "<-", "<->", "RARROW", "LARROW", "LRARROW",
              "MAPSTO", "rarrow", "larrow", "lrarrow", "subset", "supset", "subseteq", "supseteq",
              "mid", "cup", "cap", "bot", "parallel", "⇌"}


def space_relations(script: str) -> str:
    """Put thin spaces (`) around TIGHT_RELS, except inside ^{..} / _{..} where size is small."""
    out, depth_script, stack = [], 0, []
    toks = re.split(r"(\s+|[{}])", script)
    prev = ""
    for t in toks:
        if t == "{":
            is_s = prev.endswith(("^", "_"))
            stack.append(is_s); depth_script += is_s
        elif t == "}":
            if stack: depth_script -= stack.pop()
        elif t.strip() in TIGHT_RELS and depth_script == 0:
            t = f"` {t.strip()} `"
        out.append(t)
        if t.strip(): prev = t
    s = "".join(out)
    return re.sub(r"`\s*`\s*`", "`", re.sub(r"(` ){2,}", "` ", s))


# Unicode math characters typed directly into a formula (common in pasted or LLM-written text)
# are turned into their LaTeX commands first, so they get the same verified output.
_GREEK = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon phi chi psi omega".split()
UNICODE_TEX = {chr(0x3B1 + i): "\\" + g for i, g in enumerate(_GREEK[:17])}
UNICODE_TEX.update({chr(0x3C3 + i): "\\" + g for i, g in enumerate(_GREEK[17:])})
UNICODE_TEX.update({"Γ": "\\Gamma", "Δ": "\\Delta", "Θ": "\\Theta", "Λ": "\\Lambda", "Ξ": "\\Xi", "Π": "\\Pi",
                    "Σ": "\\Sigma", "Φ": "\\Phi", "Ψ": "\\Psi", "Ω": "\\Omega", "ϕ": "\\phi", "ϑ": "\\vartheta",
                    "ε": "\\varepsilon", "ϵ": "\\epsilon", "ℏ": "\\hbar", "ℓ": "\\ell",
                    "≤": "\\le", "≥": "\\ge", "≠": "\\ne", "≈": "\\approx", "≡": "\\equiv", "∝": "\\propto",
                    "×": "\\times", "·": "\\cdot", "⋅": "\\cdot", "÷": "\\div", "±": "\\pm", "∓": "\\mp",
                    "∞": "\\infty", "∂": "\\partial", "∇": "\\nabla", "∑": "\\sum", "∏": "\\prod", "∫": "\\int",
                    "∮": "\\oint", "√": "\\sqrt", "→": "\\to", "←": "\\leftarrow", "↔": "\\leftrightarrow",
                    "⇒": "\\Rightarrow", "⇔": "\\Leftrightarrow", "∈": "\\in", "∉": "\\notin", "⊂": "\\subset",
                    "⊆": "\\subseteq", "∪": "\\cup", "∩": "\\cap", "∅": "\\emptyset", "∀": "\\forall",
                    "∃": "\\exists", "°": "^{\\circ}", "′": "'", "−": "-", "…": "\\ldots"})


# siunitx: \SI{9.81 \pm 0.05}{m/s^2}, \si{\kilo\gram}, \num{1.2e-3}, \qty / \unit (v3), \SIrange
SI_UNITS = {"meter": "m", "metre": "m", "second": "s", "gram": "g", "kilogram": "kg", "newton": "N", "joule": "J",
            "watt": "W", "pascal": "Pa", "hertz": "Hz", "kelvin": "K", "volt": "V", "ampere": "A", "coulomb": "C",
            "tesla": "T", "mole": "mol", "liter": "L", "litre": "L", "farad": "F", "henry": "H", "weber": "Wb",
            "electronvolt": "eV", "minute": "min", "hour": "h", "radian": "rad", "candela": "cd", "bar": "bar",
            "ohm": "\\Omega", "celsius": "\\text{°C}", "degree": "\\text{°}", "degreeCelsius": "\\text{°C}", "percent": "\\%",
            "kilo": "k", "mega": "M", "giga": "G", "milli": "m", "micro": "\\mu ", "nano": "n", "pico": "p", "centi": "c"}


def _braced(src, i):
    """Return (content, index after) of the {...} group starting at src[i] == '{'."""
    depth = 0
    for j in range(i, len(src)):
        depth += src[j] == "{"; depth -= src[j] == "}"
        if depth == 0:
            return src[i + 1:j], j + 1
    return src[i + 1:], len(src)


def _si_num(x):
    x = x.replace("+-", "\\pm ")
    return re.sub(r"(\d)[eE]([+-]?\d+)", lambda m: f"{m.group(1)} \\times 10^{{{int(m.group(2))}}}", x)


SI_PREFIX = {"kilo", "mega", "giga", "milli", "micro", "nano", "pico", "centi"}


def _si_unit(u):
    u = u.strip()
    if "\\" in u and re.fullmatch(r"(\s*\\\w+\s*)+", u):
        # siunitx macro form: \kilo\meter\per\second\squared → units joined by thin spaces
        parts, pre, per = [], "", False
        for name in re.findall(r"\\(\w+)", u):
            if name == "per": per = True; continue
            if name in ("squared", "cubed"):
                if parts: parts[-1] += "^{2}" if name == "squared" else "^{3}"
                continue
            if name in SI_PREFIX: pre += SI_UNITS[name]; continue
            sym = SI_UNITS.get(name, name)
            tex = (pre + sym) if sym.startswith("\\") or sym.startswith("^") else f"\\mathrm{{{pre}{sym}}}"
            if pre and (sym.startswith("\\") or pre.startswith("\\")): tex = pre + (sym if sym.startswith("\\") else f"\\mathrm{{{sym}}}")
            parts.append(("/" if per else "") + tex); pre, per = "", False
        out = ""
        for p in parts:
            out += p if (not out or p.startswith("/")) else "\\," + p
        return out
    # literal form m/s^2, kg.m, J mol^-1 K^-1: upright letter runs, thin space between units
    u = u.replace("\\percent", "\\%").replace("\\degree", "\\text{°}").replace("\\celsius", "\\text{°C}").replace("\\ohm", "\\Omega")
    u = re.sub(r"\\(\w+)", lambda m: SI_UNITS.get(m.group(1), m.group(0)) if not SI_UNITS.get(m.group(1), "").startswith(("\\", "^")) else m.group(0), u)
    u = re.sub(r"\^(-?\d+)", r"^{\1}", u)
    u = re.sub(r"(?<![\\\w{])([A-Za-z]+)", r"\\mathrm{\1}", u)
    u = re.sub(r"(?<!\{)°\\mathrm\{C\}", r"\\text{°C}", u)
    u = re.sub(r"(?<!\{)°", r"\\text{°}", u)
    u = re.sub(r"\s*[.~]\s*|\s+", r"\\,", u)
    return u


def siunitx(latex):
    out, i = [], 0
    pat = re.compile(r"\\(SI|qty|si|unit|num|SIrange|qtyrange)\b\s*(\[[^\]]*\])?\s*(?=\{)")
    while True:
        m = pat.search(latex, i)
        if not m:
            out.append(latex[i:]); break
        out.append(latex[i:m.start()]); cmd = m.group(1); j = m.end()
        a, j = _braced(latex, j)
        if cmd in ("SI", "qty"):
            while j < len(latex) and latex[j] == " ": j += 1
            if j < len(latex) and latex[j] == "{":
                u, j = _braced(latex, j)
                out.append(f"{_si_num(a)}\\,{_si_unit(u)}" if u.strip() else _si_num(a))
            else:  # \SI{m}: only a unit was given
                out.append(_si_unit(a))
        elif cmd in ("SIrange", "qtyrange"):
            b, j = _braced(latex, j); u, j = _braced(latex, j)
            out.append(f"{_si_num(a)}\\,{_si_unit(u)} \\text{{ – }} {_si_num(b)}\\,{_si_unit(u)}")
        elif cmd == "num":
            out.append(_si_num(a))
        else:
            out.append(_si_unit(a))
        i = j
    return "".join(out)


def _brace_args(text: str, macro: str):
    """Yield (start, end, inner) for each macro{...} with balanced braces."""
    i = 0
    while True:
        i = text.find(macro + "{", i)
        if i < 0: return
        j = i + len(macro) + 1; depth = 1
        while j < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[j], 0); j += 1
        yield i, j, text[i + len(macro) + 1:j - 1]
        i = j


CHEM_ARROWS = {"->": "->", "<-": "<-", "<->": "<->", "<=>": "⇌", "<=>>": "⇌", "<<=>": "⇌", "=": "="}


def chem_script(src: str, ce: bool = True) -> str:
    """Chemical formula / equation -> Hancom script for inside 'rm {...}'.
    Letters stay one upright word ("CH" _{3} "COOH"); in \\ce digits after an atom are subscripts and a
    trailing +/- is a charge. Render-verified: quoted words in one rm group keep H2O tight and give
    '+' even spacing."""
    out = []
    def charge(c):
        c = c.replace("-", "−")
        return '^{"' + c + '"}'
    for part in src.split():
        if part in ("+",):  # between species Hancom's own '+' spacing is uneven; thin spaces even it out
            out.append("` + `"); continue
        if part in CHEM_ARROWS:  # a reaction arrow wants a full space each side (render-verified)
            a = CHEM_ARROWS[part]; out.append(a if a == "=" else f"~{a}~"); continue
        if re.fullmatch(r"\((aq|s|l|g|sol|cr)\)", part):
            out.append(f'"{part}"'); continue
        m = re.match(r"(\d+(?:/\d+)?)(?=[A-Z(\[])", part) if ce else None
        if m:
            out.append(m.group(1)); part = part[m.end():]
        word, k = "", 0
        def flush():
            nonlocal word
            if word: out.append(f'"{word}"'); word = ""
        while k < len(part):
            ch = part[k]
            if ch in "_^":
                flush(); k += 1
                if k < len(part) and part[k] == "{":
                    d, j = 1, k + 1
                    while j < len(part) and d:
                        d += {"{": 1, "}": -1}.get(part[j], 0); j += 1
                    arg = part[k + 1:j - 1]; k = j
                else:
                    mm = re.match(r"\d*[-+]" if ce and ch == "^" else r".", part[k:]) or re.match(r".", part[k:] or " ")
                    arg = mm.group(0).strip(); k += len(mm.group(0))
                if ch == "_": out.append("_{" + arg + "}")
                else: out.append(charge(arg) if re.fullmatch(r"\d*[-+]", arg) else "^{" + arg + "}")
            elif ce and ch.isdigit() and not word:  # coefficient after '·' (CuSO4·5H2O)
                j = k
                while j < len(part) and part[j].isdigit(): j += 1
                out.append(part[k:j]); k = j
            elif ce and ch.isdigit():
                j = k
                while j < len(part) and part[j].isdigit(): j += 1
                flush(); out.append("_{" + part[k:j] + "}"); k = j
            elif ce and ch in "+-" and k == len(part) - 1 and (word or out):
                flush(); out.append(charge(ch)); k += 1
            elif ch in "·*" or (ce and ch == "." and k > 0):
                flush(); out.append("cdot"); k += 1
            else:
                word += ch; k += 1
        flush()
    return " ".join(out)


SPACED_OPS = (r"(?:\+-|-\+|\+|-|times|cdot|div|=|!=|<=|>=|<|>|approx|equiv|sim|simeq|cong|` (?:propto|in|notin|subset|"
              r"supset|subseteq|supseteq|->|<-|<->|RARROW|LARROW|LRARROW|parallel))")
GAP_ACCENTS = {"bar", "vec", "dot", "ddot", "hat", "tilde", "check", "acute", "grave", "widehat", "widetilde",
               "overline", "bold", "dyad", "arch"}


def italic_gaps(out: str) -> str:
    """Hancom spaces a binary operator from the glyph's advance width, so after an italic capital that
    leans right (E, T, P, ...) or after an accent, fraction or binomial the left gap vanishes:
    'E= E', 'x̄= 1', 'δg/g= 1' (render-verified; lowercase x, A, subscripts and ')' are fine).
    Put one thin space there; before a relation that already has one ('P ` propto') make it two."""
    # 1) a lone italic capital (not inside an upright 'rm' run)
    out = re.sub(r"(?:(?<=^)|(?<=[ {(]))(?<!rm )(?<!rm \{)([B-Z]) (?=(?:& )?(?:" + SPACED_OPS + r")(?: |$))",
                 r"\1 ` ", out)
    # 1b) a lone italic capital touching a bracket or bar: 'P(B|A)', 'E[X]' overlap (render-verified, t16)
    out = re.sub(r"(?:(?<=^)|(?<=[ {(\[|]))(?<!rm )(?<!rm \{)([B-Z]) (?=(?:left |right )?[()\[\]|](?: |$|\}))", r"\1 ` ", out)
    # 2) a closing brace of an accent / fraction / binomial / bold group
    res, i = [], 0
    for m in re.finditer(r"\} (?=(?:& )?(?:" + SPACED_OPS + r")(?: |$))", out):
        j = m.start(); depth = 0; k = j
        while k >= 0:
            depth += {"}": 1, "{": -1}.get(out[k], 0)
            if depth == 0: break
            k -= 1
        before = out[:k].rstrip().split(" ")[-1] if k > 0 else ""
        inner = out[k:j + 1]
        top = re.sub(r"\{[^{}]*\}", "", inner[1:-1])
        while re.search(r"\{[^{}]*\}", top): top = re.sub(r"\{[^{}]*\}", "", top)
        if (before in GAP_ACCENTS or before.endswith(("over", "choose", "matrix")) or re.search(r"\b(over|choose)\b", top)
                or inner.startswith(("{bold", "{vec", "{bar", "{hat"))):
            res.append(out[i:m.end()] + "` "); i = m.end()
    out = "".join(res) + out[i:]
    return re.sub(r"` ` ", "`` ", out)


def convert(latex: str) -> tuple[str, list[str]]:
    if "\\SI" in latex or "\\si" in latex or "\\num" in latex or "\\qty" in latex or "\\unit" in latex:
        latex = siunitx(latex)
    # a siunitx unit macro used on its own (\second, \meter …) is that unit
    latex = re.sub(r"\\(meter|metre|second|kilogram|gram|newton|joule|watt|pascal|hertz|kelvin|volt|ampere|coulomb|tesla|mole|"
                   r"liter|litre|celsius|ohm|electronvolt)\b", lambda m: "{" + _si_unit("\\" + m.group(1)) + "}", latex)
    latex = "".join(part if part.startswith("\\text{") else
                    "".join(UNICODE_TEX[ch] + " " if ch in UNICODE_TEX else ch for ch in part)
                    for part in re.split(r"(\\text\{[^{}]*\})", latex))  # keep \text{°C} as typed
    # \pmod{n} -> (mod n), \bmod -> mod (upright)
    latex = re.sub(r"\\pmod\s*\{([^{}]*)\}", r"\\;(\\mathrm{mod}\\ \1)", latex)
    latex = re.sub(r"\\bmod\b", r"\\mathrm{mod}", latex)
    # chemistry: \ce{...} (mhchem) and \mathrm{...} holding a formula with _ or ^ become one upright
    # group of quoted words; a placeholder carries them through the parser
    chem = {}
    def hold(script):
        key = f"QZCHEM{len(chem)}"; chem[key] = script; return "\\text{" + key + "}"
    for macro, ce in (("\\ce", True), ("\\mathrm", False)):
        pieces, last = [], 0
        for a, b, inner in list(_brace_args(latex, macro)):
            if not ce and not re.fullmatch(r"[A-Za-z0-9()_^{}+\-]*[_^][A-Za-z0-9()_^{}+\-]*", inner.replace(" ", "")):
                continue
            pieces.append(latex[last:a]); pieces.append(hold(chem_script(inner, ce))); last = b
        latex = "".join(pieces) + latex[last:]
    p = Parser(latex.strip())
    out = p.seq()
    for key, script in chem.items():
        out = out.replace(f'rm "{key}" it', f"rm {{{script}}} it")
    out = re.sub(r"\s+", " ", out).strip()
    out = re.sub(r"\{ +", "{", out); out = re.sub(r" +\}", "}", out)
    # Hancom drops the left gap of a binary operator right after a font switch back to italic:
    # 'rm M it times 20' prints 'M× 20' (render-verified). Switch after the operator instead.
    out = re.sub(r"\bit (\+-|-\+|\+|-|times|cdot|div|=|!=|<=|>=|approx|equiv|sim|simeq|cong|over)(?= )", r"\1 it", out)
    out = space_relations(out)
    # thin space BEFORE a function name too ('k_B ln W' glued 'ln' to the subscript; render-verified),
    # except at the start or right after an operator / opening bracket / existing space
    fn = "|".join(sorted(map(re.escape, FUNCS), key=len, reverse=True))
    out = re.sub(rf"(\}})( rm (?:{fn}) it)", r"\1 `\2", out)  # after a sub/superscript: one thin space (user picked it over `` and ~ in a render comparison)
    out = re.sub(rf"(?<=[^\s(\[{{=+\-,`~^_<>|])( rm (?:{fn}) it)", r" `\1", out)
    # Hancom leaves no gap after a subscript: 'mu _{0} bold J' and 'g _{mu nu} d x' touch (render-verified).
    # Add a thin space when a subscript is followed by an ordinary atom (not an operator or a superscript).
    ops = {"over", "atop", "cdot", "times", "div", "choose", "approx", "equiv", "sim", "simeq", "cong",
           "it"} | TIGHT_RELS
    def sub_gap(m):
        nxt = m.group(2)
        word = re.match(r"[A-Za-z]+", nxt)
        if word and word.group(0) in ops:
            return m.group(0)
        return f"{m.group(1)} ` {nxt}"
    out = re.sub(r"(_\{(?:[^{}]|\{[^{}]*\})*\})\s+(?=[A-Za-z0-9(\[\\⟨{])(\S+)", sub_gap, out)
    out = italic_gaps(out)
    # LaTeX leftovers are a hard error signal for QA
    if "\\" in out:
        p.warn.append("backslash left in output")
    return out, p.warn


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for arg in sys.argv[1:]:
        s, w = convert(arg)
        print(s)
        for x in w:
            print("  ! " + x, file=sys.stderr)
