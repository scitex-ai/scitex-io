Earlier data and failed saves
=============================

.. warning::

   scitex-io **0.1.0 to 0.16.3 can lose earlier data**. Please use 0.16.4 or later.

**An .h5 file "cannot be opened"? Do not throw it away.** The earlier data is still in it. This
writes it to a new file (``scitex_io.load`` reads the damaged one, too):

.. code-block:: python

   import h5py

   with h5py.File("file.h5", "r", libver="latest", swmr=True) as old:
       with h5py.File("rescued.h5", "w") as new:
           for name in old:
               old.copy(name, new)

.. list-table:: **What could be lost**
   :header-rows: 1
   :widths: 40 35 25

   * - What was done
     - What was lost
     - Versions
   * - A save over an earlier file failed
     - The earlier file
     - 0.1.0 to 0.16.1
   * - ``.h5`` with ``key=``, about 2000 values or more added
     - h5py cannot open the file; see above
     - 0.12.0 to 0.16.3
   * - ``.bib`` with ``append=True``
     - The earlier entries, without an error
     - 0.2.12 to 0.16.3
   * - ``.jpg`` saved on a full disk
     - The earlier picture, without an error
     - up to 0.16.3
   * - Bundles, ``cache``, ``embed_metadata``, HDF5 to Zarr, ``.zarr`` with ``key=``
     - The earlier data, if it failed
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
