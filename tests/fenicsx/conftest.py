# SPDX-License-Identifier: LGPL-3.0-or-later
# Copyright (c) 2026 Simula Research Laboratory
"""Tests of the FEniCSx (dolfinx) code. They are collected only where dolfinx is installed, so that the legacy
environment, in which CI runs ``pytest tests``, skips them. Run them from the repository root with
``python -m pytest tests/fenicsx``, in parallel with ``mpirun -n 2 python -m pytest -o addopts="" tests/fenicsx``."""
import importlib.util
from pathlib import Path

import pytest

collect_ignore_glob = [] if importlib.util.find_spec("dolfinx") else ["test_*.py"]


@pytest.fixture
def shared_tmp_path(tmp_path: Path) -> Path:
    """``tmp_path`` of rank 0 on every rank, for tests run under MPI."""
    from mpi4py import MPI

    return Path(MPI.COMM_WORLD.bcast(str(tmp_path), root=0))
