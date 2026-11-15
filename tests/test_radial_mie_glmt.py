import numpy as np

from radial_mie_glmt import (
    SimulationParameters,
    build_radial_spectrum,
    incident_field,
    radial_gaussian_amplitude,
    regularized_constant_amplitude,
    rotational_symmetry_error,
)


def test_incident_profile_matches_regularized_radial_gaussian():
    p = SimulationParameters(
        profile="radial_gaussian", n_theta=10, n_phi=32, theta_max_deg=65.0
    )
    rays = build_radial_spectrum(p)
    rho = np.linspace(0.0, 1.8 * p.beam_waist, 80)
    e = incident_field(
        np.full_like(rho, p.input_plane_x),
        rho,
        np.zeros_like(rho),
        rays,
        p.medium_wavenumber,
    )
    actual = np.abs(e[1]) / p.incident_amplitude
    expected = radial_gaussian_amplitude(rho, p.beam_waist)
    relative_l2 = np.linalg.norm(actual - expected) / np.linalg.norm(expected)
    assert relative_l2 < 0.03
    assert abs(e[1, 0]) < 1e-12
    assert np.max(np.abs(e[2])) < 1e-12


def test_axisymmetric_total_intensity():
    p = SimulationParameters(
        profile="radial_gaussian", n_theta=5, n_phi=24, theta_max_deg=55.0
    )
    result = rotational_symmetry_error(
        p,
        x_position=p.sphere_radius + 0.3 * p.medium_wavelength,
        rho=0.45 * p.medium_wavelength,
        samples=12,
    )
    assert result["max_relative_deviation"] < 2e-3


def test_comsol_regularized_constant_profile():
    rho = np.array([0.0, 0.02, 0.2, 2.0])
    amplitude = regularized_constant_amplitude(rho, core_radius=0.02)
    assert amplitude[0] == 0.0
    assert np.isclose(amplitude[1], 1.0 / np.sqrt(2.0))
    assert amplitude[-1] > 0.9999
