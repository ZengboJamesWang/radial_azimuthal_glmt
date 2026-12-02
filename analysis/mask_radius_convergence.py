#!/usr/bin/env python3
"""How large must the smooth circular mask be to mimic an unmasked (infinite) beam?

Incident amplitude: rho/sqrt(rho^2+eps^2) * flc2hs(Rap - rho, dap), radial
polarization, input plane x = -2 um, 2 um sphere.  The mask is COMSOL's flc2hs
(C2 smoothed step); the axisymmetric spectrum is computed by a Hankel transform.
Transverse profiles behind the sphere are compared as Rap increases.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.special import j1

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repo root
import radial_mie_glmt as glmt
from radial_mie_glmt import SimulationParameters, build_radial_spectrum, intensity, total_field

DAP = 0.2
RAPS = [1.5, 2.0, 3.0, 4.0, 6.0]
X_PLANES = [1.0, 1.9, 2.5]
OUT = Path("output_mask_convergence")


def flc2hs(x: np.ndarray, scale: float) -> np.ndarray:
    """COMSOL flc2hs: smoothed Heaviside with continuous 2nd derivative."""
    t = np.clip(x / scale, -1.0, 1.0)
    return 0.5 + t * (15.0 / 16.0 - t * t * (5.0 / 8.0 - 3.0 / 16.0 * t * t))


def masked_amplitude(rho, p):
    rho = np.asarray(rho, dtype=float)
    return rho / np.sqrt(rho * rho + p.core_radius**2) * flc2hs(p.aperture_radius - rho, DAP)


def masked_hankel(q, p):
    upper = p.aperture_radius + DAP
    nodes, weights = leggauss(800)
    rho = 0.5 * upper * (nodes + 1.0)
    drho = 0.5 * upper * weights
    return float(np.sum(drho * rho * masked_amplitude(rho, p) * j1(q * rho)))


# Patch the solver: circular, axisymmetric path with the masked amplitude.
glmt._hankel_spectrum = masked_hankel
glmt.transverse_amplitude = masked_amplitude


def main() -> None:
    OUT.mkdir(exist_ok=True)
    s = np.linspace(0.0, 1.5, 151)
    profiles = {}
    for rap in RAPS:
        p = SimulationParameters(
            profile="regularized_constant",
            core_radius=0.001,
            aperture_shape="circle",
            aperture_radius=rap,
            input_plane_x=-2.0,
            n_theta=48 if rap > 3 else 32,
            n_phi=24,
        )
        rays = build_radial_spectrum(p)
        xx = np.broadcast_to(np.array(X_PLANES)[:, None], (len(X_PLANES), len(s)))
        yy = np.broadcast_to(s[None, :], xx.shape)
        profiles[rap] = intensity(total_field(xx, yy, np.zeros_like(xx), p, rays))
        print("Rap", rap, "done", flush=True)

    ref = profiles[RAPS[-1]]
    summary = {}
    for rap in RAPS:
        summary[str(rap)] = {
            f"x={x}": {
                "rel_L2_vs_largest": float(np.linalg.norm(profiles[rap][k] - ref[k]) / np.linalg.norm(ref[k])),
                "on_axis_I": float(profiles[rap][k][0]),
                "ring_peak_I": float(profiles[rap][k].max()),
                "ring_peak_rho": float(s[profiles[rap][k].argmax()]),
            }
            for k, x in enumerate(X_PLANES)
        }
    (OUT / "mask_convergence.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=1))

    fig, ax = plt.subplots(1, len(X_PLANES), figsize=(14, 4.2), constrained_layout=True)
    for k, x in enumerate(X_PLANES):
        for rap in RAPS:
            ax[k].plot(s, profiles[rap][k], label=f"Rap = {rap} µm")
        ax[k].set_title(f"x = {x} µm")
        ax[k].set_xlabel("ρ (µm)")
        ax[k].grid(True, color="0.9")
    ax[0].set_ylabel(r"$|E|^2/|E_0|^2$")
    ax[0].legend(frameon=False, fontsize=8)
    fig.savefig(OUT / "mask_convergence.png", dpi=200)


if __name__ == "__main__":
    main()
