"""Draw the example report's graphs from data.csv (run: python make_figs.py)."""
import csv, sys
from pathlib import Path
import numpy as np
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1] / "scripts"))
import plot_style  # noqa: E402

rows = list(csv.reader((here / "data.csv").read_text(encoding="utf-8").splitlines()))[1:]
L = np.array([float(r[0]) for r in rows]); T = np.array([float(r[1]) for r in rows])

fig, ax = plot_style.figure(width_mm=75)
ax.errorbar(L, T, yerr=0.02, fmt="o", capsize=2, label="측정값")
ax.set_xlabel("길이 $L$ (m)"); ax.set_ylabel("주기 $T$ (s)"); ax.legend()
plot_style.save(fig, here / "period.png")

a, b = np.polyfit(L, T**2, 1)
fig, ax = plot_style.figure(width_mm=75)
ax.plot(L, T**2, "o", label="측정값"); ax.plot(L, a * L + b, "-", label=f"맞춤: 기울기 {a:.2f}")
ax.set_xlabel("길이 $L$ (m)"); ax.set_ylabel("$T^2$ (s$^2$)"); ax.legend()
plot_style.save(fig, here / "fit.png")
print(f"slope {a:.4f} s^2/m -> g = {4 * np.pi**2 / a:.3f} m/s^2")
