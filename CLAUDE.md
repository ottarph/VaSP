# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project and current goal

VaSP (Vascular FSI Pipeline) goes from medical-image surface meshes to FSI meshes (VMTK/morphMan/VaMPy), then to FSI simulations (turtleFSI problem files), then to postprocessing (hemodynamic indices, stress/strain, spectrograms).

**This branch (`fenicsx-refactor`) ports the legacy FEniCS (`dolfin` 2019.1) components to FEniCSx (`dolfinx`)** and improves the postprocessing on the way. The port started with upstream PRs KVSlab/VaSP#247 (`dokken/hemodynamics-in-dolfinx`: `Stress`/`InterpolateDG`, WSS interpolated straight onto a facet submesh) and KVSlab/VaSP#248 (`dokken/further-hemodynamics`, stacked on #247: `cauchy_stress`, `wall_shear_stress` and `HemodynamicIndices` with trapezoidal time averages that allow variable time steps). Neither is merged into `master` yet, so this branch does not contain them. Fetch those branches from `upstream` before building on them.

**Scope:** pre- and postprocessing only. The simulation stage is out of scope: VaSP fixes the file formats at its two ends and assumes simulations use them. Preprocessing writes an XDMF mesh with `cell_tags` and `facet_tags`, like the conversion in `~/code/aneurism-fsi/make_tagged_mesh.py`. Postprocessing reads VTKHDF written by io4dolfinx (P2 data on a degree-2 geometry mesh from `reconstruct_mesh`, with the tags, possibly compressed). Next to the VTKHDF file sits a small `parameters.json` with only what the file can't hold (`mu_f`, `rho_f`, the material of each solid tag, the tag values); step times and mesh degree come from the VTKHDF file. Default layout `<run>/fsi.vtkhdf` + `<run>/parameters.json`, output in `<run>/postprocessing/`, and every `vaspx-*` tool also takes explicit `--input`/`--parameters`/`--output` paths. Still undecided: the tag values (aneurism-fsi's `CellTag`/`FacetTag` or VaSP's legacy ids). The turtleFSI problem files in `simulations/` stay as they are.

Remotes: `origin` is the user's fork (`ottarph/VaSP`) and `upstream` is `KVSlab/VaSP`. PRs target `KVSlab/VaSP:master`. The FEniCSx port goes through a long-lived integration branch instead: each piece is a PR into it, agents may review those, and the user and coauthors do the final review of the branch into `master`.

## Working conventions

- **Commits:** one commit per feature or fix, made in a logical order as the work goes. Don't collect unrelated changes into one commit at the end.
- **Comments:** keep code comments and docstrings short. Say what isn't obvious from the code, in a line or two; no walls of explanation.
- **Docs:** update the Jupyter Book in `docs/` in the same change that adds or changes a tool, option or format.

## Environments

### FEniCSx work: `.venv` in the project folder, on top of conda env `fenicsx-0.12`

Use the virtualenv `.venv` in the repo root (gitignored). It was created from the Python of the conda env `fenicsx-0.12` with `--system-site-packages`, so it inherits dolfinx, PETSc, mpi4py and the MPI build of h5py from conda. Packages from pip, including VaSP itself (editable), go into `.venv`. Call `.venv/bin/python` directly; nothing needs activating.

- **`fenicsx-0.12`:** created from `~/code/dolfinx-dev-env/environment.yml`, plus `h5py=*=mpi_mpich*`, `pandas`, `tqdm`, `zlib` and `liblzma-devel`. The last two are needed because conda-forge's scotch CMake config requires them.
- **dolfinx 0.12.0 is built from source:** it wasn't on conda-forge yet. The build used that repo's `build-fenicsx.sh v0.12.0`, with sources and build trees in `~/code/fenicsx-0.12-build`. That folder also holds `build-fenicsx-nosuperlu.sh`, the copy of the script with the SuperLU_DIST change described next, and `build.log`.
- **SuperLU_DIST:** the build has `-DDOLFINX_ENABLE_SUPERLU_DIST=OFF`, because dolfinx 0.12 needs SuperLU_DIST ≥ 9.4 and conda-forge only has 9.2.1. PETSc's own SuperLU_DIST still works.
- **Build record:** the built commits are listed in `$CONDA_PREFIX/share/fenicsx-build-info.txt`.

To rebuild `.venv`:

```bash
C=~/miniforge3/envs/fenicsx-0.12
$C/bin/python -m venv --system-site-packages .venv
# scifem is sdist-only and compiles against dolfinx: build it with the conda env's toolchain
CC=$C/bin/gcc CXX=$C/bin/g++ CMAKE_PREFIX_PATH=$C PATH=$C/bin:$PATH \
  .venv/bin/python -m pip install --no-build-isolation "fenicsx-compat>=0.8" "io4dolfinx>=2.4" scifem
.venv/bin/python -m pip install -e ".[test]"
```

**Parallel runs:**
- Use the conda env's MPI, which is MPICH 5: `~/miniforge3/envs/fenicsx-0.12/bin/mpirun`. A bare `mpirun` on PATH resolves to `/usr/bin/mpirun`, a different system MPI that doesn't match mpi4py/PETSc.
- Pin threads to one per rank, because the conda OpenBLAS is an OpenMP build:

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 ~/miniforge3/envs/fenicsx-0.12/bin/mpirun -n 4 .venv/bin/python -m pytest -o addopts="" <test file>
```

Override `addopts` (`-o addopts=""`) under MPI. Otherwise every rank writes the same coverage files.

**Libraries:**
- FEniCSx code uses `scifem`, `fenicsx_compat` (e.g. `fenicsx_compat.mesh.submesh_to_parent`) and `io4dolfinx`.
- The I/O is the XDMF mesh and io4dolfinx VTKHDF of the scope above.
- They are the `fenicsx` extra of `pyproject.toml` (dolfinx itself isn't pip-installable).
- VaMPy is installed in `.venv` as a dependency of VaSP, but its dolfin-based modules can't be imported there. turtleFSI isn't installed.

### Legacy work: conda env `vasp`

This env comes from `environment.yml`: `fenics` (dolfin 2019.1), `vmtk`, `morphman`, plus VaMPy and turtleFSI from git, on Python 3.10 with OpenMPI. You need it to run the legacy chain and `tests/` (this is what CI runs) and to produce reference output.

- **Activate it** with `conda run -n vasp ...` or `conda activate vasp`. Without activation, `import dolfin` fails with "Could not find DOLFIN pkg-config file".
- **Parallel runs:** use its own `mpirun`, which is OpenMPI, with `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1`.

## Commands

Run these with `.venv/bin/python` for FEniCSx work, or inside the `vasp` env for legacy work.

```bash
python -m pip install -e ".[test]"        # install with test extras (flake8, mypy, pytest, pytest-cov, pytest-xdist)
python -m flake8 --extend-exclude .venv   # max line length 120, config in .flake8 (which doesn't exclude .venv)
python -m mypy                            # checks src/ and tests/ (config in pyproject.toml)
python -m pytest tests                    # full legacy suite (vasp env); coverage flags are always on via addopts
python -m pytest tests/test_postprocess_mesh.py::test_refine_mesh   # single test
```

- **Run pytest from the repo root.** Most tests are end-to-end: they `subprocess` the installed console scripts (`vasp-*`), and they run `turtleFSI -p cylinder ...` with `cwd="src/vasp/simulations/"` to make simulation output in `tmpdir`. So the package must be installed (editable) and turtleFSI must be on PATH. Some tests use `mpirun -np 2`.
- **FEniCSx tests live in `tests/fenicsx/`.** Its `conftest.py` skips collection where dolfinx is missing, so the legacy CI run of `pytest tests` ignores them. Fixtures: `shared_tmp_path` (rank 0's `tmp_path` on every rank), `cylinder_run` (a run folder from the placeholder solver, made once per session) and `permute_points` (a copy of a VTKHDF file with its points reordered, as a run on another number of ranks writes them). Run them with `.venv/bin/python -m pytest -o addopts="" tests/fenicsx`, or under `mpirun` as above. Write new FEniCSx tests there, not into modules; the in-module tests of #247/#248 were moved to `tests/fenicsx/test_compute_hemodynamics.py`.
- **FSI output for FEniCSx tests:** `vasp.simulations_fenicsx.cylinder` is a placeholder FSI solver for the cylinder case on `tests/test_data/cylinder/cylinder.h5`, not a turtleFSI replacement. Converged tightly, it matches turtleFSI's `cylinder` problem to 1e-12. It writes `fsi.vtkhdf` (io4dolfinx, P2 on a degree-2 mesh, with the `domains`/`boundaries` tags) and `parameters.json`. `vasp.simulations` itself imports dolfin, so FEniCSx code must not import it.
- CI (`.github/workflows/check_and_test_package.yml`) runs only for pushes and PRs to `master`. The flake8/mypy job has `continue-on-error: true`, and the test job runs on Linux and macOS. `test_fenicsx.yml` runs `tests/fenicsx` in the `ghcr.io/fenics/dolfinx/dolfinx:v0.12.0` image, serially and on 2 and 3 ranks, on Linux only, for `master` and `fenicsx-refactor`; macOS may follow once the integration branch is finished.
- Docs are a Jupyter Book in `docs/` (`pip install ".[docs]"`, then `jupyter book build -W docs` as in CI, where warnings are errors and the legacy env is needed for the API pages).

## Architecture

### Pipeline and on-disk contract
Stages talk to each other only through files, so a file layout or naming change ripples across packages:

1. **Preprocessing** (`vasp-generate-mesh`, `preprocessing/preprocessing.py`): reuses much of VaMPy's preprocessing, with an FSI mesh generator (`vmtkmeshgeneratorfsi.py`) that adds the solid wall layer. It writes a legacy-dolfin `mesh.h5` with `mesh/{coordinates,topology}`, `domains/{values,topology}` (cell markers that separate fluid and solid ids) and `boundaries`, plus a probe-points JSON.
2. **Simulations** (`simulations/*.py`): turtleFSI *problem files* that turtleFSI calls through hooks (`set_problem_parameters`, `get_mesh_domain_and_boundaries`, `create_bcs`, `initiate`, `pre_solve`, `post_solve`, `finished`, all taking `**namespace`). Run them as `turtleFSI -p <problem>` from that directory. `simulation_common.py` holds shared helpers, and `FC_MCA_10`/`FC_Pressure` are Fourier coefficients for the inflow and pressure BCs. A results folder has `Mesh/`, `Visualization/` (XDMF+HDF5 `velocity`/`displacement`/`pressure`, possibly spread over several h5 files after restarts) and `Checkpoint/default_variables.json`. Postprocessing reads the run parameters, such as `save_deg`, `dt` and `mu_f`, from that JSON (`postprocessing_common.read_parameters_from_file`).
3. **Postprocessing**. The legacy FEniCS chain must run in this order:
   - `vasp-refine-mesh` → `Mesh/mesh_refined.h5` (needed when turtleFSI saved with `save_deg=2`, which writes P2 data as P1 on a refined mesh)
   - `vasp-separate-mesh` → `mesh[_refined]_{fluid,solid}.h5`
   - `vasp-create-hdf5` → `Visualization_separate_domain/{u.h5, d_solid.h5|d.h5, mesh.h5}` (serial only)
   - then `vasp-create-separate-domain-viz`, `vasp-compute-stress`, `vasp-compute-hemo`. `compute-hemo` requires `save_deg == 2`: it reads P1 data on the refined mesh and transfers it to P2 on the original mesh.

### Postprocessing subpackages
- `postprocessing_mesh/`, `postprocessing_fenics/`: legacy dolfin. **These are what the port replaces.**
- `postprocessing_fenicsx/` (from PR #247/#248, not on this branch yet): the dolfinx replacements.
- `postprocessing_h5py/`: spectrograms, chromagrams, spectra and high-pass visualization. These work directly on the raw HDF5 arrays with numpy/scipy and do not depend on FEniCS.
- `log_plotter.py` parses turtleFSI log output. `postprocessing_common.py` holds the FEniCS-free helpers shared by all of them (`get_domain_ids`, `output_file_lists` for XDMF→h5 file/index mapping, parameter loading).

### Porting pitfalls
- Legacy code sets `parameters["reorder_dofs_serial"] = False` and runs on `MPI.comm_self`, so that P1 dof order equals the mesh vertex order. `create_hdf5.py` and `get_domain_ids` then index `VisualisationVector` arrays directly with vertex ids. dolfinx always reorders dofs and geometry, so a port has to map through the original input indices (e.g. `mesh.geometry.input_global_indices`, `original_cell_index`) or use io4dolfinx, rather than reuse raw arrays.
- Legacy WSS projected onto a volume DG space and then interpolated onto a `BoundaryMesh`. The FEniCSx version interpolates the UFL expression straight onto a facet submesh (`dolfinx.mesh.create_submesh` + `EntityMap` + `scifem.interpolation.SurfaceSubmeshInterpolation`). Pressure is left out of WSS, since it only contributes to the normal traction.
- Do not expect the new hemodynamic indices to match legacy values exactly. PR #248 deliberately changed the time averaging to the trapezoidal rule, removed a spurious first-step TWSSG term, and set OSI/RRT/ECAP to 0 where their denominator is zero. Compare against analytical cases, such as the Poiseuille WSS = 2 Pa check in `tests/test_compute_hemodynamics.py`, not against legacy output.
- The legacy chain depends on VaMPy (`vampy.automatedPostprocessing`, `vampy.simulation`) and turtleFSI (`turtleFSI.modules.common`), and both are legacy-dolfin packages. Ported dolfinx modules must not import them.

## Planned postprocessing speed-ups

These came from profiling VaSP v1.1 on an 800k-element aneurysm case, with about 1.0M nodes on the refined mesh. Line numbers are for this checkout.

- **`compute_hemodynamics.py` (legacy):** measured at 3.5–4.3 h per cycle on 16 ranks. Two classes cause most of the time:
  - `SurfaceProjector` (line 92) solves the `inner(u, v)*ds` mass matrix (with `ident_zeros`) over the whole volume DG1 space using `LUSolver`, which is MUMPS. The matrix is block diagonal with one block per boundary cell, so `preonly` + `bjacobi` + `sub_pc_type lu` solves it exactly.
  - `InterpolateDG` (line 32) rebuilds the volume-to-boundary dof map at every step, in a Python loop with `np.allclose` coordinate matching. The map never changes, so it can be built once.
  - With both fixes the results matched to 1e-13 or better. The dolfinx port in PR #247 avoids both problems by construction, since it interpolates straight onto the facet submesh with no projection and no dof matching. Don't reintroduce either in new code.
- **Spectral tools (`postprocessing_h5py`):** in `postprocessing_h5py_common.create_transformed_matrix`, line 196 sets `ids = all_ids`, and line 283 sizes four dense node × step matrices (mag, x, y, z) from the full HDF5 array. These are cached with `np.savez_compressed` (line 397), and `spectrograms.py:320–321` then keeps only `--n-samples` rows (default 1000) with `df.iloc`. Planned changes:
  1. Write the cache with `np.savez` instead of `np.savez_compressed`. zlib took 81 s of a 112 s run, and the uncompressed cache was only 7% bigger.
  2. Build the matrix only for the sampling-region ids. These are 8% of the nodes for d and 34% for v, and the PSD comes out bit-identical. Store the `ids` in the npz and look rows up with `np.searchsorted`, because `iloc` is correct only while row i is node i. Give the region cache its own name: `create_hi_pass_viz.py` (line 561) reads the same `npz_{start}s_to_{end}s_stride_{stride}_save_deg_{deg}` folder and needs every node.
- **Bugs found while profiling:**
  - `postprocessing_h5py_common.py:362–364` catches `Exception` in the time loop and breaks out of it. The matrix is left with zero columns and still gets cached. Re-raise the exception.
  - `spectrograms.py:275` uses `np.random.choice(region_ids, n_samples)`, which has no seed and samples with replacement. Use `np.random.default_rng(seed).choice(..., replace=False)` and add a `--seed` option.
  - `create_spectrum.py:97` reads `args.point_id`, but the shared parser defines `--point-ids` (`spectrograms.py:89`). So `vasp-create-spectrum` raises `AttributeError` on every run, unless a wrapper sets `args.point_id` first.
  - `get_psd` (`spectrograms.py:397`) calls `periodogram` once per row, where one call on the 2-D array would do. The gain is small.
- **`compute_stress_strain.py`:** no bottleneck. `solve_dg` builds a new `LocalSolver` on every call (line 39), and factorizing once might save a little.

## Licensing

The maintainers agreed in KVSlab/VaSP#246 to relicense VaSP from GPL to LGPL-3.0-or-later, following turtleFSI, but on `master` only `LICENSE-LGPL` has been added so far. The rest of the switch (`LICENSE`, `README.md`, `CITATION.cff`, `docs/index.md` and all `SPDX-License-Identifier` headers) is on the branch `lgpl-license-cleanup` (a93bd65, plus a README note on the GPL dependencies VaMPy and turtleFSI) (pushed to `origin`), awaiting a PR. Until it is merged, `master` and this branch still say GPL. New files use `# SPDX-License-Identifier: LGPL-3.0-or-later` followed by `# Copyright (c) <year> Simula Research Laboratory`, as in #247, until Jørgen settles the header (open question in the plan doc).

Two files are under other licenses, listed in `LICENSE`, and keep their own headers: `postprocessing_h5py/chroma_filters.py` (ISC, adapted from librosa) and `preprocessing/vmtkmeshgeneratorfsi.py` (BSD).

New dependencies must be compatible with LGPL. The FEniCSx stack is: dolfinx is LGPL-3.0-or-later, and scifem, fenicsx_compat and io4dolfinx are MIT. Don't paste in code from GPL-only projects or from repositories whose license is unclear.
