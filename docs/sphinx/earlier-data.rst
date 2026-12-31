Earlier data and failed saves
=============================

.. warning::

   scitex-io **0.1.0 to 0.16.3 can lose earlier data**. Please use 0.16.4 or later.

Lost without any failure
------------------------

1. **.bib saved with append=True** (0.2.12 to 0.16.3). The earlier entries were removed every time, without an error; only the entries added last are in the file. Please look for the earlier ones in a backup or in the git history of that ``.bib`` file.
2. **.h5 saved with key= into a file that exists** (0.12.0 to 0.16.3, from about 2000 values in one array). The save raised an error, and h5py cannot open the file any more. **Do not throw it away: the earlier data is still in it.** ``scitex_io.load("file.h5")`` reads it as it is.

To get a normal file again:

.. code-block:: python

   import h5py

   with h5py.File("file.h5", "r", libver="latest", swmr=True) as old:
       with h5py.File("rescued.h5", "w") as new:
           for name in old:
               old.copy(name, new)

Lost when a save failed
-----------------------

.. list-table::
   :header-rows: 1
   :widths: 45 35 20

   * - What was done
     - What was lost
     - Versions
   * - A save over an earlier file failed
     - The earlier file
     - 0.1.0 to 0.16.1
   * - ``.jpg`` saved on a full disk
     - The earlier picture, without an error
     - up to 0.16.3
   * - HDF5 to Zarr, or ``compress_hdf5``, on a full disk
     - Values in the new file, without an error
     - up to 0.16.3
   * - Bundles, ``cache``, ``embed_metadata``, HDF5 to Zarr, ``.zarr`` with ``key=``: failed or broken off
     - The earlier data
     - up to 0.16.3

What 0.16.4 still leaves
------------------------

- ``.zarr`` saved without ``key=``: after a failure a half-written new array can stay. Earlier arrays are kept.
- ``bundle.unpack`` into a folder that exists: broken off, some files are new and some are the earlier ones; none is cut short.
- CSV with ``mode="a"``: after a failure the last row can be cut short. Earlier rows are kept.
- ``.h5`` on a full disk: h5py can crash Python itself. The earlier file is kept.
- No earlier file: after a failure half a new file can stay.
- Program killed: the earlier file can stand in the same folder under a hidden name (``.<random>.old``).

Not tried: ``.mp4``, ``.cbm``, Plotly figures, bundles changed inside their folder, LaTeX table export, network drives, h5py other than 3.16.
