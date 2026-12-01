#!/usr/bin/env python3
"""GLMT |E|^2/|E0|^2 map on the same x-y domain as the COMSOL slice.

Conditions match compare_comsol_rad2um.py (azimuthal, square 4x4 um window,
n_p = 1.90, n_m = 1.33, epsRP = 0.2 um, square order 64, n_theta = n_phi = 48).
Domain: x in [-2, 4] um (input plane at -2 um, sphere centred at 0),
y in [-2, 2] um, z = 0.

Usage: .venv/bin/python figures_revision/fig_comsol_domain_map.py [--nx 601 --ny 401] [--out DIR]
"""
from __future__ import annotations

import argparse
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from radial_mie_glmt import SimulationParameters, build_radial_spectrum, intensity, total_field  # noqa: E402


_G = {}


def _init(params, rays):
    _G["p"] = params
    _G["rays"] = rays


def _work(job):
    xj, yj, zj = job
    return total_field(xj, yj, zj, _G["p"], _G["rays"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nx", type=int, default=241)
    ap.add_argument("--ny", type=int, default=161)
    ap.add_argument("--x0", type=float, default=-2.0)
    ap.add_argument("--x1", type=float, default=4.0)
    ap.add_argument("--y-half", type=float, default=2.0)
    ap.add_argument("--polarization", choices=["radial", "azimuthal"], default="azimuthal")
    ap.add_argument("--out", type=Path, default=ROOT / "output_comsol_domain_map")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=None, help="Use only first N rays (timing tests)")
    args = ap.parse_args()

    params = SimulationParameters(
        wavelength0=1.0,
        sphere_diameter=2.0,
        sphere_index=1.90 + 0.0j,
        medium_index=1.33,
        polarization=args.polarization,
        profile="regularized_constant",
        core_radius=0.2,
        aperture_radius=2.0,
        aperture_shape="square",
        square_integration_order=64,
        input_plane_x=-2.0,
        theta_max_deg=80.0,
        n_theta=48,
        n_phi=48,
    )
    rays = build_radial_spectrum(params)
    if args.limit:
        rays = rays[: args.limit]
    print(f"rays: {len(rays)}", flush=True)

    x = np.linspace(args.x0, args.x1, args.nx)
    y = np.linspace(-args.y_half, args.y_half, args.ny)
    xx, yy = np.meshgrid(x, y, indexing="xy")
    zz = np.zeros_like(xx)

    t0 = time.time()
    xf, yf, zf = xx.ravel(), yy.ravel(), zz.ravel()
    chunks = np.array_split(np.arange(xf.size), max(1, args.workers * 8))
    jobs = [(xf[c], yf[c], zf[c]) for c in chunks]
    with Pool(args.workers, initializer=_init, initargs=(params, rays)) as pool:
        parts = pool.map(_work, jobs)
    e = np.concatenate(parts, axis=1)
    i_map = intensity(e, params.incident_amplitude).reshape(xx.shape)
    print(f"computed {xx.size} points in {time.time() - t0:.1f} s", flush=True)

    args.out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.out / "glmt_map.npz", x=x, y=y, intensity=i_map)

    fig, ax = plt.subplots(figsize=(9, 4.2), constrained_layout=True)
    im = ax.pcolormesh(x, y, i_map, shading="auto", cmap="jet", vmin=0)
    cb = fig.colorbar(im, ax=ax)
    cb.set_label(r"$|E|^2/|E_0|^2$")
    th = np.linspace(0, 2 * np.pi, 400)
    ax.plot(params.sphere_radius * np.cos(th), params.sphere_radius * np.sin(th), "k", lw=0.9)
    ax.set_xlabel("x (µm), propagation")
    ax.set_ylabel("y (µm), z = 0")
    ax.set_aspect("equal")
    ax.set_title(f"GLMT, azimuthal, square 4 µm window, n_p = 1.90, ε = 0.2 µm")
    fig.savefig(args.out / "glmt_domain_map.png", dpi=200)
    print(args.out / "glmt_domain_map.png")


if __name__ == "__main__":
    main()
