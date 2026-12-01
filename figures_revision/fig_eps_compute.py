#!/usr/bin/env python3
"""Compute data for the revision figure: insensitivity of the post-sphere
field to the regularization width eps (epsRP / epsAP).

Conditions (2 um sphere example, also used for the COMSOL-vs-GLMT benchmark):
  wavelength 1000 nm; water n_m = 1.33; sphere n_p = 1.90, diameter 2 um;
  propagation +x, transverse y-z, sphere at the origin; input plane x = -2 um;
  A(rho) = rho / sqrt(rho^2 + eps^2) * flc2hs(Rap - rho, dap), E0 = 1;
  Rap = 2.5 um, dap = 1.0 um (field flat to 1.5 um, zero beyond 3.5 um);
  eps = 1, 50, 100, 200, 300, 400 nm; radial and azimuthal polarization.
Numerics: angular spectrum theta <= 80 deg, n_theta = 64, n_phi = 32.
Observation planes start 5 nm outside the rear surface (x = a + 5 nm) to avoid
evaluating the discontinuous normal field exactly on the interface.

Output: figures_revision/data/eps_<pol>_<eps>nm.npz (transverse y-cuts at
z = 0 for every plane) and eps_metrics.json.
"""

from __future__ import annotations

import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from radial_mie_glmt import SimulationParameters, build_radial_spectrum, intensity, total_field  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

EPS_NM = [1, 50, 100, 200, 300, 400]
POLARIZATIONS = ["azimuthal", "radial"]
SPHERE_RADIUS = 1.0
X_PLANES = np.round(np.concatenate(([SPHERE_RADIUS + 0.005], np.arange(1.05, 2.5001, 0.05))), 4)
Y = np.linspace(0.0, 1.5, 301)  # 5 nm step

BASE = dict(
    wavelength0=1.0,
    sphere_diameter=2.0 * SPHERE_RADIUS,
    sphere_index=1.90 + 0.0j,
    medium_index=1.33,
    profile="regularized_constant",
    aperture_shape="soft_circle",
    aperture_radius=2.5,
    aperture_edge_width=1.0,
    input_plane_x=-2.0,
    theta_max_deg=80.0,
    n_theta=64,
    n_phi=32,
)


def params(pol: str, eps_nm: float, **overrides) -> SimulationParameters:
    kw = {**BASE, "polarization": pol, "core_radius": eps_nm * 1e-3, **overrides}
    return SimulationParameters(**kw)


def dark_core_width(y: np.ndarray, v: np.ndarray) -> tuple[float, float]:
    """Inverted FWHM (manuscript definition) using the nearest ring maximum.

    Returns (full width in nm, contrast I(0)/I(peak)); NaN if no central dip.
    """
    c = v[0]
    d = np.diff(v)
    peaks = np.where((d[:-1] > 0) & (d[1:] <= 0))[0] + 1
    if len(peaks) == 0 or v[peaks[0]] <= 1.001 * c:
        return float("nan"), 1.0
    i = peaks[0]
    half = 0.5 * (c + v[i])
    j = int(np.where(v[: i + 1] >= half)[0][0])
    r = y[j - 1] + (half - v[j - 1]) * (y[j] - y[j - 1]) / (v[j] - v[j - 1])
    return float(2e3 * r), float(c / v[i])


def bright_spot_fwhm(y: np.ndarray, v: np.ndarray) -> float:
    """FWHM (nm) of a central maximum; NaN if the axis is not a maximum."""
    if v[1] > v[0]:
        return float("nan")
    half = 0.5 * v[0]
    below = np.where(v < half)[0]
    if len(below) == 0:
        return float("nan")
    j = int(below[0])
    r = y[j - 1] + (half - v[j - 1]) * (y[j] - y[j - 1]) / (v[j] - v[j - 1])
    return float(2e3 * r)


def job(args: tuple[str, int]) -> tuple[str, int]:
    pol, eps = args
    p = params(pol, eps)
    rays = build_radial_spectrum(p)
    xx = np.broadcast_to(X_PLANES[:, None], (len(X_PLANES), len(Y)))
    yy = np.broadcast_to(Y[None, :], xx.shape)
    e = total_field(xx, yy, np.zeros_like(xx), p, rays)
    np.savez_compressed(
        DATA / f"eps_{pol}_{eps}nm.npz",
        x=X_PLANES,
        y=Y,
        intensity=intensity(e),
        Ex2=np.abs(e[0]) ** 2,
        Et2=np.abs(e[1]) ** 2 + np.abs(e[2]) ** 2,
    )
    return pol, eps


def summarize() -> dict:
    out: dict = {"conditions": {**{k: (str(v) if isinstance(v, complex) else v) for k, v in BASE.items()},
                                "eps_nm": EPS_NM, "x_planes_um": X_PLANES.tolist()}}
    for pol in POLARIZATIONS:
        out[pol] = {}
        for eps in EPS_NM:
            d = np.load(DATA / f"eps_{pol}_{eps}nm.npz")
            rows = []
            for k, x in enumerate(d["x"]):
                v = d["intensity"][k]
                w, c = dark_core_width(d["y"], v)
                rows.append({
                    "x_um": float(x),
                    "dark_core_width_nm": w,
                    "contrast": c,
                    "bright_fwhm_nm": bright_spot_fwhm(d["y"], v),
                    "I_axis": float(v[0]),
                    "I_max": float(v.max()),
                })
            out[pol][str(eps)] = rows
    (DATA / "eps_metrics.json").write_text(json.dumps(out, indent=2))
    return out


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    jobs = [(pol, eps) for pol in POLARIZATIONS for eps in EPS_NM
            if not (DATA / f"eps_{pol}_{eps}nm.npz").exists()]
    with Pool(4) as pool:
        for pol, eps in pool.imap_unordered(job, jobs):
            print(f"{pol} eps={eps} nm done", flush=True)
    summarize()
    print("metrics written", flush=True)


if __name__ == "__main__":
    main()
