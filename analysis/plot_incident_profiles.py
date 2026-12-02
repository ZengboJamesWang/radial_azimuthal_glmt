#!/usr/bin/env python3
"""Plot the incident-plane radial amplitude: current regularized-constant case vs Gaussian w0/a values.

The field is evaluated numerically from the angular spectrum on the input plane
x = -2 um (the same field the sphere sees), along the y-axis (z = 0).
Sphere radius a = 1 um.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repo root
from radial_mie_glmt import SimulationParameters, build_radial_spectrum, incident_field

A_SPHERE = 1.0  # sphere radius, um
OUTPUT_DIR = Path("output_incident_profiles")
RATIOS = [0.5, 1.0, 1.5, 2.0, 3.0]  # w0/a for Gaussian cases


def incident_amplitude(p: SimulationParameters, rho: np.ndarray) -> np.ndarray:
    rays = build_radial_spectrum(p)
    e = incident_field(
        np.full_like(rho, p.input_plane_x), rho, np.zeros_like(rho), rays, p.medium_wavenumber
    )
    return np.abs(e[1]) / p.incident_amplitude  # radial component on z=0 is along y


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rho = np.linspace(0.0, 2.5, 251)

    current = SimulationParameters(
        profile="regularized_constant",
        core_radius=0.001,
        aperture_shape="square",
        aperture_radius=2.0,
        input_plane_x=-2.0,
        square_integration_order=64,
        n_theta=32,
        n_phi=48,
    )
    curves = [("current: regularized-constant, 1 nm core, 4x4 µm window",
               incident_amplitude(current, rho), "black")]
    colors = plt.cm.viridis(np.linspace(0.05, 0.9, len(RATIOS)))
    for ratio, color in zip(RATIOS, colors):
        w0 = ratio * A_SPHERE
        p = SimulationParameters(
            profile="radial_gaussian",
            beam_waist=w0,
            input_plane_x=-2.0,
            n_theta=32,
            n_phi=48,
        )
        curves.append((f"Gaussian w0/a = {ratio} (w0 = {w0:g} µm)",
                       incident_amplitude(p, rho), color))

    fig, ax = plt.subplots(1, 2, figsize=(12.5, 5.0), constrained_layout=True)
    for idx, (label, amp, color) in enumerate(curves):
        width = 2.6 if idx == 0 else 1.8
        ax[0].plot(rho, amp, "-", color=color, linewidth=width, label=label)
        ax[1].plot(rho, amp**2, "-", color=color, linewidth=width, label=label)

    for axis in ax:
        axis.axvline(A_SPHERE, color="cyan", linestyle="--", linewidth=1.0)
        axis.text(A_SPHERE + 0.03, axis.get_ylim()[1] * 0.92, "sphere edge", color="teal", fontsize=8)
        axis.set_xlabel("ρ = |y| on input plane (µm)")
        axis.grid(True, color="0.9")
        axis.set_xlim(0, rho[-1])
    ax[0].set_ylabel(r"$|E_t|/E_0$")
    ax[0].set_title("Incident radial amplitude")
    ax[1].set_ylabel(r"$|E_t|^2/E_0^2$")
    ax[1].set_title("Incident intensity (donut / plateau)")
    ax[1].legend(frameon=False, fontsize=8, loc="upper right")

    out = OUTPUT_DIR / "incident_amplitude_compare.png"
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print(out)


if __name__ == "__main__":
    main()
