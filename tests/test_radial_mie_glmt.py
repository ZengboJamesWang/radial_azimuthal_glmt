import numpy as np

from radial_mie_glmt import (
    SimulationParameters,
    build_radial_spectrum,
    incident_field,
    radial_gaussian_amplitude,
    regularized_constant_amplitude,
    rotational_symmetry_error,
    total_field,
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


def test_azimuthal_incident_profile_matches_gaussian():
    p = SimulationParameters(
        profile="radial_gaussian",
        polarization="azimuthal",
        n_theta=10,
        n_phi=32,
        theta_max_deg=65.0,
    )
    rays = build_radial_spectrum(p)
    rho = np.linspace(0.0, 1.8 * p.beam_waist, 80)
    e = incident_field(
        np.full_like(rho, p.input_plane_x), rho, np.zeros_like(rho), rays, p.medium_wavenumber
    )
    # On the +y axis e_phi = +z_hat: the field is purely z-directed and transverse.
    actual = np.abs(e[2]) / p.incident_amplitude
    expected = radial_gaussian_amplitude(rho, p.beam_waist)
    assert np.linalg.norm(actual - expected) / np.linalg.norm(expected) < 0.03
    assert np.max(np.abs(e[0])) < 1e-12
    assert np.max(np.abs(e[1])) < 1e-12


def test_azimuthal_total_field_vanishes_on_axis_and_is_symmetric():
    p = SimulationParameters(
        profile="radial_gaussian",
        polarization="azimuthal",
        n_theta=5,
        n_phi=24,
        theta_max_deg=55.0,
    )
    rays = build_radial_spectrum(p)
    x_axis = np.array([-0.5, 0.0, p.sphere_radius + 0.2, p.sphere_radius + 1.0])
    on_axis = total_field(x_axis, np.zeros_like(x_axis), np.zeros_like(x_axis), p, rays)
    off_axis = total_field(
        np.array([p.sphere_radius + 0.3]), np.array([0.4]), np.array([0.0]), p, rays
    )
    assert np.max(np.abs(on_axis)) < 1e-8 * np.max(np.abs(off_axis))
    result = rotational_symmetry_error(
        p,
        x_position=p.sphere_radius + 0.3 * p.medium_wavelength,
        rho=0.45 * p.medium_wavelength,
        samples=12,
        rays=rays,
    )
    assert result["max_relative_deviation"] < 2e-3


def test_square_window_reproduces_transverse_field_for_both_polarizations():
    for polarization, component in (("radial", 1), ("azimuthal", 2)):
        p = SimulationParameters(
            polarization=polarization,
            core_radius=0.2,
            aperture_shape="square",
            aperture_radius=2.0,
            square_integration_order=48,
            n_theta=24,
            n_phi=32,
        )
        rays = build_radial_spectrum(p)
        rho = np.linspace(0.0, 1.6, 81)
        e = incident_field(
            np.full_like(rho, p.input_plane_x), rho, np.zeros_like(rho), rays, p.medium_wavenumber
        )
        actual = np.abs(e[component])
        expected = regularized_constant_amplitude(rho, p.core_radius)
        assert np.linalg.norm(actual - expected) / np.linalg.norm(expected) < 0.08


def test_soft_circle_mask_profile_for_both_polarizations():
    from radial_mie_glmt import flc2hs, transverse_amplitude

    assert flc2hs(np.array([-1.0]), 0.2)[0] == 0.0
    assert flc2hs(np.array([1.0]), 0.2)[0] == 1.0
    assert np.isclose(flc2hs(np.array([0.0]), 0.2)[0], 0.5)
    for polarization, component in (("radial", 1), ("azimuthal", 2)):
        p = SimulationParameters(
            polarization=polarization,
            core_radius=0.2,
            aperture_shape="soft_circle",
            aperture_radius=1.5,
            aperture_edge_width=0.2,
            n_theta=32,
            n_phi=24,
        )
        rays = build_radial_spectrum(p)
        rho = np.linspace(0.0, 1.9, 96)
        e = incident_field(
            np.full_like(rho, p.input_plane_x), rho, np.zeros_like(rho), rays, p.medium_wavenumber
        )
        expected = transverse_amplitude(rho, p)
        actual = np.abs(e[component])
        # The 0.2 um core and mask edge contain evanescent spatial frequencies
        # that no propagating spectrum carries; ~10% is the converged limit
        # (unchanged for theta_max 80-89 deg and n_theta 32-64).
        assert np.linalg.norm(actual - expected) / np.linalg.norm(expected) < 0.12
        # Outside the mask the field is (nearly) zero.
        assert np.max(actual[rho > 1.8]) < 0.08
