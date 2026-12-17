#!/usr/bin/env python3
"""Matplotlib settings for figures that go into a Korean academic HWPX document.

    import sys; sys.path.insert(0, "<skill>/scripts"); import plot_style
    fig, ax = plot_style.figure(width_mm=80)        # 80 mm wide (about half a page), 4:3
    ax.errorbar(x, y, yerr=dy, fmt="o", capsize=2, label="측정값")
    ax.set_xlabel("길이 $L$ (m)"); ax.set_ylabel("주기 $T$ (s)")
    plot_style.save(fig, "period.png")              # 300 dpi PNG, tight bounding box

Then in the manuscript: ![캡션](period.png){#fig:period width=48%}. Make the figure about as wide (mm)
as it will be printed so the font sizes match the body text (9 pt labels on a 10-11 pt body).
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

KOREAN_FONTS = ["Malgun Gothic", "맑은 고딕", "NanumGothic", "NanumBarunGothic", "AppleGothic", "Noto Sans CJK KR"]


def use(base_pt: float = 9):
    names = {f.name for f in font_manager.fontManager.ttflist}
    font = next((f for f in KOREAN_FONTS if f in names), None)
    plt.rcParams.update({
        # fallback font for what Korean fonts lack (⁺ ⁻ − ° µ Å …): matplotlib >= 3.6 tries the list in order
        "font.family": [font, "DejaVu Sans"] if font else "sans-serif",
        "axes.unicode_minus": False,          # Korean fonts lack U+2212: avoid broken minus signs
        "mathtext.fontset": "stix",           # math labels look like the document's equations
        "font.size": base_pt, "axes.labelsize": base_pt, "legend.fontsize": base_pt - 1,
        "xtick.labelsize": base_pt - 1, "ytick.labelsize": base_pt - 1,
        "axes.linewidth": 0.8, "lines.linewidth": 1.2, "lines.markersize": 4,
        "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
        "legend.frameon": False, "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    })
    return font


def figure(width_mm: float = 80, ratio: float = 0.75, height_mm: float | None = None, **kw):
    """Figure drawn at its printed size: width_mm, and height_mm or width x ratio. Extra arguments go to
    plt.subplots (nrows, ncols, sharex ...)."""
    use()
    w = width_mm / 25.4
    h = height_mm / 25.4 if height_mm else w * ratio
    return plt.subplots(figsize=(w, h), **kw)


def save(fig, path, **kw):
    fig.savefig(path, **kw)
    plt.close(fig)
