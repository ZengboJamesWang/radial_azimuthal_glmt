#!/usr/bin/env python3
"""Sweep the regularized-constant core (epsRP) and measure the post-sphere dark zone.

For each epsRP the transverse y-cut (z = 0) of |E|^2/|E0|^2 is computed at
several x planes behind the sphere.  The dark-zone radius is the distance from
the axis where the intensity first reaches halfway between the on-axis value
and the nearest off-axis maximum (the focused ring).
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

CORE_RADII = [0.001, 0.01, 0.05, 0.1, 0.2]  # epsRP in micrometres
X_PLANES = [1.0, 1.5, 1.9, 2.5]             # sphere spans x = -1..1 um
OUTPUT_DIR = Path("output_core_sweep")


def dark_zone_radius(y: np.ndarray, values: np.ndarray) -> float:
    """Half-intensity radius of the central dip, measured from the axis."""
    positive = y >= 0.0
    y_pos, v_pos = y[positive], values[positive]
    center = v_pos[0]
    # nearest off-axis maximum (the focused ring)
    peak_index = int(np.argmax(v_pos[1:])) + 1
    peak = v_pos[peak_index]
    half = 0.5 * (center + peak)
    crossing = np.where(v_pos[: peak_index + 1] >= half)[0]
    if crossing.size == 0:
        return float("nan")
    i = crossing[0]
    if i == 0:
        return 0.0
    # linear interpolation between samples i-1 and i
    y0, y1 = y_pos[i - 1], y_pos[i]
    v0, v1 = v_pos[i - 1], v_pos[i]
    return float(y0 + (half - v0) * (y1 - y0) / (v1 - v0))


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    transverse = np.linspace(0.0, 2.0, 201)
    results: dict[str, dict[str, float]] = {}
    profiles: dict[float, np.ndarray] = {}

    for eps in CORE_RADII:
        p = SimulationParameters(
            profile="regularized_constant",
            core_radius=eps,
            aperture_shape="square",
            aperture_radius=2.0,
            input_plane_x=-2.0,
            square_integration_order=64,
            n_theta=32,
            n_phi=48,
        )
        rays = build_radial_spectrum(p)
        xx = np.broadcast_to(np.array(X_PLANES)[:, None], (len(X_PLANES), len(transverse)))
        yy = np.broadcast_to(transverse[None, :], xx.shape)
        zz = np.zeros_like(xx)
        i_cut = intensity(total_field(xx, yy, zz, p, rays), p.incident_amplitude)
        profiles[eps] = i_cut
        results[str(eps)] = {
            f"x={x:.2f}": dark_zone_radius(transverse, i_cut[k])
            for k, x in enumerate(X_PLANES)
        }
        print(f"epsRP={eps} um done", flush=True)

    # plot: one panel per plane, dark-zone radius vs epsRP
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.8), constrained_layout=True)
    for k, x in enumerate(X_PLANES):
        radii = [results[str(e)][f"x={x:.2f}"] for e in CORE_RADII]
        ax[0].plot(CORE_RADII, radii, "o-", label=f"x = {x:.2f} µm")
    ax[0].plot(CORE_RADII, CORE_RADII, "k--", label="epsRP (bare)")
    ax[0].set_xscale("log")
    ax[0].set_yscale("log")
    ax[0].set_xlabel("epsRP (µm)")
    ax[0].set_ylabel("dark-zone half-intensity radius (µm)")
    ax[0].legend(frameon=False)
    ax[0].grid(True, color="0.9")

    for eps in CORE_RADII:
        ax[1].plot(transverse, profiles[eps][-1], label=f"epsRP={eps} µm")
    ax[1].set_xlabel("y (µm), x = %.2f µm" % X_PLANES[-1])
    ax[1].set_ylabel(r"$|E|^2/|E_0|^2$")
    ax[1].set_title("Transverse profiles behind sphere")
    ax[1].legend(frameon=False, fontsize=8)
    ax[1].grid(True, color="0.9")
    fig.savefig(OUTPUT_DIR / "core_dark_zone_sweep.png", dpi=200)
    plt.close(fig)

    out = {"core_radii_um": CORE_RADII, "x_planes_um": X_PLANES, "dark_zone_radius_um": results}
    (OUTPUT_DIR / "core_dark_zone_sweep.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
