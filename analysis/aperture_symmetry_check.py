#!/usr/bin/env python3
"""Quantify azimuthal symmetry breaking caused by the input-window shape.

Compares square (COMSOL-like) and circular input windows, and a larger square,
for the regularized-constant radial beam behind a 2 um sphere.  For each case,
intensity is sampled around circles (rho fixed) at several x planes; the
azimuthal variation (max-min)/mean measures departure from rotational symmetry.
Also reports axis vs diagonal transverse profiles, which y/z cuts cannot reveal.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repo root
from radial_mie_glmt import SimulationParameters, build_radial_spectrum, intensity, total_field

OUT = Path("output_aperture_symmetry")
X_PLANES = [1.0, 1.9, 2.5]
RHOS = [0.25, 0.5, 0.75]
N_ANG = 72
CASES = {
    "square_2um (current COMSOL)": dict(aperture_shape="square", aperture_radius=2.0),
    "circle_2um": dict(aperture_shape="circle", aperture_radius=2.0),
    "square_4um": dict(aperture_shape="square", aperture_radius=4.0),
}


def params(**kw) -> SimulationParameters:
    base = dict(
        profile="regularized_constant",
        core_radius=0.001,
        input_plane_x=-2.0,
        square_integration_order=64,
        n_theta=32,
        n_phi=48,
    )
    base.update(kw)
    if base["aperture_radius"] > 3:
        base["square_integration_order"] = 96
    return SimulationParameters(**base)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    ang = np.linspace(0, 2 * np.pi, N_ANG, endpoint=False)
    s = np.linspace(0, 2.0, 101)
    results = {}
    profiles = {}
    for name, kw in CASES.items():
        p = params(**kw)
        rays = build_radial_spectrum(p)
        res = {}
        for x in X_PLANES:
            for r in RHOS:
                I = intensity(total_field(np.full(N_ANG, x), r * np.cos(ang), r * np.sin(ang), p, rays))
                res[f"x={x},rho={r}"] = {
                    "mean": float(I.mean()),
                    "peak_to_peak_over_mean": float((I.max() - I.min()) / I.mean()),
                }
        # axis (along y) vs diagonal (45 deg) profile at x = 2.5
        x = 2.5
        I_axis = intensity(total_field(np.full_like(s, x), s, 0 * s, p, rays))
        I_diag = intensity(total_field(np.full_like(s, x), s / np.sqrt(2), s / np.sqrt(2), p, rays))
        res["x=2.5 axis-vs-diagonal relative L2"] = float(
            np.linalg.norm(I_axis - I_diag) / np.linalg.norm(I_axis)
        )
        profiles[name] = (I_axis, I_diag)
        results[name] = res
        print(name, json.dumps(res, indent=1), flush=True)

    (OUT / "aperture_symmetry.json").write_text(json.dumps(results, indent=2))

    fig, ax = plt.subplots(1, len(CASES), figsize=(14, 4.2), constrained_layout=True, sharey=True)
    for a, (name, (ia, idg)) in zip(ax, profiles.items()):
        a.plot(s, ia, label="along y (0°)")
        a.plot(s, idg, "--", label="diagonal (45°)")
        a.set_title(name, fontsize=10)
        a.set_xlabel("ρ (µm), x = 2.5 µm")
        a.grid(True, color="0.9")
    ax[0].set_ylabel(r"$|E|^2/|E_0|^2$")
    ax[0].legend(frameon=False)
    fig.savefig(OUT / "axis_vs_diagonal.png", dpi=200)


if __name__ == "__main__":
    main()
