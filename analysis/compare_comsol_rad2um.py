#!/usr/bin/env python3
"""Compare COMSOL 1D y-cut profiles (radial, 2 um sphere, n_p=1.90, n_m=1.33) with GLMT.

COMSOL files: <folder>/Rad_2um_<x>um.csv, two columns (y in um, ewfd.normE^2),
lines starting with '%' are headers. Each file is one cut at x (sphere centre
at origin, propagation +x), taken along y at z = 0.

Usage:
    python compare_comsol_rad2um.py --data "/path/to/Rad 2um" [--eps-um 0.2]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repo root
from radial_mie_glmt import SimulationParameters, build_radial_spectrum, intensity, total_field

FNAME = re.compile(r"(Rad|Azi)_2um_([0-9.]+)um(_cleaned)?\.csv$")


def load_comsol(path: Path) -> tuple[np.ndarray, np.ndarray]:
    # raw COMSOL files: '%' header lines; cleaned files: one text header line 'y_um,cleaned_intensity'
    with open(path) as fh:
        first = fh.readline()
    skip = 0 if first.lstrip().startswith("%") or first[:1].lstrip("-+").replace(".", "").replace("e", "").isdigit() else 1
    data = np.loadtxt(path, delimiter=",", comments="%", skiprows=skip)
    order = np.argsort(data[:, 0])
    return data[order, 0], data[order, 1]


def inverted_fwhm(y: np.ndarray, i: np.ndarray, halfwidth: float = 0.9) -> float:
    """Dark-core width: distance between the inner half-maximum crossings (um)."""
    mask = np.abs(y) <= halfwidth
    y, i = y[mask], i[mask]
    c = int(np.argmin(np.abs(y)))
    lpk = int(np.argmax(i[: c + 1]))
    rpk = c + int(np.argmax(i[c:]))
    ipk = min(i[lpk], i[rpk])
    thr = i[c] + 0.5 * (ipk - i[c])
    # walk outward from centre to the crossing
    yl = None
    for k in range(c, 0, -1):
        if i[k - 1] >= thr > i[k]:
            yl = y[k - 1] + (thr - i[k - 1]) * (y[k] - y[k - 1]) / (i[k] - i[k - 1])
            break
    yr = None
    for k in range(c, len(y) - 1):
        if i[k + 1] >= thr > i[k]:
            yr = y[k] + (thr - i[k]) * (y[k + 1] - y[k]) / (i[k + 1] - i[k])
            break
    if yl is None or yr is None:
        return float("nan")
    return float(yr - yl)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True, help="Folder with Rad_2um_<x>um.csv files")
    ap.add_argument("--eps-um", type=float, default=0.2, help="COMSOL epsRP in um (paper: 0.2)")
    ap.add_argument("--n-theta", type=int, default=48)
    ap.add_argument("--n-phi", type=int, default=48)
    ap.add_argument("--square-order", type=int, default=64)
    ap.add_argument("--polarization", choices=["radial", "azimuthal"], default="radial")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    files = []
    prefix = "Rad" if args.polarization == "radial" else "Azi"
    if args.out is None:
        args.out = Path("results/comparisons") / f"output_comsol_{prefix.lower()}_compare_rad2um"
    for f in sorted(args.data.glob(f"{prefix}_2um_*um*.csv")):
        m = FNAME.search(f.name)
        if m:
            files.append((float(m.group(2)), f))
    files.sort()
    if not files:
        raise SystemExit(f"No Rad_2um_<x>um.csv files found in {args.data}")

    params = SimulationParameters(
        wavelength0=1.0,
        sphere_diameter=2.0,
        sphere_index=1.90 + 0.0j,
        medium_index=1.33,
        polarization=args.polarization,
        profile="regularized_constant",
        core_radius=args.eps_um,
        aperture_radius=2.0,
        aperture_shape="square",
        square_integration_order=args.square_order,
        input_plane_x=-2.0,
        theta_max_deg=80.0,
        n_theta=args.n_theta,
        n_phi=args.n_phi,
    )
    rays = build_radial_spectrum(params)

    args.out.mkdir(parents=True, exist_ok=True)
    n = len(files)
    fig, axes = plt.subplots(n, 1, figsize=(7, 2.3 * n), sharex=True, constrained_layout=True)
    axes = np.atleast_1d(axes)
    summary: dict[str, dict[str, float]] = {}
    rows = []

    for ax, (x_um, path) in zip(axes, files):
        y_c, i_c = load_comsol(path)
        xx = np.full_like(y_c, x_um)
        zz = np.zeros_like(y_c)
        e = total_field(xx, y_c, zz, params, rays)
        i_g = intensity(e, params.incident_amplitude)

        diff = i_g - i_c
        scale = np.max(np.abs(i_c))
        rel_l2 = float(np.linalg.norm(diff) / np.linalg.norm(i_c))
        key = f"x={x_um:g}um"
        summary[key] = {
            "relative_L2_difference": rel_l2,
            "max_abs_difference": float(np.max(np.abs(diff))),
            "max_abs_difference_pct_of_COMSOL_peak": float(100 * np.max(np.abs(diff)) / scale),
            "COMSOL_peak": float(np.max(i_c)),
            "GLMT_peak": float(np.max(i_g)),
            "COMSOL_axis": float(np.interp(0.0, y_c, i_c)),
            "GLMT_axis": float(np.interp(0.0, y_c, i_g)),
            "COMSOL_dark_core_width_um": inverted_fwhm(y_c, i_c),
            "GLMT_dark_core_width_um": inverted_fwhm(y_c, i_g),
            "n_points": int(len(y_c)),
        }
        for yy, a, b in zip(y_c, i_c, i_g):
            rows.append((x_um, yy, a, b))

        ax.plot(y_c, i_c, color="k", lw=1.2, label="COMSOL")
        ax.plot(y_c, i_g, color="#c44e52", lw=1.0, ls="--", label="GLMT")
        ax.set_ylabel(r"$|E|^2/|E_0|^2$")
        ax.set_title(f"x = {x_um:g} µm   (relative L2 diff {rel_l2:.2%})", fontsize=10)
        ax.set_xlim(-2, 2)
        ax.set_ylim(bottom=0)
        ax.grid(True, color="0.9", lw=0.6)
    axes[-1].set_xlabel("y (µm), z = 0")
    axes[0].legend(loc="upper right", fontsize=8)
    fig.savefig(args.out / "comsol_vs_glmt_rad2um.png", dpi=200)

    np.savetxt(
        args.out / "comsol_vs_glmt_rad2um_points.csv",
        np.array(rows),
        delimiter=",",
        header="x_um,y_um,comsol_E2_over_E0_sq,glmt_E2_over_E0_sq",
        comments="",
    )
    report = {
        "conditions": {
            "wavelength0_um": 1.0,
            "sphere_diameter_um": 2.0,
            "sphere_index": "1.90",
            "medium_index": 1.33,
            "polarization": args.polarization,
            "epsRP_um": args.eps_um,
            "aperture": "square 4x4 um, no mask",
            "input_plane_x_um": -2.0,
            "n_theta": args.n_theta,
            "n_phi": args.n_phi,
            "square_integration_order": args.square_order,
        },
        "comparison": summary,
    }
    (args.out / "comparison_metrics.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(summary, indent=2))
    print(f"\nWritten to {args.out.resolve()}")


if __name__ == "__main__":
    main()
