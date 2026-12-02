#!/usr/bin/env python3
"""Figure S4: quantitative comparison, square window (no mask) vs circular mask.

eps = 200 nm, n_p = 1.90, 2 um sphere.  Square-window cuts along 0 and 45 deg
come from the octant maps (data_square/map_square_*.npz); width-vs-x curves use
the y-cut sweeps (data_square/ and data/ for the mask).
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import fig_eps_plot  # noqa: F401  (shared rcParams)

HERE = Path(__file__).resolve().parent
OUTNAME = "Fig_S4_square_vs_mask_profiles"
EPS = 200
C_MASK, C_SQ0, C_SQ45 = "0.45", "#0072B2", "#D55E00"


def label(ax, text: str) -> None:
    ax.text(-0.27, 1.13, text, transform=ax.transAxes, fontsize=7.5, fontweight="bold", va="top")


def series(metrics: dict, pol: str, key: str) -> tuple[np.ndarray, np.ndarray]:
    rows = metrics[pol][str(EPS)]
    return np.array([r["x_um"] for r in rows]), np.array([r[key] for r in rows], dtype=float)


def main() -> None:
    m_sq = json.loads((HERE / "data_square" / "eps_metrics.json").read_text())
    m_mk = json.loads((HERE / "data" / "eps_metrics.json").read_text())
    fig, axes = plt.subplots(2, 3, figsize=(17.4 / 2.54, 10.0 / 2.54))
    fig.subplots_adjust(left=0.08, right=0.985, bottom=0.1, top=0.92, wspace=0.36, hspace=0.42)
    letters = iter("abcdef")
    summary: dict = {}

    for row, (pol, name, key, ylab) in enumerate([
        ("azimuthal", "Azimuthal", "dark_core_width_nm", "Dark-core width (nm)"),
        ("radial", "Radial", "bright_fwhm_nm", "Central-spot FWHM (nm)"),
    ]):
        sq = np.load(HERE / "data_square" / f"map_square_{pol}.npz")
        mk = np.load(HERE / "data_square" / f"map_softcircle_{pol}.npz")
        for col, k in enumerate([0, 2]):
            ax = axes[row, col]
            ax.plot(mk["rho"], mk["intensity"][k][:, 0], color=C_MASK, lw=1.6, label="circular mask")
            ax.plot(sq["rho"], sq["intensity"][k][:, 0], color=C_SQ0, lw=1.0, label=r"square, 0$^\circ$")
            ax.plot(sq["rho"], sq["intensity"][k][:, -1], color=C_SQ45, lw=1.0, ls="--",
                    label=r"square, 45$^\circ$")
            ax.set_xlim(0, 1.5)
            ax.set_ylim(bottom=0)
            ax.set_ylabel(r"$|E|^2/|E_0|^2$")
            plane = r"$x = a$ + 5 nm" if k == 0 else r"$x$ = 2.0 $\mu$m"
            ax.set_title(f"{name}, {plane}")
            if row == 1:
                ax.set_xlabel(r"$\rho$ ($\mu$m)")
            if row == 0 and col == 0:
                ax.legend(loc="upper right", fontsize=6, handlelength=1.6)
            label(ax, f"({next(letters)})")

        ax = axes[row, 2]
        xs_m, w_m = series(m_mk, pol, key)
        xs_s, w_s = series(m_sq, pol, key)
        ax.plot(xs_m, w_m, color=C_MASK, lw=1.6, label="circular mask")
        ax.plot(xs_s, w_s, color=C_SQ0, lw=1.0, marker="o", ms=2.5, label=r"square, 0$^\circ$")
        ax.set_xlim(1.0, 2.5)
        ax.set_ylim(0, None)
        ax.set_ylabel(ylab)
        ax.set_title(f"{name}: width vs $x$")
        if row == 1:
            ax.set_xlabel(r"$x$ ($\mu$m)")
        ax.legend(loc="lower right", fontsize=6, handlelength=1.6)
        label(ax, f"({next(letters)})")

        summary[pol] = {}
        for x in (1.005, 1.5, 2.0):
            ws = float(w_s[np.argmin(np.abs(xs_s - x))])
            wm = float(w_m[np.argmin(np.abs(xs_m - x))])
            summary[pol][f"x={x}"] = {"square_nm": ws, "mask_nm": wm,
                                      "difference_percent": 100 * (ws - wm) / wm}
        for k, x in enumerate(sq["x"]):
            summary[pol][f"peak x={x:.3f}"] = {"square": float(sq["intensity"][k].max()),
                                               "mask": float(mk["intensity"][k].max())}

    for ext in ("pdf", "png"):
        fig.savefig(HERE / f"{OUTNAME}.{ext}")
    fig.savefig(HERE / f"{OUTNAME}.tiff", pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)
    (HERE / f"{OUTNAME}_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
