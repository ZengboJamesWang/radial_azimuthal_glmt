#!/usr/bin/env python3
"""Extended epsRP sweep (radial and azimuthal): does the post-sphere dark core follow the incident core?

For epsRP = 1, 200, 400, 800 nm (square 4x4 um window, input plane x = -2 um,
2 um sphere), compute transverse y-cut intensity at several x planes:
  * with the sphere (total field), and
  * without the sphere (incident field propagated to the same planes).
Dark-core width uses the manuscript's inverted-FWHM definition: the full width
where intensity crosses halfway between the central minimum and the nearest
surrounding peak.  Contrast = I(axis) / I(ring peak).

The spectrum is normalized over a fixed rho range (0.1-1.6 um) for all epsRP,
so normalization is consistent across the sweep.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repo root
import radial_mie_glmt as glmt
from radial_mie_glmt import (
    PlaneWave,
    SimulationParameters,
    incident_field,
    intensity,
    polarization_component,
    total_field,
    transverse_amplitude,
)

EPS_NM = [1, 200, 400, 800]
X_PLANES = [1.0, 1.5, 1.9, 2.5]
OUT = Path("output_core_extended")
POLARIZATIONS = ["radial", "azimuthal"]


def normalized_rays(p: SimulationParameters) -> list[PlaneWave]:
    glmt._validate_parameters(p)
    rays = glmt._raw_spectrum(p)
    rho = np.linspace(0.1, 1.6, 64)
    num = incident_field(np.full_like(rho, p.input_plane_x), rho, 0 * rho, rays, p.medium_wavenumber)[polarization_component(p)]
    target = transverse_amplitude(rho, p) * p.incident_amplitude
    scale = np.vdot(num, target) / np.vdot(num, num)
    return [PlaneWave(r.k_hat, r.p_hat, r.s_hat, r.weight * scale) for r in rays]


def dark_core(y: np.ndarray, v: np.ndarray) -> dict:
    """Inverted-FWHM full width (um) and contrast; y >= 0 starting at 0."""
    center = v[0]
    peak_i = int(np.argmax(v))
    peak = v[peak_i]
    if peak_i == 0 or peak <= center * 1.001:
        return {"width_um": 0.0, "contrast": 1.0, "ring_rho_um": 0.0, "note": "no central dip"}
    half = 0.5 * (center + peak)
    i = int(np.where(v[: peak_i + 1] >= half)[0][0])
    y0, y1, v0, v1 = y[i - 1], y[i], v[i - 1], v[i]
    r = y0 + (half - v0) * (y1 - y0) / (v1 - v0)
    return {
        "width_um": float(2 * r),
        "contrast": float(center / peak),
        "ring_rho_um": float(y[peak_i]),
    }


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for pol in POLARIZATIONS:
        run(pol)


def run(pol: str) -> None:
    y = np.linspace(0.0, 1.5, 301)
    xx = np.broadcast_to(np.array(X_PLANES)[:, None], (len(X_PLANES), len(y)))
    yy = np.broadcast_to(y[None, :], xx.shape)
    zz = np.zeros_like(xx)
    results, prof_sphere, prof_free = {}, {}, {}
    for eps in EPS_NM:
        p = SimulationParameters(
            profile="regularized_constant",
            polarization=pol,
            core_radius=eps * 1e-3,
            aperture_shape="square",
            aperture_radius=2.0,
            input_plane_x=-2.0,
            square_integration_order=64,
            n_theta=32,
            n_phi=48,
        )
        rays = normalized_rays(p)
        i_sph = intensity(total_field(xx, yy, zz, p, rays))
        i_free = intensity(incident_field(xx, yy, zz, rays, p.medium_wavenumber))
        i_in = intensity(incident_field(np.full_like(y, -2.0), y, 0 * y, rays, p.medium_wavenumber))
        prof_sphere[eps], prof_free[eps] = i_sph, i_free
        results[f"{eps} nm"] = {
            "incident_plane_x=-2": dark_core(y, i_in),
            "with_sphere": {f"x={x}": dark_core(y, i_sph[k]) for k, x in enumerate(X_PLANES)},
            "no_sphere": {f"x={x}": dark_core(y, i_free[k]) for k, x in enumerate(X_PLANES)},
        }
        print(f"{pol} epsRP={eps} nm done", flush=True)

    (OUT / f"core_extended_{pol}.json").write_text(json.dumps(results, indent=2))

    # Figure 1: dark-core width vs epsRP, with vs without sphere
    fig, ax = plt.subplots(1, 2, figsize=(12.5, 4.8), constrained_layout=True)
    for k, x in enumerate(X_PLANES):
        w_s = [results[f"{e} nm"]["with_sphere"][f"x={x}"]["width_um"] * 1e3 for e in EPS_NM]
        w_f = [results[f"{e} nm"]["no_sphere"][f"x={x}"]["width_um"] * 1e3 for e in EPS_NM]
        line, = ax[0].plot(EPS_NM, w_s, "o-", label=f"with sphere, x = {x} µm")
        ax[0].plot(EPS_NM, w_f, "s--", color=line.get_color(), alpha=0.6, label=f"no sphere, x = {x} µm")
    w_in = [results[f"{e} nm"]["incident_plane_x=-2"]["width_um"] * 1e3 for e in EPS_NM]
    ax[0].plot(EPS_NM, w_in, "k^:", label="incident plane x = −2 µm")
    ax[0].set_xlabel("epsRP (nm)")
    ax[0].set_ylabel("dark-core width, inverted FWHM (nm)")
    ax[0].set_title(f"Dark-core width vs incident core size ({pol})")
    ax[0].legend(frameon=False, fontsize=7)
    ax[0].grid(True, color="0.9")

    k = X_PLANES.index(1.9)
    for eps in EPS_NM:
        line, = ax[1].plot(y, prof_sphere[eps][k], label=f"with sphere, epsRP = {eps} nm")
        ax[1].plot(y, prof_free[eps][k], "--", color=line.get_color(), alpha=0.6)
    ax[1].set_xlabel("y (µm), x = 1.9 µm")
    ax[1].set_ylabel(r"$|E|^2/|E_0|^2$")
    ax[1].set_title("Solid: with sphere; dashed: no sphere")
    ax[1].legend(frameon=False, fontsize=8)
    ax[1].grid(True, color="0.9")
    fig.savefig(OUT / f"core_extended_{pol}.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    main()
