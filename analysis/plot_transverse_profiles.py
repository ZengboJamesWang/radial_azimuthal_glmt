#!/usr/bin/env python3
"""Calculate Figure-6-style transverse GLMT profiles at selected x planes."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repo root
from radial_mie_glmt import SimulationParameters, build_radial_spectrum, intensity, total_field


def main() -> None:
    output_dir = Path("results/transverse_profiles")
    output_dir.mkdir(parents=True, exist_ok=True)

    parameters = SimulationParameters(
        aperture_shape="square",
        aperture_radius=2.0,
        input_plane_x=-2.0,
        square_integration_order=64,
        n_theta=32,
        n_phi=48,
    )
    rays = build_radial_spectrum(parameters)
    x_positions = np.array([1.0, 1.9, 2.5])
    transverse = np.linspace(-2.0, 2.0, 401)
    xx = np.broadcast_to(x_positions[:, None], (len(x_positions), len(transverse)))
    tt = np.broadcast_to(transverse[None, :], xx.shape)
    zeros = np.zeros_like(xx)

    # y cut: z=0.  z cut: y=0.  Keep the two calculations independent so
    # symmetry is tested rather than assumed.
    e_y_cut = total_field(xx, tt, zeros, parameters, rays)
    e_z_cut = total_field(xx, zeros, tt, parameters, rays)
    i_y_cut = intensity(e_y_cut, parameters.incident_amplitude)
    i_z_cut = intensity(e_z_cut, parameters.incident_amplitude)

    figure, axes = plt.subplots(2, 3, figsize=(12.6, 7.0), sharex=True, constrained_layout=True)
    metrics: dict[str, dict[str, float]] = {}

    for column, x_position in enumerate(x_positions):
        for row, (values, cut_name, color) in enumerate(
            ((i_y_cut[column], "y", "#1769aa"), (i_z_cut[column], "z", "#c44e52"))
        ):
            axis = axes[row, column]
            axis.plot(transverse, values, color=color, linewidth=1.8)
            axis.axvline(0.0, color="0.6", linewidth=0.7, linestyle="--")
            axis.grid(True, color="0.9", linewidth=0.6)
            axis.set_xlim(transverse[0], transverse[-1])
            axis.set_ylim(bottom=0.0)
            axis.set_title(f"x = {x_position:.1f} µm, {cut_name} cut")
            if row == 1:
                axis.set_xlabel(f"{cut_name} (µm)")
            if column == 0:
                axis.set_ylabel(r"$|E|^2/|E_0|^2$")

        center_index = int(np.argmin(np.abs(transverse)))
        y_values = i_y_cut[column]
        z_values = i_z_cut[column]
        metrics[f"x_{x_position:.1f}_um"] = {
            "y_cut_peak_intensity": float(np.max(y_values)),
            "y_cut_peak_coordinate_um": float(transverse[np.argmax(y_values)]),
            "y_cut_center_intensity": float(y_values[center_index]),
            "z_cut_peak_intensity": float(np.max(z_values)),
            "z_cut_peak_coordinate_um": float(transverse[np.argmax(z_values)]),
            "z_cut_center_intensity": float(z_values[center_index]),
            "yz_relative_l2_difference": float(
                np.linalg.norm(y_values - z_values) / max(np.linalg.norm(y_values), 1e-30)
            ),
        }

        csv_path = output_dir / f"radial_glmt_transverse_profiles_x_{x_position:.1f}um.csv"
        np.savetxt(
            csv_path,
            np.column_stack((transverse, i_y_cut[column], i_z_cut[column])),
            delimiter=",",
            header="transverse_coordinate_um,y_cut_E2_over_E0_squared,z_cut_E2_over_E0_squared",
            comments="",
        )

    figure.suptitle("Square-window radial GLMT transverse near-field profiles", fontsize=16)
    figure_path = output_dir / "radial_glmt_transverse_profiles_3planes.png"
    figure.savefig(figure_path, dpi=220)
    plt.close(figure)

    data_path = output_dir / "radial_glmt_transverse_profiles_3planes.npz"
    np.savez_compressed(
        data_path,
        x_positions_um=x_positions,
        transverse_coordinate_um=transverse,
        y_cut_intensity=i_y_cut,
        z_cut_intensity=i_z_cut,
    )
    metrics_path = output_dir / "radial_glmt_transverse_profiles_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps({"figure": str(figure_path), "data": str(data_path), "metrics": metrics}, indent=2))


if __name__ == "__main__":
    main()
