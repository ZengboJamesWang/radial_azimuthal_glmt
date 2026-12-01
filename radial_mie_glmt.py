#!/usr/bin/env python3
"""Generalized Lorenz-Mie benchmark for a radially polarized beam.

The incident field is a regularized radial mode in a plane normal to the
propagation axis (+x). Both a circular aperture and the square COMSOL input
boundary are supported.

    E_t(rho, x=0) = E0 * sqrt(2e) * (rho/w0) * exp[-(rho/w0)^2] e_rho.

Azimuthal polarization (e_phi instead of e_rho) is selected with
``polarization="azimuthal"``.

It is converted to a divergence-free angular spectrum of plane waves
(p-polarized for radial, s-polarized for azimuthal; both for a square window).  Each plane-wave component is scattered by the sphere using the exact
Lorenz-Mie near-field solution supplied by miepython, then all complex fields
are coherently summed.  This is an angular-spectrum implementation of GLMT for
an arbitrary shaped beam; it is not an incoherent average of plane-wave Mie
intensities.

Coordinates follow the manuscript: light propagates along +x and the
transverse plane is y-z.  Length inputs use micrometres by default, but any
consistent unit works.
"""

from __future__ import annotations

import argparse
import json
import warnings
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import miepython
import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.special import j1


@dataclass(frozen=True)
class SimulationParameters:
    wavelength0: float = 1.0
    sphere_diameter: float = 2.0
    sphere_index: complex = 1.90 + 0.0j
    medium_index: float = 1.33
    beam_waist: float = 1.0
    profile: str = "regularized_constant"
    polarization: str = "radial"
    core_radius: float = 0.001
    aperture_radius: float = 2.0
    aperture_shape: str = "square"
    aperture_edge_width: float = 0.2
    square_integration_order: int = 48
    input_plane_x: float = -2.0
    theta_max_deg: float = 80.0
    n_theta: int = 24
    n_phi: int = 24
    incident_amplitude: float = 1.0

    @property
    def sphere_radius(self) -> float:
        return self.sphere_diameter / 2.0

    @property
    def medium_wavelength(self) -> float:
        return self.wavelength0 / self.medium_index

    @property
    def medium_wavenumber(self) -> float:
        return 2.0 * np.pi * self.medium_index / self.wavelength0


@dataclass(frozen=True)
class PlaneWave:
    k_hat: np.ndarray
    p_hat: np.ndarray
    s_hat: np.ndarray
    weight: complex


def _validate_parameters(p: SimulationParameters) -> None:
    if p.wavelength0 <= 0 or p.sphere_diameter <= 0 or p.beam_waist <= 0:
        raise ValueError("Wavelength, sphere diameter, and beam waist must be positive.")
    if p.medium_index <= 0:
        raise ValueError("The surrounding-medium index must be positive.")
    if p.profile not in {"radial_gaussian", "regularized_constant"}:
        raise ValueError("Unknown radial-beam profile.")
    if p.polarization not in {"radial", "azimuthal"}:
        raise ValueError("The polarization must be 'radial' or 'azimuthal'.")
    if p.core_radius <= 0 or p.aperture_radius <= 0:
        raise ValueError("The core and aperture radii must be positive.")
    if p.aperture_shape not in {"circle", "square", "soft_circle"}:
        raise ValueError("The aperture shape must be 'circle', 'square' or 'soft_circle'.")
    if p.aperture_shape == "soft_circle" and not 0 < p.aperture_edge_width < p.aperture_radius:
        raise ValueError("aperture_edge_width must lie between 0 and aperture_radius.")
    if p.square_integration_order < 8:
        raise ValueError("Use square_integration_order >= 8.")
    if p.profile == "regularized_constant" and p.core_radius < p.medium_wavelength / 20.0:
        warnings.warn(
            "The regularization core is deeply subwavelength. Its sharp central "
            "transition cannot be reproduced exactly by a propagating-wave GLMT spectrum.",
            RuntimeWarning,
            stacklevel=2,
        )
    if not 0 < p.theta_max_deg < 89.5:
        raise ValueError("theta_max_deg must lie between 0 and 89.5 degrees.")
    if p.n_theta < 2 or p.n_phi < 8:
        raise ValueError("Use at least n_theta=2 and n_phi=8.")


def radial_gaussian_amplitude(rho: np.ndarray, waist: float) -> np.ndarray:
    """Unit-peak transverse amplitude A(rho), regular at rho=0."""
    u = np.asarray(rho, dtype=float) / waist
    return np.sqrt(2.0 * np.e) * u * np.exp(-(u**2))


def regularized_constant_amplitude(rho: np.ndarray, core_radius: float) -> np.ndarray:
    """COMSOL profile rho/sqrt(rho^2+epsRP^2), excluding E0."""
    rho = np.asarray(rho, dtype=float)
    return rho / np.sqrt(rho * rho + core_radius * core_radius)


def flc2hs(x: np.ndarray, scale: float) -> np.ndarray:
    """COMSOL flc2hs: smoothed Heaviside step with continuous second derivative.

    Equals 0 for x <= -scale, 1 for x >= scale, and the quintic
    0.5 + 15/16 t - 5/8 t^3 + 3/16 t^5 (t = x/scale) in between.
    """
    t = np.clip(np.asarray(x, dtype=float) / scale, -1.0, 1.0)
    return 0.5 + t * (15.0 / 16.0 - t * t * (5.0 / 8.0 - 3.0 / 16.0 * t * t))


def transverse_amplitude(rho: np.ndarray, p: SimulationParameters) -> np.ndarray:
    """Return A(rho)/E0 for the selected radial profile.

    With aperture_shape="soft_circle" the regularized-constant profile is
    multiplied by the COMSOL mask flc2hs(Rap - rho, dap).
    """
    if p.profile == "radial_gaussian":
        return radial_gaussian_amplitude(rho, p.beam_waist)
    amplitude = regularized_constant_amplitude(rho, p.core_radius)
    if p.aperture_shape == "soft_circle":
        amplitude = amplitude * flc2hs(p.aperture_radius - np.asarray(rho), p.aperture_edge_width)
    return amplitude


def _hankel_spectrum(q: float, p: SimulationParameters) -> float:
    """Order-one Hankel transform of the selected radial amplitude."""
    if p.profile == "radial_gaussian":
        return float(q * p.beam_waist**3 * np.exp(-((q * p.beam_waist) ** 2) / 4.0))

    # A constant-amplitude field requires a finite aperture: either a hard
    # circle (radius Rap) or the smooth COMSOL mask, which vanishes for
    # rho >= Rap + dap.
    upper = p.aperture_radius + (p.aperture_edge_width if p.aperture_shape == "soft_circle" else 0.0)
    nodes, weights = leggauss(400)
    rho = 0.5 * upper * (nodes + 1.0)
    drho = 0.5 * upper * weights
    amplitude = transverse_amplitude(rho, p)
    return float(np.sum(drho * rho * amplitude * j1(q * rho)))


def polarization_component(p: SimulationParameters) -> int:
    """Cartesian index of the nonzero field component on the +y axis (z = 0).

    On the +y axis e_rho = +y_hat (index 1) and e_phi = +z_hat (index 2).
    """
    return 1 if p.polarization == "radial" else 2


def _square_aperture_samples(p: SimulationParameters) -> tuple[np.ndarray, ...]:
    """Gauss samples of the prescribed field on the square input boundary.

    Radial: (y, z)/sqrt(rho^2+eps^2).  Azimuthal: (-z, y)/sqrt(rho^2+eps^2).
    """
    nodes, weights = leggauss(p.square_integration_order)
    coordinate = p.aperture_radius * nodes
    one_dimensional_weights = p.aperture_radius * weights
    y, z = np.meshgrid(coordinate, coordinate, indexing="ij")
    wy, wz = np.meshgrid(one_dimensional_weights, one_dimensional_weights, indexing="ij")
    rho = np.sqrt(y * y + z * z)
    denominator = np.sqrt(rho * rho + p.core_radius * p.core_radius)
    if p.polarization == "azimuthal":
        return y, z, -z / denominator, y / denominator, wy * wz
    return y, z, y / denominator, z / denominator, wy * wz


def _raw_spectrum(p: SimulationParameters) -> list[PlaneWave]:
    """Discretize the propagating angular spectrum before normalization."""
    nodes, weights = leggauss(p.n_theta)
    theta_max = np.deg2rad(p.theta_max_deg)
    theta_values = 0.5 * theta_max * (nodes + 1.0)
    theta_weights = 0.5 * theta_max * weights
    phi_values = 2.0 * np.pi * np.arange(p.n_phi) / p.n_phi
    dphi = 2.0 * np.pi / p.n_phi
    k = p.medium_wavenumber
    rays: list[PlaneWave] = []
    square_samples = (
        _square_aperture_samples(p)
        if p.profile == "regularized_constant" and p.aperture_shape == "square"
        else None
    )

    for theta, dtheta in zip(theta_values, theta_weights):
        st, ct = np.sin(theta), np.cos(theta)
        q = k * st
        transverse_spectrum = None if square_samples is not None else _hankel_spectrum(q, p)
        # Shift every component so the requested field is formed at the input
        # boundary and then propagates toward the sphere at x=0.
        launch_phase = np.exp(-1j * k * ct * p.input_plane_x)
        spectral_area_weight = k**2 * st * ct * dtheta * dphi

        for phi in phi_values:
            cp, sp = np.cos(phi), np.sin(phi)
            k_hat = np.array([ct, st * cp, st * sp])
            p_hat = np.array([-st, ct * cp, ct * sp])
            s_hat = np.array([0.0, -sp, cp])
            if square_samples is None:
                # Axisymmetric radial fields have only p-polarized spectral
                # components; azimuthal fields have only s-polarized ones.
                # Both share the transform -i*H1(q) along e_rho_q or e_phi_q.
                # The p transverse projection is ct (divided out below); the
                # s polarization is purely transverse.  -i fixes the phase.
                scalar_weight = (
                    -1j
                    * transverse_spectrum
                    * k**2
                    * st
                    * dtheta
                    * dphi
                    * launch_phase
                )
                if p.polarization == "azimuthal":
                    rays.append(PlaneWave(k_hat, s_hat, -p_hat, scalar_weight * ct))
                else:
                    rays.append(PlaneWave(k_hat, p_hat, s_hat, scalar_weight))
                continue

            y, z, field_y, field_z, spatial_weights = square_samples
            fourier_phase = np.exp(-1j * q * (cp * y + sp * z))
            spectrum_y = np.sum(spatial_weights * field_y * fourier_phase)
            spectrum_z = np.sum(spatial_weights * field_z * fourier_phase)
            # Decompose the square-boundary transform into the two physical
            # polarizations so that their transverse parts reproduce it
            # exactly: p_hat has transverse projection ct along e_rho_q, so
            # its amplitude is the e_rho_q spectral component divided by ct;
            # s_hat is purely transverse along e_phi_q.
            coefficient_p = (cp * spectrum_y + sp * spectrum_z) / ct
            coefficient_s = -sp * spectrum_y + cp * spectrum_z
            common_weight = spectral_area_weight * launch_phase / (2.0 * np.pi) ** 2
            largest = max(abs(coefficient_p), abs(coefficient_s), 1e-300)
            if abs(coefficient_p) > 1e-13 * largest:
                rays.append(PlaneWave(k_hat, p_hat, s_hat, common_weight * coefficient_p))
            if abs(coefficient_s) > 1e-13 * largest:
                # (s_hat, -p_hat, k_hat) is right-handed and represents the
                # orthogonal polarization using the same Mie rotation path.
                rays.append(PlaneWave(k_hat, s_hat, -p_hat, common_weight * coefficient_s))
    return rays


def incident_field(
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    rays: Iterable[PlaneWave],
    medium_wavenumber: float,
) -> np.ndarray:
    """Evaluate the incident angular spectrum, returning shape (3, ...)."""
    x, y, z = np.broadcast_arrays(x, y, z)
    out = np.zeros((3,) + x.shape, dtype=complex)
    for ray in rays:
        phase = np.exp(
            1j
            * medium_wavenumber
            * (ray.k_hat[0] * x + ray.k_hat[1] * y + ray.k_hat[2] * z)
        )
        out += ray.weight * ray.p_hat.reshape((3,) + (1,) * x.ndim) * phase
    return out


def build_radial_spectrum(p: SimulationParameters) -> list[PlaneWave]:
    """Return quadrature rays normalized to peak transverse amplitude E0."""
    _validate_parameters(p)
    rays = _raw_spectrum(p)
    if p.profile == "radial_gaussian":
        sample_rho = np.linspace(0.05 * p.beam_waist, 2.0 * p.beam_waist, 48)
    else:
        sample_rho = np.linspace(
            max(0.05 * p.aperture_radius, 2.0 * p.core_radius),
            0.8 * p.aperture_radius,
            64,
        )
    numerical = incident_field(
        np.full_like(sample_rho, p.input_plane_x),
        sample_rho,
        np.zeros_like(sample_rho),
        rays,
        p.medium_wavenumber,
    )[polarization_component(p)]
    target = transverse_amplitude(sample_rho, p) * p.incident_amplitude
    denominator = np.vdot(numerical, numerical)
    if abs(denominator) < 1e-14:
        raise RuntimeError("Angular-spectrum normalization failed: reference field is zero.")
    scale = np.vdot(numerical, target) / denominator
    return [PlaneWave(r.k_hat, r.p_hat, r.s_hat, r.weight * scale) for r in rays]


def _spherical_to_cartesian_field(
    e_r: np.ndarray,
    e_theta: np.ndarray,
    e_phi: np.ndarray,
    theta: np.ndarray,
    phi: np.ndarray,
) -> np.ndarray:
    st, ct = np.sin(theta), np.cos(theta)
    sp, cp = np.sin(phi), np.cos(phi)
    return np.array(
        [
            e_r * st * cp + e_theta * ct * cp - e_phi * sp,
            e_r * st * sp + e_theta * ct * sp + e_phi * cp,
            e_r * ct - e_theta * st,
        ]
    )


def _cartesian_to_spherical(x: np.ndarray, y: np.ndarray, z: np.ndarray):
    r = np.sqrt(x * x + y * y + z * z)
    theta = np.arctan2(np.sqrt(x * x + y * y), z)
    phi = np.arctan2(y, x)
    return r, theta, phi


def total_field(
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    p: SimulationParameters,
    rays: list[PlaneWave] | None = None,
) -> np.ndarray:
    """Compute the coherent incident-plus-scattered/internal electric field.

    The sphere is centered at the origin.  Outside it, miepython returns the
    incident plane wave plus its scattered field.  Inside it, miepython returns
    the corresponding internal field.  Linearity permits coherent summation of
    the rotated solutions.
    """
    _validate_parameters(p)
    if rays is None:
        rays = build_radial_spectrum(p)
    x, y, z = np.broadcast_arrays(np.asarray(x), np.asarray(y), np.asarray(z))
    out = np.zeros((3,) + x.shape, dtype=complex)
    relative_index = p.sphere_index / p.medium_index
    size_parameter = np.pi * p.sphere_diameter * p.medium_index / p.wavelength0
    abcd = miepython.coefficients(relative_index, size_parameter, internal=True)

    for ray in rays:
        # Columns of R are the local x, y, z axes expressed globally.  The
        # standard miepython wave propagates along local +z and is polarized
        # along local +x.
        rotation = np.column_stack((ray.p_hat, ray.s_hat, ray.k_hat))
        local_x = rotation[0, 0] * x + rotation[1, 0] * y + rotation[2, 0] * z
        local_y = rotation[0, 1] * x + rotation[1, 1] * y + rotation[2, 1] * z
        local_z = rotation[0, 2] * x + rotation[1, 2] * y + rotation[2, 2] * z
        r, theta, phi = _cartesian_to_spherical(local_x, local_y, local_z)

        e_spherical = miepython.field.e_near(
            p.wavelength0,
            p.sphere_diameter,
            p.sphere_index,
            p.medium_index,
            r,
            theta,
            phi,
            include_incident=True,
            abcd=abcd,
        )
        e_local = _spherical_to_cartesian_field(
            e_spherical[0], e_spherical[1], e_spherical[2], theta, phi
        )
        e_global = np.einsum("ij,j...->i...", rotation, e_local)
        out += ray.weight * e_global
    return out


def intensity(e_field: np.ndarray, incident_amplitude: float = 1.0) -> np.ndarray:
    """Return |E|^2/|E0|^2."""
    return np.sum(np.abs(e_field) ** 2, axis=0) / abs(incident_amplitude) ** 2


def rotational_symmetry_error(
    p: SimulationParameters,
    x_position: float,
    rho: float,
    samples: int = 24,
    rays: list[PlaneWave] | None = None,
) -> dict[str, float]:
    """Measure azimuthal variation of intensity on a transverse circle."""
    angles = np.linspace(0.0, 2.0 * np.pi, samples, endpoint=False)
    x = np.full(samples, x_position)
    y = rho * np.cos(angles)
    z = rho * np.sin(angles)
    values = intensity(total_field(x, y, z, p, rays), p.incident_amplitude)
    mean = float(np.mean(values))
    return {
        "mean_intensity": mean,
        "max_relative_deviation": float(np.max(np.abs(values - mean)) / max(mean, 1e-30)),
        "coefficient_of_variation": float(np.std(values) / max(mean, 1e-30)),
    }


def verify_solution(p: SimulationParameters) -> dict:
    """Run incident-profile, symmetry, and angular-quadrature checks."""
    rays = build_radial_spectrum(p)
    rho_max = 2.0 * p.beam_waist if p.profile == "radial_gaussian" else 0.8 * p.aperture_radius
    rho = np.linspace(0.0, rho_max, 121)
    e_inc = incident_field(
        np.full_like(rho, p.input_plane_x), rho, np.zeros_like(rho), rays, p.medium_wavenumber
    )
    numerical = np.abs(e_inc[polarization_component(p)]) / p.incident_amplitude
    target = transverse_amplitude(rho, p)
    profile_l2 = float(np.linalg.norm(numerical - target) / np.linalg.norm(target))

    symmetry = rotational_symmetry_error(
        p,
        x_position=p.sphere_radius + 0.25 * p.medium_wavelength,
        rho=0.5 * p.medium_wavelength,
        rays=rays,
    )

    sample_x = np.array(
        [
            p.sphere_radius + 0.05 * p.medium_wavelength,
            p.sphere_radius + 0.5 * p.medium_wavelength,
            p.sphere_radius + p.medium_wavelength,
        ]
    )
    sample_y = np.array([0.0, 0.35 * p.medium_wavelength, 0.7 * p.medium_wavelength])
    sample_z = np.zeros_like(sample_x)
    base = total_field(sample_x, sample_y, sample_z, p, rays)
    refined_parameters = SimulationParameters(
        **{
            **asdict(p),
            "n_theta": p.n_theta + 2,
            "n_phi": p.n_phi * 2,
        }
    )
    refined = total_field(sample_x, sample_y, sample_z, refined_parameters)
    convergence = float(np.linalg.norm(refined - base) / max(np.linalg.norm(refined), 1e-30))

    return {
        "incident_profile_relative_l2_error": profile_l2,
        "rotational_symmetry": symmetry,
        "angular_quadrature_relative_field_change": convergence,
        "base_quadrature": {"n_theta": p.n_theta, "n_phi": p.n_phi},
        "refined_quadrature": {
            "n_theta": refined_parameters.n_theta,
            "n_phi": refined_parameters.n_phi,
        },
    }


def simulate_cross_section(
    p: SimulationParameters,
    output_dir: Path,
    nx: int = 181,
    nr: int = 181,
) -> dict:
    """Compute and save an x-y meridional map and representative profiles."""
    output_dir.mkdir(parents=True, exist_ok=True)
    a = p.sphere_radius
    x = np.linspace(-a - 0.75 * p.medium_wavelength, a + 3.0 * p.medium_wavelength, nx)
    y = np.linspace(-1.8 * max(a, p.beam_waist), 1.8 * max(a, p.beam_waist), nr)
    xx, yy = np.meshgrid(x, y, indexing="xy")
    zz = np.zeros_like(xx)
    rays = build_radial_spectrum(p)
    e_total = total_field(xx, yy, zz, p, rays)
    i_total = intensity(e_total, p.incident_amplitude)

    prefix = f"{p.polarization}_glmt"
    data_path = output_dir / f"{prefix}_nearfield_E2_2D.npz"
    np.savez_compressed(
        data_path,
        x=x,
        y=y,
        intensity=i_total,
        Ex=e_total[0],
        Ey=e_total[1],
        Ez=e_total[2],
    )

    fig, ax = plt.subplots(figsize=(8.0, 5.2), constrained_layout=True)
    positive = i_total[i_total > 0]
    # Show the full computed range, including the near-axis peak, rather than
    # clipping the top 0.5% of field values in the 2D map.
    vmax = float(np.max(positive)) if positive.size else 1.0
    mesh = ax.imshow(
        i_total,
        origin="lower",
        extent=[x[0], x[-1], y[0], y[-1]],
        interpolation="bilinear",
        cmap="magma",
        vmin=0.0,
        vmax=vmax,
        aspect="equal",
    )
    sphere = plt.Circle((0.0, 0.0), a, facecolor="none", edgecolor="cyan", linewidth=1.1)
    ax.add_patch(sphere)
    ax.axvline(a, color="white", linewidth=0.7, linestyle="--", alpha=0.75)
    ax.set_aspect("equal")
    ax.set_xlabel("x (propagation direction)")
    ax.set_ylabel("y (transverse coordinate)")
    ax.set_title(f"{p.polarization.capitalize()}ly polarized illumination: GLMT near-field intensity")
    cbar = fig.colorbar(mesh, ax=ax)
    cbar.set_label(r"$|E|^2/|E_0|^2$")
    figure_path = output_dir / f"{prefix}_nearfield_E2_2D.png"
    fig.savefig(figure_path, dpi=220)
    plt.close(fig)

    x_profile = np.linspace(x[0], x[-1], 501)
    axial_intensity = intensity(
        total_field(x_profile, np.zeros_like(x_profile), np.zeros_like(x_profile), p, rays),
        p.incident_amplitude,
    )
    profile_path = output_dir / f"{prefix}_axis_E2_1D.csv"
    np.savetxt(
        profile_path,
        np.column_stack((x_profile, axial_intensity)),
        delimiter=",",
        header="x,intensity_over_E0_squared",
        comments="",
    )

    profile_figure, profile_axis = plt.subplots(figsize=(7.2, 4.5), constrained_layout=True)
    profile_axis.plot(x_profile, axial_intensity, color="#1769aa", linewidth=1.8)
    profile_axis.axvspan(-a, a, color="0.85", alpha=0.8, label="sphere")
    profile_axis.axvline(a, color="0.25", linewidth=0.8, linestyle="--")
    profile_axis.set_xlabel("x (propagation direction)")
    profile_axis.set_ylabel(r"$|E|^2/|E_0|^2$")
    profile_axis.set_title("On-axis GLMT near-field intensity")
    profile_axis.set_xlim(x_profile[0], x_profile[-1])
    profile_axis.set_ylim(bottom=0.0)
    profile_axis.grid(True, color="0.88", linewidth=0.7)
    profile_axis.legend(frameon=False)
    profile_figure_path = output_dir / f"{prefix}_axis_E2_1D.png"
    profile_figure.savefig(profile_figure_path, dpi=220)
    plt.close(profile_figure)

    verification = verify_solution(p)
    unit_vector = "e_rho" if p.polarization == "radial" else "e_phi"
    report = {
        "method": "coherent angular-spectrum generalized Lorenz-Mie theory",
        "coordinate_system": "sphere at origin; propagation +x; transverse plane y-z",
        "incident_profile": (
            f"sqrt(2e)*(rho/w0)*exp[-(rho/w0)^2] {unit_vector} at x=0"
            if p.profile == "radial_gaussian"
            else (
                f"rho/sqrt(rho^2+epsRP^2) {unit_vector}, truncated by a "
                f"{p.aperture_shape} aperture"
            )
        ),
        "parameters": {
            **asdict(p),
            "sphere_index": str(p.sphere_index),
            "medium_wavelength": p.medium_wavelength,
            "size_parameter": 2.0 * np.pi * p.medium_index * a / p.wavelength0,
        },
        "comsol_java_match": {
            "matched": [
                "vacuum wavelength",
                "sphere diameter",
                "sphere refractive index",
                "medium refractive index",
                "epsRP regularization",
                "transverse half-width",
                "input-boundary axial position",
                "propagation direction",
            ],
            "aperture_match": (
                "square COMSOL transverse boundary"
                if p.aperture_shape == "square"
                else "axisymmetric circular approximation to the square COMSOL boundary"
            ),
            "maxwell_note": "the transverse COMSOL prescription is projected onto divergence-free propagating waves",
        },
        "verification": verification,
        "outputs": {
            "cross_section_data": str(data_path),
            "cross_section_figure": str(figure_path),
            "axial_profile": str(profile_path),
            "axial_profile_figure": str(profile_figure_path),
        },
    }
    report_path = output_dir / (
        "verification_report.json"
        if p.polarization == "radial"
        else f"verification_report_{p.polarization}.json"
    )
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def _complex_index(value: str) -> complex:
    try:
        return complex(value.replace("i", "j"))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid complex refractive index: {value}") from exc


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("output_comsol_radial"))
    parser.add_argument("--wavelength", type=float, default=1.0, help="Vacuum wavelength")
    parser.add_argument("--diameter", type=float, default=2.0, help="Sphere diameter")
    parser.add_argument("--sphere-index", type=_complex_index, default=1.90 + 0j)
    parser.add_argument("--medium-index", type=float, default=1.33)
    parser.add_argument("--waist", type=float, default=1.0, help="Radial-Gaussian waist w0")
    parser.add_argument(
        "--profile",
        choices=["radial_gaussian", "regularized_constant"],
        default="regularized_constant",
    )
    parser.add_argument(
        "--polarization",
        choices=["radial", "azimuthal"],
        default="radial",
        help="Transverse field along e_rho (radial) or e_phi (azimuthal)",
    )
    parser.add_argument("--core-radius", type=float, default=0.001, help="COMSOL epsRP")
    parser.add_argument(
        "--aperture-radius",
        type=float,
        default=2.0,
        help="Circle radius or square half-width of the finite input aperture",
    )
    parser.add_argument("--aperture-shape", choices=["circle", "square", "soft_circle"], default="square")
    parser.add_argument(
        "--aperture-edge-width",
        type=float,
        default=0.2,
        help="Edge width dap of the soft_circle mask flc2hs(Rap-rho, dap)",
    )
    parser.add_argument("--square-integration-order", type=int, default=48)
    parser.add_argument(
        "--input-plane-x",
        type=float,
        default=-2.0,
        help="Axial position where the finite-aperture field is prescribed",
    )
    parser.add_argument("--theta-max", type=float, default=80.0, help="Maximum spectrum angle in degrees")
    parser.add_argument("--n-theta", type=int, default=24)
    parser.add_argument("--n-phi", type=int, default=24)
    parser.add_argument("--nx", type=int, default=101)
    parser.add_argument("--nr", type=int, default=101)
    parser.add_argument("--verify-only", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    params = SimulationParameters(
        wavelength0=args.wavelength,
        sphere_diameter=args.diameter,
        sphere_index=args.sphere_index,
        medium_index=args.medium_index,
        beam_waist=args.waist,
        profile=args.profile,
        polarization=args.polarization,
        core_radius=args.core_radius,
        aperture_radius=args.aperture_radius,
        aperture_shape=args.aperture_shape,
        aperture_edge_width=args.aperture_edge_width,
        square_integration_order=args.square_integration_order,
        input_plane_x=args.input_plane_x,
        theta_max_deg=args.theta_max,
        n_theta=args.n_theta,
        n_phi=args.n_phi,
    )
    if args.verify_only:
        print(json.dumps(verify_solution(params), indent=2))
        return
    report = simulate_cross_section(params, args.output_dir, args.nx, args.nr)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
