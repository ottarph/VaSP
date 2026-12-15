# SPDX-License-Identifier: LGPL-3.0-or-later
# Copyright (c) 2026 Simula Research Laboratory
"""Read the output of an FSI run (see :py:mod:`vasp.postprocessing.fsi_run`) into dolfinx."""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import dolfinx
import io4dolfinx
import numpy as np
import numpy.typing as npt
import scifem.mesh
from mpi4py import MPI

from vasp.postprocessing.vtkhdf import Step, VTKHDFFile, match_points, time_series


class FSIOutput:
    """The mesh and tags of the first of ``inputs``, and the point data of every step read onto that mesh.

    Point data lives at the geometry nodes, so a field is read into the space of
    :py:func:`scifem.mesh.create_geometry_function_space`, whose dof ``i`` is geometry node ``i``.
    """

    def __init__(self, inputs: Sequence[str | Path], comm: MPI.Comm = MPI.COMM_WORLD):
        self.files = [VTKHDFFile(p) for p in inputs]
        self.steps = time_series(self.files)
        first = self.files[0]
        self.mesh = io4dolfinx.read_mesh(first.path, comm, backend="vtkhdf", time=first.times[0])
        self.cell_tags = io4dolfinx.read_meshtags(first.path, self.mesh, "domains", backend="vtkhdf")
        self.facet_tags = io4dolfinx.read_meshtags(first.path, self.mesh, "boundaries", backend="vtkhdf")
        # Row of each local geometry node in each file
        self._rows = [np.asarray(self.mesh.geometry.input_global_indices, dtype=np.int64)]
        for f in self.files[1:]:
            self._rows.append(match_points(self.mesh.geometry.x, f.points()))

    def close(self) -> None:
        for f in self.files:
            f.close()

    def select_steps(self, start: float | None = None, end: float | None = None, stride: int = 1) -> list[Step]:
        """Every ``stride``-th step with ``start <= t <= end``."""
        steps = [s for s in self.steps
                 if (start is None or s.time >= start - 1e-12) and (end is None or s.time <= end + 1e-12)]
        return steps[::stride]

    def function_space(self, value_size: int, mesh: dolfinx.mesh.Mesh | None = None) -> dolfinx.fem.FunctionSpace:
        """The space of point data with ``value_size`` components, on the run's mesh or a submesh of it."""
        return scifem.mesh.create_geometry_function_space(mesh or self.mesh, value_size)

    def read(self, name: str, step: Step, u: dolfinx.fem.Function,
             nodes: npt.NDArray[np.int32] | None = None) -> None:
        """Read point data ``name`` at ``step`` into ``u``, a function in :py:meth:`function_space`. For a
        submesh, ``nodes`` are the parent geometry nodes of its nodes (the last output of
        :py:func:`dolfinx.mesh.create_submesh`)."""
        rows = self._rows[step.file] if nodes is None else self._rows[step.file][nodes]
        u.x.array[:] = self.files[step.file].read_point_data(name, step.index, rows).ravel()
