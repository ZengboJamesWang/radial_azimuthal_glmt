#!/usr/bin/env python3
"""Compute data for the square-window (no mask) revision figures.

Conditions: lambda0 = 1000 nm, n_m = 1.33, n_p = 1.90, sphere diameter 2 um,
input plane x = -2 um, A(rho) = E0 rho/sqrt(rho^2+eps^2) prescribed over the
full 4 x 4 um square input window (half-width 2 um, hard edge, no mask).

Task A  eps sweep (1-400 nm), both polarizations: y-cuts (z = 0) at planes
        x = a + 5 nm ... 2.5 um  ->  data_square/eps_<pol>_<eps>nm.npz
Task B  eps = 200 nm transverse maps on a polar octant (0-45 deg; the square
        window and the radial/azimuthal fields share C4v symmetry, so the
        intensity is fully determined by one octant), plus the same planes
        with an inscribed hard circular aperture (radius 2 um) as the
        rotationally symmetric reference -> data_square/map_<shape>_<pol>.npz
Numerics: theta_max 80 deg, n_theta = n_phi = 48, square order 64 (converged:
doubling any of them changes |E|^2 by < 1e-4 of the peak).
"""

from __future__ import annotations

import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from fig_eps_compute import bright_spot_fwhm, dark_core_width  # noqa: E402
from radial_mie_glmt import SimulationParameters, build_radial_spectrum, intensity, total_field  # noqa: E402

DATA = HERE / "data_square"
EPS_NM = [1, 50, 100, 200, 300, 400]
POLARIZATIONS = ["azimuthal", "radial"]
A = 1.0
X_SWEEP = np.round(np.concatenate(([A + 0.005], np.arange(1.1, 2.5001, 0.1))), 4)
Y_SWEEP = np.linspace(0.0, 1.5, 201)
X_MAP = np.array([A + 0.005, 1.5, 2.0])
RHO_MAP = np.linspace(0.0, 1.5, 76)
PHI_MAP = np.deg2rad(np.linspace(0.0, 45.0, 19))

BASE = dict(
    wavelength0=1.0,
    sphere_diameter=2.0 * A,
    sphere_index=1.90 + 0.0j,
    medium_index=1.33,
    profile="regularized_constant",
    aperture_shape="square",
    aperture_radius=2.0,
    square_integration_order=64,
    input_plane_x=-2.0,
    theta_max_deg=80.0,
    n_theta=48,
    n_phi=48,
)


def params(pol: str, eps_nm: float, **overrides) -> SimulationParameters:
    return SimulationParameters(**{**BASE, "polarization": pol, "core_radius": eps_nm * 1e-3, **overrides})


def sweep_job(pol: str, eps: int) -> str:
    p = params(pol, eps)
    rays = build_radial_spectrum(p)
    xx = np.broadcast_to(X_SWEEP[:, None], (len(X_SWEEP), len(Y_SWEEP)))
    yy = np.broadcast_to(Y_SWEEP[None, :], xx.shape)
    e = total_field(xx, yy, np.zeros_like(xx), p, rays)
    np.savez_compressed(DATA / f"eps_{pol}_{eps}nm.npz", x=X_SWEEP, y=Y_SWEEP, intensity=intensity(e))
    return f"sweep {pol} eps={eps} nm"


def map_job(shape: str, pol: str) -> str:
    if shape == "square":
        p = params(pol, 200)
        phi = PHI_MAP
    else:
        p = params(pol, 200, aperture_shape="circle", n_theta=64, n_phi=32)
        phi = np.array([0.0])  # rotationally symmetric: one azimuth suffices
    rays = build_radial_spectrum(p)
    X, R, F = np.meshgrid(X_MAP, RHO_MAP, phi, indexing="ij")
    I = intensity(total_field(X, R * np.cos(F), R * np.sin(F), p, rays))
    extra = {}
    if shape == "square":
        # Spot-check the C4v symmetry assumption outside the computed octant.
        test_phi = np.deg2rad([0.0, 30.0, 60.0, 120.0, 210.0, 330.0])
        folded = np.deg2rad([0.0, 30.0, 30.0, 30.0, 30.0, 30.0])
        xs = np.full(len(test_phi), 2.0)
        rr = 0.45
        I_test = intensity(total_field(xs, rr * np.cos(test_phi), rr * np.sin(test_phi), p, rays))
        I_fold = intensity(total_field(xs, rr * np.cos(folded), rr * np.sin(folded), p, rays))
        extra["symmetry_check_max_rel_dev"] = float(np.max(np.abs(I_test - I_fold)) / np.max(I_fold))
    np.savez_compressed(
        DATA / f"map_{shape}_{pol}.npz", x=X_MAP, rho=RHO_MAP, phi=phi, intensity=I, **extra
    )
    return f"map {shape} {pol}" + (f" C4v check {extra['symmetry_check_max_rel_dev']:.1e}" if extra else "")


def run(job: tuple) -> str:
    kind, *args = job
    return sweep_job(*args) if kind == "sweep" else map_job(*args)


def summarize() -> None:
    out: dict = {
        "conditions": {**{k: (str(v) if isinstance(v, complex) else v) for k, v in BASE.items()},
                       "eps_nm": EPS_NM, "x_planes_um": X_SWEEP.tolist()}
    }
    for pol in POLARIZATIONS:
        out[pol] = {}
        for eps in EPS_NM:
            d = np.load(DATA / f"eps_{pol}_{eps}nm.npz")
            rows = []
            for k, x in enumerate(d["x"]):
                v = d["intensity"][k]
                w, c = dark_core_width(d["y"], v)
                rows.append({"x_um": float(x), "dark_core_width_nm": w, "contrast": c,
                             "bright_fwhm_nm": bright_spot_fwhm(d["y"], v),
                             "I_axis": float(v[0]), "I_max": float(v.max())})
            out[pol][str(eps)] = rows
    (DATA / "eps_metrics.json").write_text(json.dumps(out, indent=2))


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    jobs = [("map", "square", pol) for pol in POLARIZATIONS]
    jobs += [("sweep", pol, eps) for pol in POLARIZATIONS for eps in EPS_NM]
    jobs += [("map", "circle", pol) for pol in POLARIZATIONS]
    jobs = [j for j in jobs if not (
        DATA / (f"map_{j[1]}_{j[2]}.npz" if j[0] == "map" else f"eps_{j[1]}_{j[2]}nm.npz")).exists()]
    with Pool(4) as pool:
        for msg in pool.imap_unordered(run, jobs):
            print(msg, "done", flush=True)
    summarize()
    print("metrics written", flush=True)


if __name__ == "__main__":
    main()
