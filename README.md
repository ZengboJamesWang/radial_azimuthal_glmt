# radial_azimuthal_glmt

Generalised Lorenz–Mie theory (GLMT) benchmark for radially and azimuthally
polarised light scattered by a dielectric sphere, with a finite square input
window, together with the COMSOL Multiphysics 6.1 models used for the
comparison.

This repository accompanies the manuscript *LLM-Assisted Modelling and
Simulation of Polarisation-Dependent Light Scattering by Microspheres*
(Arunakiri, Huang and Wang; MDPI Photonics, under review).

## Scope

- **Polarisations:** radial (default) and azimuthal, selected with
  `--polarization radial` or `--polarization azimuthal`.
- **Geometry:** sphere centred at the origin, propagation along `+x`,
  transverse plane `y–z`, input plane at `x = −2 µm` for a 2 µm sphere.
- **Input aperture:** the main case is a finite **4 × 4 µm square window**, as in
  the manuscript. Circular (`circle`) and smoothly apodised (`soft_circle`)
  apertures are available only as special cases for comparison.
- **Regularisation:** the incident amplitude is `A(ρ) = E₀ ρ / √(ρ² + ε²)`,
  which is zero on the axis and approaches `E₀` outside a core of width `ε`
  (manuscript: `ε = 200 nm`).
- **Method:** the incident field is decomposed into divergence-free plane-wave
  components (p-polarised for radial, s-polarised for azimuthal). Each component
  is scattered with exact Lorenz–Mie theory and the fields are summed coherently.
  The GLMT implementation uses `miepython` for the Lorenz–Mie step.

Intensities are normalised to `|E₀|²` with `E₀ = 1`.

## Repository layout

| Path | Contents |
|------|----------|
| `radial_mie_glmt.py` | Core GLMT solver and command-line interface. |
| `tests/` | Unit tests (`pytest`). |
| `analysis/` | Analysis and comparison scripts (COMSOL comparisons, sweeps, convergence checks). |
| `figures/` | Scripts that generate the manuscript figures (supplementary figures S1–S4 and the Figure 3 comparison). |
| `comsol/` | COMSOL 6.1 model files (see below). |
| `results/` | Saved comparison outputs used in the manuscript. |
| `archive/` | Superseded material kept for reference (not used by the current code). |
| `requirements.txt` | Python dependencies. |

## Installation

Python 3.10 or newer is recommended. Tested on Windows with Python 3.13; macOS and Linux are not yet tested.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pip install --no-deps miepython==3.3.0
```

**macOS or Linux (bash/zsh)**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install --no-deps miepython==3.3.0
```

`miepython` declares Numba as a dependency, but the solver uses its pure-NumPy
backend. The `--no-deps` install avoids a Numba compiler failure on some older
Intel macOS toolchains. A normal `pip install miepython` also works where Numba
installs cleanly.

Run the tests to check the installation:

```bash
python -m pytest -q tests
```

## Quick start

Default settings are: λ₀ = 1 µm, n_sphere = 1.90, n_medium = 1.33, diameter 2 µm,
ε = 1 nm, a 4 × 4 µm square window and input plane at `x = −2 µm`.

### Azimuthal polarisation (manuscript settings: ε = 200 nm)

```bash
python radial_mie_glmt.py \
  --polarization azimuthal \
  --profile regularized_constant \
  --core-radius 0.2 \
  --aperture-radius 2.0 \
  --aperture-shape square \
  --input-plane-x -2.0 \
  --wavelength 1.0 \
  --diameter 2.0 \
  --sphere-index 1.90 \
  --medium-index 1.33 \
  --theta-max 80 \
  --n-theta 48 \
  --n-phi 48 \
  --square-integration-order 64 \
  --output-dir results/azimuthal_2um
```

For the 1 µm and 3 µm spheres, change `--diameter` and `--output-dir`
(for example `--diameter 1.0 --output-dir results/azimuthal_1um`).

Check the incident profile and numerical convergence without computing the field map:

```bash
python radial_mie_glmt.py --verify-only --polarization azimuthal --core-radius 0.2 \
  --aperture-shape square --input-plane-x -2.0 --square-integration-order 64 \
  --n-theta 48 --n-phi 48
```

On Windows PowerShell, put each command on one line, or end each line with a
backtick instead of a backslash.

### Radial polarisation

The same options apply with `--polarization radial` (the default). For example:

```bash
python radial_mie_glmt.py \
  --profile regularized_constant \
  --core-radius 0.2 \
  --aperture-radius 2.0 \
  --aperture-shape square \
  --input-plane-x -2.0 \
  --wavelength 1.0 \
  --diameter 2.0 \
  --sphere-index 1.90 \
  --medium-index 1.33 \
  --theta-max 80 \
  --n-theta 48 \
  --n-phi 48 \
  --square-integration-order 64 \
  --output-dir results/radial_2um
```

## Outputs

Each run writes files named after the polarisation (`radial_glmt_…` or `azimuthal_glmt_…`):

- `…_nearfield_E2_2D.png` and `.npz`: total-field intensity in the meridional `x–y`
  plane, with complex `Ex`, `Ey`, `Ez` and the coordinate arrays.
- `…_axis_E2_1D.png` and `.csv`: on-axis `|E|²/|E₀|²`.
- `verification_report_<polarisation>.json`: incident-profile error, angular
  quadrature convergence and rotational-symmetry error.

Transverse profiles at several axial positions are produced by
`analysis/plot_transverse_profiles.py`. This script currently supports radial
polarisation only.

## Matching a COMSOL model

GLMT and COMSOL are comparable only when both use the same incident amplitude,
regularisation width, aperture, wavelength, refractive indices and sphere
position. Export unsmoothed complex COMSOL fields on an `x–y` plane using the
same grid as the `.npz` output before computing intensity errors.

The COMSOL profile is `Ey = E₀ (y−y₀)/√((y−y₀)² + (z−z₀)² + ε²)` and
`Ez = E₀ (z−z₀)/√(…)` for radial polarisation. For azimuthal polarisation the
transverse components are `(−z, y)/√(…)` times `E₀`.

A finite aperture is required because a constant-amplitude field on an infinite
plane carries infinite power. The GLMT projection of the prescribed COMSOL
boundary field onto divergence-free components introduces a small, reported
profile difference; the verification report quantifies it.

## COMSOL models

Three COMSOL Multiphysics 6.1 model files are in `comsol/`. They are saved
without solutions, so run the study in COMSOL to obtain the fields.

| File | Description |
|------|-------------|
| `2D_Linearlypolarized.mph` | 2D linearly polarised benchmark (Mie comparison). |
| `3D_Radial.mph` | 3D radially polarised illumination. |
| `3D_Azimuthal.mph` | 3D azimuthally polarised illumination. |

Reference timing: about 3 minutes to solve the 2 µm sphere, 3D azimuthal model,
on Windows Server 2019 with 2 × Intel Xeon Silver 4216 (2.10 GHz) and 256 GB RAM.
Solve time depends on hardware, mesh settings and COMSOL version.

## Citation

If you use this code or the models, please cite the manuscript above and this
repository (commit `5aa2341` corresponds to the version used in the manuscript).

## Licence

MIT License. See [LICENSE](LICENSE).

## Contact

Zengbo Wang, Bangor University — z.wang@bangor.ac.uk
