# Known issues

## GUI issue with docker (Mac only)

Some Mac user may experience issue with GUI when using docker. This is most likely an issue with `VTK` or `VMTK` and not `VaSP` itself. Therefore, Mac user is highly recommended to use `conda` for using `VaSP`.

## TetGen output depends on the state of memory

The TetGen bundled with `VMTK` reads memory it never initialises, so on the same surface it can give a mesh, an empty mesh ("Running TetGen failed. Try to re-mesh.") or a segmentation fault, depending on what the process did before. `VaSP` therefore runs TetGen in a separate process. On Linux that process starts with glibc set to zero-fill memory, and TetGen then gives the same mesh every time. On other platforms the separate process only gives TetGen a fresh heap, which makes this likely but not certain. Either way, a TetGen crash ends that attempt with an error and mesh generation is retried, instead of the crash taking down `vasp-generate-mesh`.
