Earlier data and failed saves
=============================

.. warning::

   scitex-io **0.1.0 to 0.16.3 can lose earlier data**; 0.16.4 still can when several threads or programs save the same file or ``.zarr`` store; **0.2.12 to 0.16.5 can when you save with** ``symlink_to=``. Up to 0.16.9, an ``.h5`` save on a full disk can make Python crash at the next one. Please use 0.16.10 or later.

Lost although the disk was fine
-------------------------------

1. **.bib saved with append=True** (0.2.12 to 0.16.3; with a ``Paper`` or ``PaperCollection`` of scitex-scholar from 0.1.0). The earlier entries were removed every time, without an error; only the entries added last are in the file. Please look for the earlier ones in a backup or in the git history of that ``.bib`` file.
2. **.h5 saved with key= into a file that exists** (0.12.0 to 0.16.3, from about 2000 values in one array). The save raised an error, and h5py cannot open the file any more. **Do not throw it away: the earlier data is still in it.** ``scitex_io.load("file.h5")`` reads it as it is.
3. **.csv saved with mode="a"** (0.1.0 to 0.8.0; with the ending ``.CSV`` to 0.16.3). The earlier rows were removed, without an error. Please look for them in a backup.
4. **Endings with capital letters** (0.2.12 to 0.16.3). A picture saved as ``.PNG``, ``.JPG``, ``.PDF`` and so on was not written, without an error, and an earlier file of that name was removed. With ``a.NPY`` or ``a.NPZ`` an earlier file was removed, too; the new array stands in ``a.NPY.npy`` or ``a.NPZ.npz``.
5. **Two files saved with the same symlink_to=** (0.2.12 to 0.16.5), such as ``symlink_to="latest.npy"``, or ``symlink_to="./data"`` when there was no folder ``./data`` yet. The second save deleted the first file and put a link to the second one in its place. A real file at the place of the link was deleted, too. Look for links among your result files (``find FOLDER -type l``); the lost content is only in a backup. With ``.zarr`` stores nothing was lost, but ``latest.zarr`` stayed on the first store, and a link to the new one was put inside it: whoever read ``latest.zarr`` got the first result.

To get a normal ``.h5`` file again:

.. code-block:: python

   import h5py

   with h5py.File("file.h5", "r", libver="latest", swmr=True) as old:
       with h5py.File("rescued.h5", "w") as new:
           new.attrs.update(old.attrs)
           for name in old:
               old.copy(name, new)

All names, values, attributes and nested groups come back. Links inside the file can become full copies, and HDF5 object references are not kept; scitex-io writes neither. What you were adding when the error came is not in the file.

Also:

.. list-table::
   :header-rows: 1
   :widths: 40 35 25

   * - What was done
     - What was lost
     - Versions
   * - ``save(obj, "name.json")`` in a script, and a file ``name.json`` of your own in the working folder
     - That file
     - 0.2.12 to 0.16.1
   * - ``.zarr`` in a ZIP file (``store_type="zip"``), saved again with another ``key=``
     - The groups saved before
     - 0.2.21 or earlier, to 0.16.3
   * - A figure bundle saved as ``name.figure.zip``, and a folder ``name.figure`` beside it
     - That folder
     - 0.2.21 to 0.16.3
   * - ``bundle.unpack`` of an archive without a top folder
     - Files of the same name in the folder above the target
     - 0.2.21 or earlier, to 0.16.3
   * - ``bundle.copy(..., overwrite=True)`` of a bundle onto itself
     - The bundle
     - 0.2.21 to 0.16.3

Lost when a save failed
-----------------------

.. list-table::
   :header-rows: 1
   :widths: 40 35 25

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

0.16.3 mended the first row of each table; everything else remained and is mended in 0.16.4.

Mended in 0.16.5
----------------

- Several threads or programs adding groups to one ``.zarr`` ZIP file at once lost groups, without an error. They now wait for each other.
- Several saving the same file at once could leave a mix of two saves. Files with one part, such as ``.json``, ``.csv`` and ``.npy``, are now replaced in one step.
- A failed save into a ``.zarr`` store could leave a half-written new array. Now nothing is added before all is written.

Mended in 0.16.6
----------------

- ``symlink_to=`` changes only the link, never what it points to. A real file, or an earlier ``.zarr`` store, at the place of the link stays; no link is made then, and the log says so.
- Pictures are replaced in one step: whoever looks at one while it is saved again sees the earlier or the new one. Not so for figures of figrecipe and figures with their own ``savefig``.

Mended in 0.17.0
----------------

Up to 0.16.10 these were saved with other values, without an error. If you have such files, compare them with the source.

- ``.xlsx``: text that begins with ``=``, and text like ``#DIV/0!``, was read back as a missing value.
- ``.npz``, ``.mat``, ``.h5``, ``.zarr``, lists in ``.npy``, and arrays inside ``.parquet`` and ``.feather`` tables: masked values came back as ordinary numbers.
- ``.parquet``, ``.feather``: integers above 2**53 beside a missing value were rounded.
- ``.tiff``: of several pages, only one was saved.
- ``.h5`` with ``key="a"``: a name that begins with ``/`` and is not below ``a`` was not saved when the file existed already; in a new file it was put beside ``a``.

What 0.16.6 still leaves
------------------------

- Figures of figrecipe and figures with their own ``savefig``, bundles, ``.mp4``, adding to a ``.csv`` or ``.bib`` file, and savers you registered yourself: with several savers at once, a reader can find half a file or none.
- ``.zarr``: a save waits while another program has locked the folder of the store; after 10 seconds the log says so. Folders that cannot be locked, as on some network drives: savers are not kept apart.
- ``.zarr`` stopped while new arrays are moved in: some of them are there, each of them whole.
- ``bundle.unpack`` into a folder that exists: broken off, some files are new and some are the earlier ones; none is cut short.
- CSV with ``mode="a"``: after a failure the last row can be cut short. Earlier rows are kept.
- ``.h5`` on a full disk: the next ``.h5`` save can crash Python. The earlier file is kept. Mended in 0.16.10.
- No earlier file: after a failure half a new file can stay.
- ``.PKL.GZ`` in capital letters is refused with an error. The earlier file is kept.
- Program killed: the earlier file can stand in the same folder under a hidden name (``.<random>.old``), and an unfinished new one in a hidden folder.

Not tried: ``.mp4``, ``.cbm``, Plotly figures, bundles changed inside their folder, LaTeX table export, network drives, disks without hard links, h5py other than 3.16.
