#!/usr/bin/env python3
"""Plot all COMSOL vs GLMT y-cut comparisons (radial, 2 um sphere) from the saved points CSV."""
import sys
from pathlib import Path
import json
import matplotlib.pyplot as plt
import numpy as np

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "results/comparisons/output_comsol_compare_rad2um")
data = np.genfromtxt(OUT / "comsol_vs_glmt_rad2um_points.csv", delimiter=",", names=True)
metrics = json.loads((OUT / "comparison_metrics.json").read_text())["comparison"]

xs = np.unique(data["x_um"])
ncol = 3
nrow = int(np.ceil(len(xs) / ncol))
fig, axes = plt.subplots(2 * nrow, ncol, figsize=(13, 4.2 * nrow),
                         gridspec_kw={"height_ratios": [3, 1] * nrow}, constrained_layout=True)
for k, x in enumerate(xs):
    r, c = divmod(k, ncol)
    ax = axes[2 * r, c]
    dax = axes[2 * r + 1, c]
    m = data["x_um"] == x
    y, ic, ig = data["y_um"][m], data["comsol_E2_over_E0_sq"][m], data["glmt_E2_over_E0_sq"][m]
    key = f"x={x:g}um"
    ax.plot(y, ic, "k", lw=1.3, label="COMSOL")
    ax.plot(y, ig, color="#c44e52", ls="--", lw=1.1, label="GLMT")
    ax.set_title(f"x = {x:g} µm   relative L2 = {metrics[key]['relative_L2_difference']:.1%}", fontsize=10)
    ax.set_xlim(-2, 2); ax.set_ylim(bottom=0); ax.grid(True, color="0.9", lw=0.6)
    if c == 0: ax.set_ylabel(r"$|E|^2/|E_0|^2$")
    if k == 0: ax.legend(fontsize=8)
    dax.plot(y, ig - ic, color="#1769aa", lw=0.9)
    dax.axhline(0, color="0.5", lw=0.6)
    dax.set_xlim(-2, 2); dax.grid(True, color="0.9", lw=0.6)
    dax.set_xlabel("y (µm), z = 0", fontsize=9)
    if c == 0: dax.set_ylabel("GLMT − COMSOL", fontsize=8)
for k in range(len(xs), nrow * ncol):
    r, c = divmod(k, ncol)
    axes[2 * r, c].axis("off"); axes[2 * r + 1, c].axis("off")
pol = json.loads((OUT / "comparison_metrics.json").read_text())["conditions"]["polarization"].capitalize()
fig.suptitle(f"{pol} polarisation, 2 µm sphere (n_p = 1.90, n_m = 1.33): COMSOL vs GLMT y-cuts", fontsize=12)
fig.savefig(OUT / "comsol_vs_glmt_all_planes.png", dpi=200)
print(OUT / "comsol_vs_glmt_all_planes.png")
