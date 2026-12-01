#!/usr/bin/env python3
"""Plot the publication figure: effect of eps on the post-sphere field.

Reads data written by fig_eps_compute.py; writes PDF (vector), PNG and TIFF
(600 dpi) to figures_revision/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from radial_mie_glmt import SimulationParameters, transverse_amplitude  # noqa: E402

HERE = Path(__file__).resolve().parent
# Usage: fig_eps_plot.py [data_dir_name] [output_name]
DATA = HERE / (sys.argv[1] if len(sys.argv) > 1 else "data")
OUTNAME = sys.argv[2] if len(sys.argv) > 2 else "Fig_eps_insensitivity"
SELECTED_EPS = 200
A = 1.0  # sphere radius, um

mpl.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 8,
    "axes.labelsize": 8,
    "axes.titlesize": 8,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "legend.fontsize": 6.5,
    "axes.linewidth": 0.6,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.minor.width": 0.4,
    "ytick.minor.width": 0.4,
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.top": True,
    "ytick.right": True,
    "lines.linewidth": 1.0,
    "legend.frameon": False,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "savefig.dpi": 600,
})


def eps_style(eps: int, eps_list: list[int]) -> dict:
    if eps == SELECTED_EPS:
        return {"color": "black", "lw": 1.4, "zorder": 5}
    others = [e for e in eps_list if e != SELECTED_EPS]
    cmap = mpl.colormaps["viridis"]
    return {"color": cmap(0.08 + 0.8 * others.index(eps) / max(len(others) - 1, 1)), "lw": 0.9, "zorder": 3}


def label(ax, text: str) -> None:
    ax.text(-0.2, 1.04, text, transform=ax.transAxes, fontsize=9, fontweight="bold", va="bottom")


def series(metrics: dict, pol: str, eps: int, key: str) -> tuple[np.ndarray, np.ndarray]:
    rows = metrics[pol][str(eps)]
    return np.array([r["x_um"] for r in rows]), np.array([r[key] for r in rows], dtype=float)


def value_at(metrics: dict, pol: str, eps: int, key: str, x: float) -> float:
    xs, vs = series(metrics, pol, eps, key)
    return float(vs[np.argmin(np.abs(xs - x))])


def main() -> None:
    metrics = json.loads((DATA / "eps_metrics.json").read_text())
    cond = metrics["conditions"]
    eps_list = cond["eps_nm"]
    x_surf = A + 0.005

    fig, axes = plt.subplots(2, 3, figsize=(17.4 / 2.54, 11.0 / 2.54))
    fig.subplots_adjust(left=0.075, right=0.985, bottom=0.095, top=0.94, wspace=0.42, hspace=0.5)
    (ax_a, ax_b, ax_c), (ax_d, ax_e, ax_f) = axes

    # (a) prescribed incident intensity on the input plane
    square = cond["aperture_shape"] == "square"
    rho = np.linspace(0.0, 2.6 if square else 3.6, 721)
    for eps in eps_list:
        p = SimulationParameters(
            profile="regularized_constant",
            core_radius=eps * 1e-3,
            aperture_shape=cond["aperture_shape"],
            aperture_radius=cond["aperture_radius"],
            aperture_edge_width=cond.get("aperture_edge_width", 0.2),
        )
        amp = transverse_amplitude(rho, p)
        if square:  # profile along the y axis, truncated at the window edge
            amp = np.where(rho <= cond["aperture_radius"], amp, 0.0)
        ax_a.plot(rho, amp ** 2, label=f"{eps} nm", **eps_style(eps, eps_list))
    ax_a.axvspan(0, A, color="0.9", zorder=0, lw=0)
    ax_a.text(0.5 * A, 0.06, "sphere\nradius", ha="center", va="bottom", fontsize=6.5, color="0.35")
    ax_a.set_xlim(0, rho[-1])
    ax_a.set_ylim(0, 1.08)
    ax_a.set_xlabel(r"$y$ ($\mu$m), $z$ = 0" if square else r"$\rho$ ($\mu$m)")
    ax_a.set_ylabel(r"$|E_t|^2/|E_0|^2$ at $x_{\rm in}$")
    ax_a.set_title("Incident field (input plane)")
    ax_a.legend(title=r"$\varepsilon$", loc="center right" if not square else "center left",
                bbox_to_anchor=None if not square else (0.38, 0.45), handlelength=1.4, title_fontsize=6.5)
    label(ax_a, "(a)")

    # (b) azimuthal transverse profiles at the rear surface and x = 2.0 um
    for eps in eps_list:
        d = np.load(DATA / f"eps_azimuthal_{eps}nm.npz")
        k1 = int(np.argmin(np.abs(d["x"] - x_surf)))
        k2 = int(np.argmin(np.abs(d["x"] - 2.0)))
        st = eps_style(eps, eps_list)
        ax_b.plot(d["y"], d["intensity"][k1], **st)
        ax_b.plot(d["y"], d["intensity"][k2], ls="--", **st)
    ax_b.set_xlim(0, 1.5)
    ax_b.set_ylim(bottom=0)
    ax_b.set_xlabel(r"$y$ ($\mu$m)")
    ax_b.set_ylabel(r"$|E|^2/|E_0|^2$")
    ax_b.set_title("Azimuthal: transverse profiles")
    ax_b.plot([], [], color="0.3", label=r"$x = a$ + 5 nm")
    ax_b.plot([], [], color="0.3", ls="--", label=r"$x$ = 2.0 $\mu$m")
    ax_b.legend(loc="upper right", handlelength=1.8)
    label(ax_b, "(b)")

    # (c) azimuthal dark-core width vs x
    for eps in eps_list:
        xs, w = series(metrics, "azimuthal", eps, "dark_core_width_nm")
        ax_c.plot(xs, w, **eps_style(eps, eps_list))
    ax_c.set_xlim(A, 2.5)
    ax_c.set_ylim(0, None)
    ax_c.set_xlabel(r"$x$ ($\mu$m)")
    ax_c.set_ylabel("Dark-core width (nm)")
    ax_c.set_title("Azimuthal: dark-core width")
    label(ax_c, "(c)")

    # (d) radial on-axis intensity vs x
    for eps in eps_list:
        xs, i0 = series(metrics, "radial", eps, "I_axis")
        ax_d.plot(xs, i0, **eps_style(eps, eps_list))
    ax_d.set_yscale("log")
    ax_d.set_xlim(A, 2.5)
    ax_d.set_xlabel(r"$x$ ($\mu$m)")
    ax_d.set_ylabel(r"On-axis $|E|^2/|E_0|^2$")
    ax_d.set_title("Radial: on-axis intensity")
    label(ax_d, "(d)")

    # (e) radial central-spot FWHM vs x
    for eps in eps_list:
        xs, f = series(metrics, "radial", eps, "bright_fwhm_nm")
        ax_e.plot(xs, f, **eps_style(eps, eps_list))
    ax_e.set_xlim(A, 2.5)
    ax_e.set_ylim(0, None)
    ax_e.set_xlabel(r"$x$ ($\mu$m)")
    ax_e.set_ylabel("Central-spot FWHM (nm)")
    ax_e.set_title("Radial: focal-spot width")
    label(ax_e, "(e)")

    # (f) summary: post-sphere widths vs eps, with incident core width 2*eps
    eps_arr = np.array(eps_list, dtype=float)
    ax_f.plot(eps_arr, 2 * eps_arr, ls=":", color="0.25", lw=1.0, label=r"incident core, $2\varepsilon$")
    markers = {"azimuthal": "o", "radial": "s"}
    entries = [
        ("azimuthal", "dark_core_width_nm", x_surf, r"azim. dark core, $x=a$"),
        ("azimuthal", "dark_core_width_nm", 1.5, r"azim. dark core, $x$=1.5 $\mu$m"),
        ("azimuthal", "dark_core_width_nm", 2.0, r"azim. dark core, $x$=2.0 $\mu$m"),
        ("radial", "bright_fwhm_nm", x_surf, r"radial spot FWHM, $x=a$"),
        ("radial", "bright_fwhm_nm", 1.5, r"radial spot FWHM, $x$=1.5 $\mu$m"),
    ]
    colors = ["#0072B2", "#56B4E9", "#009E73", "#D55E00", "#E69F00"]
    for (pol, key, x, lab), col in zip(entries, colors):
        vals = [value_at(metrics, pol, e, key, x) for e in eps_list]
        ax_f.plot(eps_arr, vals, marker=markers[pol], ms=3.2, color=col, lw=0.9, label=lab)
    ax_f.plot([SELECTED_EPS, SELECTED_EPS], [0, 640], color="0.6", lw=0.6, ls="--", zorder=0)
    ax_f.set_xlim(0, 410)
    ax_f.set_ylim(0, 1150)
    ax_f.set_xlabel(r"$\varepsilon$ (nm)")
    ax_f.set_ylabel("Width (nm)")
    ax_f.set_title(r"Summary: width vs $\varepsilon$")
    ax_f.legend(loc="upper left", handlelength=1.6, fontsize=5.8, borderaxespad=0.2, labelspacing=0.25)
    label(ax_f, "(f)")

    for ext in ("pdf", "png"):
        fig.savefig(HERE / f"{OUTNAME}.{ext}")
    fig.savefig(HERE / f"{OUTNAME}.tiff", pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)

    # Text table of the quantities in panel (f), relative to eps = 200 nm
    lines = ["quantity\t" + "\t".join(f"{e} nm" for e in eps_list) + "\tmax |dev| vs 200 nm"]
    for pol, key, x, lab in entries:
        vals = np.array([value_at(metrics, pol, e, key, x) for e in eps_list])
        ref = vals[eps_list.index(SELECTED_EPS)]
        dev = np.nanmax(np.abs(vals - ref) / ref) * 100
        lines.append(f"{lab}\t" + "\t".join(f"{v:.0f}" for v in vals) + f"\t{dev:.1f}%")
    (HERE / f"{OUTNAME}_table.tsv").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
