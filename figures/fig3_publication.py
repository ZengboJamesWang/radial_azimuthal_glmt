#!/usr/bin/env python3
"""Publication figure: azimuthal polarisation, 2 um sphere (a = 1 um).

(a) GLMT |E|^2/|E0|^2 map (glmt_map.npz, x in [-2,4] um, y in [-2,2] um, z = 0)
(b) COMSOL map (comsol_screenshot.png, cropped; low resolution, see caption note)
(c) transverse profile along y at x/a = 1.6: COMSOL (Azi_2um_1.6um_cleaned.csv) vs GLMT
(d) dark-core width d/a versus x/a: COMSOL vs GLMT (results/comparisons/output_comsol_azi_compare_rad2um/comparison_metrics.json)

Outputs: fig3_publication.pdf, fig3_publication.tiff (300 dpi), fig3_publication.png (preview).
Run with the radial_mie_glmt .venv python from this folder.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
FIGV = Path("/Volumes/home/BU_OneDrive/Desktop2/LLM_Paper/Revision/figv/Azi 2 um")
METRICS = HERE.parent / "results" / "comparisons" / "output_comsol_azi_compare_rad2um" / "comparison_metrics.json"
X_CUT = 1.6   # um (x/a = 1.6)
A = 1.0       # sphere radius, um
VMAX = 39.0

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8,
    "axes.linewidth": 0.6,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "axes.labelsize": 8,
    "legend.fontsize": 7.5,
    "lines.linewidth": 1.0,
})

d = np.load(HERE / "glmt_map.npz")
x, y, I = d["x"] / A, d["y"] / A, d["intensity"]
ix = int(np.argmin(np.abs(d["x"] - X_CUT)))
comsol_img = np.asarray(Image.open(HERE / "comsol_screenshot.png").convert("RGB"))[21:299, 24:436]
cy, cx = np.loadtxt(FIGV / "Azi_2um_1.6um_cleaned.csv", delimiter=",", skiprows=1).T
m = json.loads(METRICS.read_text())["comparison"]
keys = sorted(m, key=lambda k: float(k[2:-2]))
xv = np.array([float(k[2:-2]) for k in keys]) / A
dc = np.array([m[k]["COMSOL_dark_core_width_um"] for k in keys]) / A
dg = np.array([m[k]["GLMT_dark_core_width_um"] for k in keys]) / A

W, H = 6.7, 5.4   # inches (170 mm wide, MDPI full width)
fig = plt.figure(figsize=(W, H))
gs = fig.add_gridspec(2, 2, left=0.085, right=0.865, top=0.975, bottom=0.085,
                      hspace=0.30, wspace=0.22, height_ratios=[1.0, 0.85])
ax_a = fig.add_subplot(gs[0, 0])
ax_b = fig.add_subplot(gs[0, 1])
ax_c = fig.add_subplot(gs[1, 0])
ax_d = fig.add_subplot(gs[1, 1])
theta = np.linspace(0, 2 * np.pi, 400)

# (a) GLMT
ax_a.pcolormesh(x, y, I, shading="auto", cmap="jet", vmin=0, vmax=VMAX, rasterized=True)
ax_a.plot(np.cos(theta), np.sin(theta), color="white", ls="--", lw=0.8)
ax_a.text(0.03, 0.06, "GLMT", transform=ax_a.transAxes, color="white", fontsize=8, fontweight="bold")

# (b) COMSOL
ax_b.imshow(comsol_img, extent=[x[0], x[-1], y[0], y[-1]], aspect="auto", interpolation="bilinear")
ax_b.plot(np.cos(theta), np.sin(theta), color="black", lw=0.7)
ax_b.text(0.03, 0.06, "COMSOL", transform=ax_b.transAxes, color="white", fontsize=8, fontweight="bold")

for ax in (ax_a, ax_b):
    ax.set_xlim(x[0], x[-1]); ax.set_ylim(y[0], y[-1])
    ax.set_xticks([-2, 0, 2, 4]); ax.set_yticks([-2, -1, 0, 1, 2])
    ax.set_xlabel("x/a"); ax.set_ylabel("y/a")
    ax.set_aspect("equal", adjustable="box")

# shared colour bar
cax = fig.add_axes([0.885, 0.50, 0.018, 0.47])
cb = fig.colorbar(ScalarMappable(norm=Normalize(0, VMAX), cmap="jet"), cax=cax,
                  ticks=[5, 10, 15, 20, 25, 30, 35])
cb.ax.tick_params(labelsize=7.5, length=2.5)
cb.set_label(r"$|E|^2$", fontsize=8)
cb.outline.set_linewidth(0.6)

# (c) transverse profile at x/a = 1.6
ax_c.plot(cy / A, cx, color="#1f77b4", lw=1.1, label="COMSOL")
ax_c.plot(y, I[:, ix], color="#c44e52", ls="--", lw=1.1, label="GLMT")
ax_c.set_xlim(-2, 2); ax_c.set_ylim(0, 4.5)
ax_c.set_xticks([-2, -1, 0, 1, 2]); ax_c.set_yticks([0, 1, 2, 3, 4])
ax_c.set_xlabel("y/a"); ax_c.set_ylabel(r"$|E|^2$")
ax_c.legend(frameon=False, loc="upper right", handlelength=2.2)
ax_c.text(0.03, 0.93, f"x/a = {X_CUT / A:.1f}", transform=ax_c.transAxes, va="top", fontsize=7.5)

# (d) dark-core width
ax_d.plot(xv, dc, "o-", color="#1f77b4", ms=3.5, lw=1.1, label="COMSOL")
ax_d.plot(xv, dg, "s--", color="#c44e52", ms=3, lw=1.0, label="GLMT")
ax_d.set_xlim(0.8, 2.7); ax_d.set_ylim(0.15, 0.45)
ax_d.set_xticks([1.0, 1.5, 2.0, 2.5]); ax_d.set_yticks([0.15, 0.25, 0.35, 0.45])
ax_d.set_xlabel("x/a"); ax_d.set_ylabel("Dark-core width d/a", labelpad=2)
ax_d.legend(frameon=False, loc="lower right", handlelength=2.2)

for ax in (ax_c, ax_d):
    ax.grid(True, color="0.90", lw=0.5)
    ax.set_axisbelow(True)

for ax, lab, col in [(ax_a, "(a)", "white"), (ax_b, "(b)", "white"),
                     (ax_c, "(c)", "black"), (ax_d, "(d)", "black")]:
    ax.text(-0.22 if ax in (ax_a, ax_c) else -0.24, 1.04, lab, transform=ax.transAxes if False else ax.transAxes,
            fontsize=10, fontweight="bold", style="italic", va="bottom", color="black")

fig.savefig(HERE / "fig3_publication.pdf")
fig.savefig(HERE / "fig3_publication.tiff", dpi=300, pil_kwargs={"compression": "tiff_lzw"})
fig.savefig(HERE / "fig3_publication.png", dpi=200)
print("saved fig3_publication.{pdf,tiff,png}")
