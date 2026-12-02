# Radially polarized generalized Lorenz Mie benchmark

This project provides an independent sphere-scattering benchmark for the
radially polarized cases in the manuscript.  It matches the manuscript's
coordinates: the sphere is centered at the origin, propagation is along
`+x`, and the transverse plane is `y-z`.

The incident field is explicitly defined as the regularized radial Gaussian

```text
E_t(rho, x=0) = E0 sqrt(2e) (rho/w0) exp[-(rho/w0)^2] e_rho,
rho = sqrt(y^2+z^2),  e_rho = (0,y/rho,z/rho).
```

Thus `A(0)=0`; there is no numerical division by zero or arbitrary value at
the axis.  The code converts this profile into a divergence-free propagating
angular spectrum.  It scatters every complex p-polarized plane-wave component
with exact Lorenz-Mie theory and sums the fields coherently.  This is the
angular-spectrum form of generalized Lorenz-Mie theory (GLMT).

The solver also supports the regularized, nearly constant-amplitude field in
the COMSOL model:

```text
Ex = 0
Ey = E0*(y-y0)/sqrt((y-y0)^2+(z-z0)^2+epsRP^2)
Ez = E0*(z-z0)/sqrt((y-y0)^2+(z-z0)^2+epsRP^2)
```

Its scalar amplitude is `A(rho)=E0*rho/sqrt(rho^2+epsRP^2)`.  It is zero on
axis and approaches `E0` outside the regularization core; it is not Gaussian.
A finite aperture is required because a constant-amplitude field on an
infinite plane would have infinite power.

## Install and run

Python 3.10 or newer is recommended.

Open a terminal and change to the project folder. On macOS, the project is at
`/Users/christinekun/radial_mie_glmt`:

```bash
cd /Users/christinekun/radial_mie_glmt
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install --no-deps miepython==3.3.0
```

`miepython` declares the Numba JIT package as a dependency, but this solver
uses its tested pure-NumPy backend.  Installing it with `--no-deps` avoids a
Numba compiler failure on older Intel macOS toolchains.  If Numba already
installs cleanly on your machine, a normal `python -m pip install miepython`
is also fine.

The defaults reproduce the final 2 micrometre-sphere settings extracted from
`Radial_3D.java`:

- vacuum wavelength: 1.0 micrometre
- sphere refractive index: 1.90
- water refractive index: 1.33
- sphere diameter: 2.0 micrometres
- regularized-constant radial profile
- `epsRP`: 0.001 micrometre (1 nm)
- square input window: 4 by 4 micrometres
- input plane: x = -2.0 micrometres

### Reproduce the current calculation

The current saved result set uses a square window and a converged angular
quadrature. From the project folder, activate the environment and run:

```bash
source .venv/bin/activate
python radial_mie_glmt.py \
  --profile regularized_constant \
  --core-radius 0.001 \
  --aperture-radius 2.0 \
  --aperture-shape square \
  --input-plane-x -2.0 \
  --wavelength 1.0 \
  --diameter 2.0 \
  --sphere-index 1.90 \
  --medium-index 1.33 \
  --theta-max 80 \
  --n-theta 32 \
  --n-phi 48 \
  --square-integration-order 64 \
  --output-dir output_square_glmt

python plot_transverse_profiles.py
```

The first command calculates and saves the 2D field map, axial intensity
profile, numerical arrays, and verification report. The second calculates the
transverse profiles at `x = 1.0`, `1.9`, and `2.5` micrometres and saves them
in the same `output_square_glmt` folder. Existing files with matching names
are overwritten when these commands are rerun.

To run only the incident-profile and numerical checks without calculating
field maps, use:

```bash
python radial_mie_glmt.py --verify-only \
  --aperture-shape square \
  --input-plane-x -2.0 \
  --square-integration-order 64 \
  --n-theta 32 \
  --n-phi 48
```

To open the current output folder in Finder on macOS:

```bash
open output_square_glmt
```

To run the 1 and 3 micrometre diameter cases:

```bash
python radial_mie_glmt.py --diameter 1 --output-dir output_d1
python radial_mie_glmt.py --diameter 3 --output-dir output_d3
```

To select the COMSOL profile, substitute the model's actual `epsRP` and input
boundary radius:

```bash
python radial_mie_glmt.py \
  --profile regularized_constant \
  --core-radius 0.02 \
  --aperture-radius 3.0 \
  --aperture-shape square \
  --theta-max 80 \
  --n-theta 32 \
  --n-phi 48 \
  --output-dir output_comsol_profile
```

The finer angular quadrature is needed for the hard finite aperture. If
`epsRP` is much smaller than the wavelength, the very sharp
central transition contains non-propagating spatial frequencies and cannot be
reproduced exactly by a source-free propagating-beam GLMT expansion.  The
verification report quantifies the resulting profile error rather than hiding
it.

### Values extracted from Radial_3D.java

The supplied Java export ends with a 2 micrometre-diameter sphere, vacuum
wavelength 1 micrometre, `n_medium=1.33`, `n_sphere=1.90`, `epsRP=1 nm`, and a
4 by 4 micrometre transverse computational boundary.  The corresponding
square-window GLMT approximation is:

```bash
python radial_mie_glmt.py \
  --profile regularized_constant \
  --core-radius 0.001 \
  --aperture-radius 2.0 \
  --aperture-shape square \
  --input-plane-x -2.0 \
  --wavelength 1.0 \
  --diameter 2.0 \
  --sphere-index 1.90 \
  --medium-index 1.33 \
  --theta-max 80 \
  --n-theta 32 \
  --n-phi 48 \
  --output-dir output_radial_java
```

The square window and input-plane position now match the final Java geometry.
This is still not an exact representation of the COMSOL boundary because the
prescribed COMSOL field has `Ex=0` and nonzero
transverse divergence, so it is not a source-free Maxwell plane wave.  GLMT
projects it onto physically propagating, divergence-free components and the
verification report therefore shows the unavoidable profile difference.

For a fast numerical check without generating the full map:

```bash
python radial_mie_glmt.py --verify-only
```

## Outputs

- `radial_glmt_nearfield_E2_2D.png`: total-field intensity in the meridional
  `x-y` plane.
- `radial_glmt_nearfield_E2_2D.npz`: complex `Ex`, `Ey`, `Ez`, intensity, and
  coordinate arrays for quantitative comparison with COMSOL.
- `radial_glmt_axis_E2_1D.png`: on-axis `|E|^2/|E0|^2` verification plot.
- `radial_glmt_axis_E2_1D.csv`: numerical values used in the axial plot.
- `verification_report.json`: incident-profile error, angular quadrature
  convergence, and rotational-symmetry error.

Generate Figure-6-style transverse y and z profiles at x = 1.0, 1.9, and
2.5 micrometres with:

```bash
python plot_transverse_profiles.py
```

## Matching the COMSOL model

The GLMT and COMSOL results are comparable only if both use the same incident
amplitude function, waist, reference plane, wavelength, indices, and sphere
position.  For the Gaussian option, use this profile at the input boundary:

```text
rho = sqrt(y^2+z^2)
A   = E0*sqrt(2*exp(1))*(rho/w0)*exp(-(rho/w0)^2)
Ey  = if(rho>eps,A*y/rho,0)
Ez  = if(rho>eps,A*z/rho,0)
```

For the screenshot's profile, pass the same `epsRP` and finite aperture to the
GLMT code. Export the unsmoothed complex COMSOL fields on an `x-y` plane using
the same coordinate grid as the `.npz` file before calculating intensity
errors.

## Interpretation

For an on-axis sphere and an axisymmetric radial beam, scalar intensity must
be rotationally symmetric about `x`.  The report evaluates this directly on a
transverse circle.  A large COMSOL `y-z` asymmetry is therefore a model,
sampling, mesh, or plotting problem—not a physical polarization effect.

This code uses `miepython` for each exact plane-wave Lorenz-Mie near-field
solution.  The structured beam and GLMT superposition are implemented in
`radial_mie_glmt.py`.

## Azimuthal polarisation

The same program computes azimuthal polarisation (transverse field along e_phi). Select it with `--polarization azimuthal`. The settings below match the azimuthal 2 µm case in the manuscript: regularisation width ε = 200 nm, a 4 × 4 µm square window and n_p = 1.90.

Calculate the 2 µm sphere (near-field map, axial profile and verification report):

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
  --output-dir output_azimuthal_2um
```

On Windows PowerShell, use `.venv\Scripts\python` and put the command on one line, or end each line with a backtick instead of a backslash.

To check the incident profile and numerical convergence without computing the field map:

```bash
python radial_mie_glmt.py --verify-only --polarization azimuthal --core-radius 0.2 \
  --aperture-shape square --input-plane-x -2.0 --square-integration-order 64 \
  --n-theta 48 --n-phi 48
```

For the 1 µm and 3 µm spheres, change `--diameter` and `--output-dir`, for example `--diameter 1.0 --output-dir output_azimuthal_1um` and `--diameter 3.0 --output-dir output_azimuthal_3um`.

Output files use the prefix `azimuthal_glmt`, for example `azimuthal_glmt_nearfield_E2_2D.npz` and `azimuthal_glmt_axis_E2_1D.csv`. The verification report is `verification_report_azimuthal.json`.

Note: `plot_transverse_profiles.py` currently supports radial polarisation only. Its output names and folder are fixed in the script, so transverse profiles for azimuthal polarisation need a separate step.

## COMSOL models

Three COMSOL Multiphysics 6.1 model files are provided in `comsol/`. They are saved without solutions, so run the study in COMSOL to obtain the fields.

- `2D_Linearlypolarized.mph`: 2D linearly polarised benchmark (Mie comparison).
- `3D_Radial.mph`: 3D radially polarised illumination.
- `3D_Azimuthal.mph`: 3D azimuthally polarised illumination.

Reference timing: solving the 2 µm sphere, 3D azimuthal model took about 3 minutes on the following machine: Windows Server 2019, 2 × Intel Xeon Silver 4216 (2.10 GHz), 256 GB RAM. Solve time will vary with hardware, mesh settings and the COMSOL version.
