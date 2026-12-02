#!/usr/bin/env python3
"""Figure 3-style comparison: GLMT (a) and COMSOL (b) maps, then profiles (c, d).

(a) GLMT |E|^2/|E0|^2 map  (glmt_map.npz, same domain as COMSOL)
(b) COMSOL map              (comsol_screenshot.png, cropped to the map frame)
(c) transverse profile at x/a = 1.6
(d) dark-core width vs x/a (comparison_metrics.json)
Run from this folder with the radial_mie_glmt .venv python.
"""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
from PIL import Image

HERE = Path(__file__).resolve().parent
FIGV = Path("/Volumes/home/BU_OneDrive/Desktop2/LLM_Paper/Revision/figv/Azi 2 um")
X_CUT = 1.6  # um, panel (c)
COMSOL_CSV = FIGV / "Azi_2um_1.6um_cleaned.csv"
METRICS = HERE.parent / "results" / "comparisons" / "output_comsol_azi_compare_rad2um" / "comparison_metrics.json"
VMAX = 39.0
A = 1.0  # sphere radius (um)

d = np.load(HERE / "glmt_map.npz")
x, y, I = d["x"], d["y"], d["intensity"]
ix1 = int(np.argmin(np.abs(x - X_CUT)))
# azimuthal case: on-axis field is exactly zero, so the axial cut follows the bright lobe


comsol_img = np.asarray(Image.open(HERE / "comsol_screenshot.png").convert("RGB"))[21:299, 24:436]
cy, cx = np.loadtxt(COMSOL_CSV, delimiter=",", skiprows=1).T

fig = plt.figure(figsize=(10.5, 9.0), dpi=200)
gs = fig.add_gridspec(2, 2, left=0.07, right=0.93, top=0.97, bottom=0.07,
                      hspace=0.22, wspace=0.12, height_ratios=[1, 0.95])
ax_a = fig.add_subplot(gs[0, 0])
ax_b = fig.add_subplot(gs[0, 1])
ax_c = fig.add_subplot(gs[1, 0])
ax_d = fig.add_subplot(gs[1, 1])

theta = np.linspace(0, 2 * np.pi, 400)
xs, ys = x / A, y / A

# (a) GLMT map
ax_a.pcolormesh(xs, ys, I, shading="auto", cmap="jet", vmin=0, vmax=VMAX, rasterized=True)
ax_a.plot(np.cos(theta), np.sin(theta), color="white", ls="--", lw=1.0)
ax_b.set_aspect("equal")
# (b) COMSOL map (screenshot, extent matched to same domain)
ax_b.imshow(comsol_img, extent=[xs[0], xs[-1], ys[0], ys[-1]], aspect="auto", interpolation="bilinear")

for ax in (ax_a, ax_b):
    ax.set_xlim(xs[0], xs[-1]); ax.set_ylim(ys[0], ys[-1])
    ax.set_xticks([-2, 0, 2, 4]); ax.set_yticks([-2, -1, 0, 1, 2])
    ax.tick_params(labelsize=8)
    ax.set_xlabel("x/a", fontsize=9); ax.set_ylabel("y/a", fontsize=9)
ax_a.set_aspect("equal"); ax_b.set_aspect("equal")
ax_a.text(0.02, 0.04, "GLMT", transform=ax_a.transAxes, color="white", fontsize=11, fontweight="bold")
ax_b.text(0.02, 0.04, "COMSOL", transform=ax_b.transAxes, color="white", fontsize=11, fontweight="bold")

# colour bar shared by (a) and (b)
sm = ScalarMappable(norm=Normalize(0, VMAX), cmap="jet")
cax = fig.add_axes([0.945, 0.535, 0.012, 0.42])
cb = fig.colorbar(sm, cax=cax, ticks=[5, 10, 15, 20, 25, 30, 35])
cb.ax.tick_params(labelsize=8)
cb.set_label(r"$|E|^2/|E_0|^2$", fontsize=9)

# (c) transverse profile along y at x/a = 1.6
ax_c.plot(cy / A, cx, color="#1f77b4", lw=1.4, label="COMSOL")
ax_c.plot(ys, I[:, ix1], color="#c44e52", ls="--", lw=1.4, label="GLMT")
ax_c.set_xlim(-2, 2); ax_c.set_ylim(bottom=0)
ax_c.set_xlabel("y/a", fontsize=9); ax_c.set_ylabel(r"$|E|^2$", fontsize=9)
ax_c.tick_params(labelsize=8)
ax_c.legend(fontsize=8, frameon=False, loc="upper right")
ax_c.grid(True, color="0.92", lw=0.6)
ax_c.text(0.04, 0.80, f"x/a = {X_CUT / A:.1f}", transform=ax_c.transAxes, fontsize=9)

# (d) dark-core width versus x/a (from comparison_metrics.json)
m = json.loads(METRICS.read_text())["comparison"]
xk = sorted(m, key=lambda k: float(k[2:-2]))
xv = np.array([float(k[2:-2]) for k in xk]) / A
dc = np.array([m[k]["COMSOL_dark_core_width_um"] for k in xk]) / A
dg = np.array([m[k]["GLMT_dark_core_width_um"] for k in xk]) / A
ax_d.plot(xv, dc, "o-", color="#1f77b4", lw=1.4, ms=5, label="COMSOL")
ax_d.plot(xv, dg, "s--", color="#c44e52", lw=1.2, ms=4, label="GLMT")
ax_d.set_xlim(0.8, 2.7); ax_d.set_ylim(0.15, 0.45)
ax_d.set_xlabel("x/a", fontsize=9); ax_d.set_ylabel("dark-core width d/a", fontsize=9)
ax_d.tick_params(labelsize=8)
ax_d.legend(fontsize=8, frameon=False, loc="lower right")
ax_d.grid(True, color="0.92", lw=0.6)

for ax, lab in [(ax_a, "(a)"), (ax_b, "(b)")]:
    ax.text(0.03, 0.93, lab, transform=ax.transAxes, color="white", fontsize=15,
            fontweight="bold", style="italic", va="top")
for ax, lab in [(ax_c, "(c)"), (ax_d, "(d)")]:
    ax.text(0.04, 0.93, lab, transform=ax.transAxes, color="black", fontsize=15,
            fontweight="bold", style="italic", va="top")

out = HERE / "fig3_style_GLMT_vs_COMSOL.png"
fig.savefig(out, dpi=250)
print(out)
