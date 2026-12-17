# Copyright (c) 2026 Simula Research Laboratory
# SPDX-License-Identifier: GPL-3.0-or-later

"""
Run VMTK's TetGen in a separate process that hands it zeroed memory.

The TetGen bundled with VMTK reads memory it allocates without initialising (``memorypool::poolinit``
and ``dummyinit``, read in ``constrainedfacets2``, ``scoutcrosstet``, ``formcavity`` and ``carvecavity``;
found with valgrind). What it then does depends on what that memory last held: after a VMTK pipeline has
used the heap, the same input gives a mesh, an empty mesh or a segfault from one run to the next. With
zeroed memory it gives the same mesh every time.

The child process starts with glibc's malloc set to zero-fill every allocation (``GLIBC_TUNABLES``,
ignored elsewhere), and a crash in it becomes a ``RuntimeError`` here. Without glibc, the child at least
starts from a fresh heap, which makes zeroed memory likely but not certain.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import vtk

# perturb=255 makes glibc fill each allocation with 255 ^ 0xff = 0; the tcache path skips that, so turn it off
_ZERO_FILL_TUNABLES = "glibc.malloc.perturb=255:glibc.malloc.tcache_count=0"


def _write_mesh(mesh: vtk.vtkUnstructuredGrid, path: Path) -> None:
    writer = vtk.vtkXMLUnstructuredGridWriter()
    writer.SetFileName(str(path))
    writer.SetInputData(mesh)
    writer.SetDataModeToBinary()  # exact round trip of points and arrays
    writer.Write()


def _read_mesh(path: Path) -> vtk.vtkUnstructuredGrid:
    reader = vtk.vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(path))
    reader.Update()
    return reader.GetOutput()


def run_tetgen(mesh: vtk.vtkUnstructuredGrid, **options) -> vtk.vtkUnstructuredGrid:
    """
    Run ``vmtkTetGen`` on ``mesh`` in a child process with zero-filled memory and return its output mesh.

    Args:
        mesh (vtkUnstructuredGrid): Input surface mesh.
        **options: Attributes to set on ``vmtkTetGen``, e.g. ``Quality=1``.

    Returns:
        vtkUnstructuredGrid: The mesh TetGen produced (empty if TetGen failed without crashing).

    Raises:
        RuntimeError: If the TetGen process exits with an error or crashes.
    """
    with tempfile.TemporaryDirectory(prefix="vasp_tetgen_") as tmp:
        input_path = Path(tmp) / "input.vtu"
        output_path = Path(tmp) / "output.vtu"
        _write_mesh(mesh, input_path)
        env = dict(os.environ)
        env["GLIBC_TUNABLES"] = ":".join(filter(None, [env.get("GLIBC_TUNABLES"), _ZERO_FILL_TUNABLES]))
        # Run this file as a script, not with -m, so the child doesn't import the vasp package
        result = subprocess.run([sys.executable, __file__, str(input_path), str(output_path), json.dumps(options)],
                                env=env)
        if result.returncode != 0:
            how = f"was killed by signal {-result.returncode}" if result.returncode < 0 \
                else f"exited with code {result.returncode}"
            raise RuntimeError(f"TetGen {how}.")
        return _read_mesh(output_path)


def _main() -> None:
    from vmtk import vmtktetgen

    input_path, output_path, options = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
    tetgen = vmtktetgen.vmtkTetGen()
    tetgen.Mesh = _read_mesh(Path(input_path))
    for name, value in options.items():
        setattr(tetgen, name, value)
    tetgen.Execute()
    _write_mesh(tetgen.Mesh, Path(output_path))


if __name__ == "__main__":
    _main()
