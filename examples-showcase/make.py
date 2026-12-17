import sys, csv
import numpy as np
sys.path.insert(0, "../hwpx-academic/scripts")
import plot_style
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch

# polarization data: V = E0 - A ln(i/i0) - i R - m exp(n i)
i = np.array([0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.55])
E0, A, i0, R, m, n = 1.02, 0.045, 0.004, 0.18, 2.4e-4, 4.6
V = E0 - A*np.log(i/i0) - i*R - m*np.exp(n*i)
rng = np.random.default_rng(3); Vm = V + rng.normal(0, 0.004, len(i))
with open("polar.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["전류 밀도 (A/cm²)", "전압 (V)", "전력 밀도 (W/cm²)", "효율 (%)"])
    for a, b in zip(i, Vm): w.writerow([f"{a:.2f}", f"{b:.3f}", f"{a*b:.3f}", f"{b/1.48*100:.1f}"])

fig, ax = plot_style.figure(width_mm=75)
ax.plot(i, Vm, "o", ms=3, label="측정"); ax.plot(i, V, "-", lw=1, label="모형")
ax.set_xlabel("전류 밀도 (A/cm²)"); ax.set_ylabel("전압 (V)")
ax.axvspan(0, 0.15, alpha=0.12, color="C2"); ax.axvspan(1.2, 1.6, alpha=0.12, color="C3")
ax.text(0.05, 0.55, "활성화", fontsize=7); ax.text(1.22, 0.85, "농도", fontsize=7); ax.legend()
plot_style.save(fig, "polar.png")

fig, ax = plot_style.figure(width_mm=75)
ax.plot(i, i*Vm, "s-", ms=3, color="C1"); ax.set_xlabel("전류 밀도 (A/cm²)"); ax.set_ylabel("전력 밀도 (W/cm²)")
k = np.argmax(i*Vm); ax.annotate("최대 전력", (i[k], i[k]*Vm[k]), (0.4, 0.45), fontsize=7, arrowprops=dict(arrowstyle="->", lw=0.6))
plot_style.save(fig, "power.png")

# cell schematic as SVG (vector input test)
fig, ax = plot_style.figure(width_mm=60, height_mm=45)
ax.set_xlim(0, 10); ax.set_ylim(0, 7); ax.axis("off")
for x, wdt, c, t in ((0.5, 2.2, "#cfe3f7", "양극\n(H₂)"), (2.7, 1.0, "#f3e1a8", "막"), (3.7, 2.2, "#f7d3cf", "음극\n(O₂)")):
    ax.add_patch(Rectangle((x, 1.5), wdt, 4, fc=c, ec="k", lw=0.6)); ax.text(x + wdt/2, 3.5, t, ha="center", va="center", fontsize=7)
ax.add_patch(FancyArrowPatch((2.0, 6.2), (5.0, 6.2), arrowstyle="->", mutation_scale=8, lw=0.6)); ax.text(3.5, 6.45, "e⁻ (외부 회로)", ha="center", fontsize=6.5)
ax.add_patch(FancyArrowPatch((2.3, 2.2), (4.2, 2.2), arrowstyle="->", mutation_scale=8, lw=0.6)); ax.text(3.25, 0.9, "H⁺", ha="center", fontsize=7)
fig.savefig("cell.svg")

# Nyquist plot as PDF (vector, cropped on insert)
fig, ax = plot_style.figure(width_mm=70)
w_ = np.logspace(-1, 4, 200); Z = 0.18 + 0.25/(1 + 1j*w_*0.25*0.02)
ax.plot(Z.real, -Z.imag, lw=1); ax.set_xlabel("Re Z (Ω cm²)"); ax.set_ylabel("−Im Z (Ω cm²)"); ax.set_aspect("equal")
fig.savefig("nyquist.pdf")

# a "photo" with a dark margin to crop, saved sideways to test rotate
y, x = np.mgrid[0:300, 0:420]
img = np.dstack([0.55 + 0.25*np.sin(x/37), 0.6 + 0.2*np.cos(y/29), 0.65 + 0.1*np.sin((x+y)/50)])
img[:30] = img[-30:] = 0.05; img[:, :30] = img[:, -30:] = 0.05
plt.imsave("photo.png", np.rot90(np.clip(img, 0, 1), 1))
print("ok")
