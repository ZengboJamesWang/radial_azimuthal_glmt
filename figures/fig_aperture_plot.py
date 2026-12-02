#!/usr/bin/env python3
"""Publication figure: a square input aperture breaks the rotational symmetry
of the field behind the microsphere.

Reads data_square/map_{square,circle}_{azimuthal,radial}.npz written by
fig_square_compute.py.  Maps are unfolded from one computed octant using the
C4v symmetry shared by the square window and the radial/azimuthal fields.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import PowerNorm
from scipy.interpolate import RegularGridInterpolator

import fig_eps_plot  # noqa: F401  (applies the shared rcParams)

HERE = Path(__file__).resolve().parent
DATA = HERE / "data_square"
import sys
# Usage: fig_aperture_plot.py [reference: circle|softcircle] [output_name]
REFERENCE = sys.argv[1] if len(sys.argv) > 1 else "circle"
OUTNAME = sys.argv[2] if len(sys.argv) > 2 else "Fig_aperture_symmetry"
REF_TITLE = {"circle": "Circular aperture", "softcircle": "Circular mask"}[REFERENCE]
A = 1.0
VIEW = 1.5  # half-width of the displayed transverse window, um
GAMMA = 0.5  # colour-scale exponent: reveals the weak outer rings


def unfold(d: np.lib.npyio.NpzFile, k: int, grid: np.ndarray) -> np.ndarray:
    """Intensity on a Cartesian (y, z) grid from octant (or 1D) polar data."""
    Y, Z = np.meshgrid(grid, grid, indexing="xy")
    rho = np.hypot(Y, Z)
    I = d["intensity"][k]
    if I.shape[1] == 1:  # rotationally symmetric reference
        out = np.interp(rho, d["rho"], I[:, 0])
    else:
        phi = np.mod(np.arctan2(Z, Y), np.pi / 2)
        phi = np.where(phi > np.pi / 4, np.pi / 2 - phi, phi)
        interp = RegularGridInterpolator((d["rho"], d["phi"]), I, bounds_error=False, fill_value=np.nan)
        out = interp(np.stack([np.clip(rho, 0, d["rho"][-1]), phi], axis=-1))
    return np.where(rho <= d["rho"][-1], out, np.nan)


def non_axisymmetric_fraction(d, k: int) -> float:
    """eta = ||I - <I>_phi|| / ||I|| over the disk (area weighted)."""
    I = d["intensity"][k]
    if I.shape[1] == 1:
        return 0.0
    rho = d["rho"][:, None]
    mean = I.mean(axis=1, keepdims=True)
    return float(np.sqrt(np.sum(rho * (I - mean) ** 2) / np.sum(rho * I**2)))


def ring_modulation(d, k: int) -> tuple[float, float]:
    """(max-min)/mean around the brightest ring (rho >= 0.1 um)."""
    I = d["intensity"][k]
    rho = d["rho"]
    avg = I.mean(axis=1)
    sel = np.where(rho >= 0.1)[0]
    j = sel[np.argmax(avg[sel])]
    return float(rho[j]), float((I[j].max() - I[j].min()) / I[j].mean())


def main() -> None:
    grid = np.linspace(-VIEW, VIEW, 241)
    pols = [("azimuthal", "Azimuthal"), ("radial", "Radial")]
    plane_cols = [(REFERENCE, 0), ("square", 0), ("square", 1), ("square", 2)]

    fig = plt.figure(figsize=(17.4 / 2.54, 9.4 / 2.54))
    gs = fig.add_gridspec(2, 5, width_ratios=[1, 1, 1, 1, 0.06], left=0.075, right=0.705,
                          bottom=0.1, top=0.88, wspace=0.1, hspace=0.18)
    gs_line = fig.add_gridspec(2, 1, left=0.835, right=0.99, bottom=0.1, top=0.88, hspace=0.18)
    letters = iter("abcdefghij")
    metrics: dict = {}
    cmap = mpl.colormaps["inferno"]

    for row, (pol, pol_label) in enumerate(pols):
        maps = {s: np.load(DATA / f"map_{s}_{pol}.npz") for s in (REFERENCE, "square")}
        metrics[pol] = {}
        for col, (shape, k) in enumerate(plane_cols):
            d = maps[shape]
            x = float(d["x"][k])
            I = unfold(d, k, grid)
            peak = np.nanmax(I)
            ax = fig.add_subplot(gs[row, col])
            im = ax.imshow(I / peak, origin="lower", extent=[-VIEW, VIEW, -VIEW, VIEW], cmap=cmap,
                           norm=PowerNorm(GAMMA, vmin=0, vmax=1), interpolation="bilinear")
            ax.set_facecolor("white")
            ax.set_xticks([-1, 0, 1])
            ax.set_yticks([-1, 0, 1])
            ax.tick_params(colors="0.2", length=2)
            if row == 1:
                ax.set_xlabel(r"$y$ ($\mu$m)")
            else:
                ax.set_xticklabels([])
            if col == 0:
                ax.set_ylabel(r"$z$ ($\mu$m)", labelpad=1)
                ax.text(-0.42, 0.5, pol_label, transform=ax.transAxes, rotation=90, ha="center",
                        va="center", fontsize=8, fontweight="bold")
            else:
                ax.set_yticklabels([])
            xlab = r"$x = a$+5 nm" if k == 0 else rf"$x$ = {x:.1f} $\mu$m"
            if row == 0:
                ax.set_title((REF_TITLE if shape == REFERENCE else "Square window") + "\n" + xlab,
                             fontsize=7)
            ax.text(0.98, 0.98, f"max\n{peak:.1f}", transform=ax.transAxes, color="0.1",
                    fontsize=5.5, va="top", ha="right", linespacing=1.0)
            eta = non_axisymmetric_fraction(d, k)
            ax.text(0.98, 0.02, rf"$\eta$={eta * 100:.1f}%", transform=ax.transAxes, color="0.1",
                    fontsize=5.5, va="bottom", ha="right")
            ax.text(0.02, 0.98, f"({next(letters)})", transform=ax.transAxes,
                    fontsize=7.5, fontweight="bold", va="top", ha="left")
            rho_ring, mod = ring_modulation(d, k)
            metrics[pol][f"{shape} x={x:.3f}"] = {
                "peak_intensity": float(peak),
                "non_axisymmetric_fraction_eta": eta,
                "brightest_ring_rho_um": rho_ring,
                "brightest_ring_modulation": mod,
            }
        cax = fig.add_subplot(gs[row, 4])
        cb = fig.colorbar(im, cax=cax, ticks=[0, 0.1, 0.25, 0.5, 1])
        cb.ax.tick_params(labelsize=6, length=2)
        cb.set_label(r"$|E|^2/|E|^2_{\max}$", fontsize=7, labelpad=2)

        # Line cuts along 0 deg (y axis) and 45 deg (diagonal) at x = 2.0 um
        ax = fig.add_subplot(gs_line[row, 0])
        sq, ci = maps["square"], maps[REFERENCE]
        k = 2
        ax.plot(ci["rho"], ci["intensity"][k][:, 0], color="0.55", lw=1.6, label=REF_TITLE.lower())
        ax.plot(sq["rho"], sq["intensity"][k][:, 0], color="#0072B2", lw=1.0, label=r"square, 0$^\circ$")
        ax.plot(sq["rho"], sq["intensity"][k][:, -1], color="#D55E00", lw=1.0, ls="--",
                label=r"square, 45$^\circ$")
        ax.set_xlim(0, VIEW)
        ax.set_ylim(bottom=0)
        ax.set_ylabel(r"$|E|^2/|E_0|^2$", labelpad=1)
        if row == 1:
            ax.set_xlabel(r"$\rho$ ($\mu$m)")
        else:
            ax.set_xticklabels([])
            ax.set_title(r"Cuts at $x$ = 2.0 $\mu$m", fontsize=7, loc="right")
            ax.legend(loc="upper right", handlelength=1.6, fontsize=5.8, borderaxespad=0.2)
        ax.text(0.0, 1.02, f"({next(letters)})", transform=ax.transAxes, fontsize=7.5,
                fontweight="bold", va="bottom", ha="left")

    for ext in ("pdf", "png"):
        fig.savefig(HERE / f"{OUTNAME}.{ext}")
    fig.savefig(HERE / f"{OUTNAME}.tiff", pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)
    (HERE / f"{OUTNAME}_metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=1))


if __name__ == "__main__":
    main()
