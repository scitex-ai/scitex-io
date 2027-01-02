# Changelog

All notable changes to `scitex-io` are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.19.2] — 2027-01-02

### Mended

- If you convert HDF5 to Zarr with `overwrite=True`, or save to a named key in
  an existing Zarr store with `save(..., key=...)`, you could lose other files
  inside the destination folder being replaced. Earlier versions could also
  replace unreadable Zarr data. Update to 0.19.2 before either operation.
- Both operations now leave the destination intact if it contains unrelated
  files, unreadable metadata or chunks, or data that requires Pickle decoding.
  The checks run again just before replacement. HDF5 conversion also accepts
  relative destination paths and refuses to replace a folder containing the
  original HDF5 file.

## [0.19.1] — 2027-01-02

### Mended

- Exclusive CSV saves (`mode="x"`) stage the data before creation and keep
  any existing destination intact. Failed writes clean up incomplete output.
- Failed first saves to a Zarr directory leave no partial store. A failed
  replacement preserves the existing file.

## [0.19.0] — 2027-01-02

### New

- `load("paper.pdf", mode="figures")` returns the page, position and caption of each detected
  figure. Ambiguous pairs return `unknown`. `mode="images"` also gives image positions in `bboxes`.

### Mended

- Saving an animated GIF keeps edits to the selected frame, including frames after the first.
- Stage FigRecipe pictures, legends, and recipe files before publishing. If a final move
  fails, restore the files that already moved and preserve backups if restoration is blocked.
  Concurrent saves publish one at a time. A failed reproducibility check keeps the completed
  picture and recipe and emits a warning.

## [0.18.0] — 2027-01-02

### New

- `pip install 'scitex-io[formats]'` installs support for Excel (`.xlsx`),
  MATLAB, HDF5, and images.

### Raises an error or warns

- Loading Zarr data stored as a pickle requires `allow_pickle=True`. Use that option only
  for trusted stores. Regular numeric, text and byte arrays still load with the defaults.

### Changed

- Zarr support now requires Zarr 3.1 or later. Zarr 3.0.0 was withdrawn and fails
  array round-trip tests.

### Mended

- New SVG metadata uses the `https://scitex.ai/metadata` namespace. Existing SVGs still load.
- Public `save` and `load` support `.zarr.zip`. Older ZIP stores named `.zarr` also load.
- Failed Zarr ZIP saves close the temporary archive before cleaning it up.

## [0.17.0] — 2027-01-01

Files that earlier versions saved are read as before. In more cases where a file format would change
your values without a word, `save()` now raises an error and keeps the earlier file.

### New

- `.nc` (netCDF) can be loaded, as an `xarray.Dataset`: `pip install 'scitex-io[netcdf]'`.
- `.jsonl` (JSON Lines). A table is saved row by row.
- A SciTeX host can read the tables of a PDF in a project (`io.tables.read`, extra `[server]`).
  `load(path, mode="tables", pages=[0, 2])` reads only these pages.
- An animated PNG saved as `.png` keeps its pictures, their times and its number of turns. Saving a
  picture whose file is closed warns that other pictures in it are left out.
- `.csv`: `chunksize=` and `iterator=` work; a column named in `usecols=` or `names=` stays.
- `.vmrk` is read through the `.vhdr` file beside it.

### Raises an error or warns, instead of changing values

- `.npy`, `.npz`, `.mat`: masked values came back as ordinary numbers; saving them raises an error.
- `.parquet`, `.feather`: integers above 2**53 beside a missing value stay exact (column type
  `Int64`). Where values, column names or rows would change without a word, saving raises an error:
  text mixed with bytes, dates mixed with times, masked arrays, lost nanoseconds, such integers
  in row names or nested values, the names `1` and `"1"` together, column names with which the
  file cannot be read again (such as periods), and for `.parquet` rows without columns. Names of several types are saved as text, with a warning.
  A warning also says when `.parquet` gives categories back as plain values (numbers, for example).
- `.mat`: names that SciPy leaves out without an error (`_a`, or `1a` inside a dict) now raise one,
  and so does a load with `mat_dtype=True` that would drop imaginary parts.
- `.mat`: `__function_workspace__` raises an error with SciPy before 1.18, which leaves it out.
- `.json`: two keys that have the same name in the file (`1` and `"1"`) raise an error; only the
  last value could be read back. Arrays inside a tuple can be saved.
- Saving an animated picture of another format as `.png`, or any as `.jpg`, warns
  that only the current picture is saved.

### Mended

- **Text that begins with `=` was lost in `.xlsx` files.** `=10+2` or `=group` was written
  as a formula and read back as a missing value, and so was text like `#DIV/0!`. Text now stays
  text. Who wants formulas writes `save(table, "file.xlsx", allow_formulas=True)`.
- `read_cells` shows large numbers with all their decimals, and uses the part of an Excel number
  format that belongs to the number (positive, negative or zero), also for percent.
- **Saved and loaded again, these came back wrong or not at all; mended:**
  - `.h5`, `.zarr`: Python `bytes` stay `bytes` (they came back as text, without zero bytes at the
    end, or not at all). Files saved earlier are read as before. In files saved now, 0.16.10 and
    earlier see the bytes as numbers from 0 to 255.
  - `.h5`: a single record with named fields. `.zarr`: arrays of byte strings.
  - `.txt`, `.tex`: always written as UTF-8; line ends stay as they are in the text.
    `load(path, strip=False, as_lines=False)` gives the text as it is in the file.
  - `.json`: a table with rows but no columns. `.bib`: an entry without fields.
  - `.cbm`: a CatBoost regressor or ranker predicts again after loading.
  - `.tiff`: all pages are saved, not only the first. Turned to a later page, that page is saved.
  - `.png`: the texts in the file and its resolution; `.jpg`: its resolution and colour profile.
- An observer such as scitex-clew could be registered twice when several threads saved for the first
  time at once; each file was then recorded twice. Mended.
- `.h5`: an opaque value (`np.void`, or one that another program wrote) can be read; it stopped with
  an error of pickle.
- `.h5`: arrays of NumPy's `StringDType` stay text; they came back as bytes.
- `.h5`: names and values that were changed without a word, mended:
  - With `key="a"`, a name that begins with `/` and is not below `a` raises an error. It was lost
    when the file existed already, and put beside `a` in a new file.
  - A zero byte in a name or `key` raises an error. HDF5 ended the name there, and `key="run\0x"`
    replaced the group `run`. `key="."` and `key="./a"` work.
  - Lists with integers that an array would round, or with `bytes` that end with a zero byte, come
    back as lists with the same values. A masked array keeps its mask.
- `.zarr`: the same for lists and masked arrays; a list of numbers and text stays one (all became
  text), and text keeps zero bytes at its end. Names of Zarr's own files, such as `zarr.json`,
  raise an error before anything is written.
- PDF tables: the error for a missing package names what to install.
- `read_cells`: all cells, also when the `.xlsx` file states a wrong size; in `.xls` files, dates,
  times, true/false and error values like those in `.xlsx`.
- Saving an animated picture as `.gif` leaves your own picture as it was, and works after its file
  is closed (then only the current picture is saved).
- `H5Explorer.load` gives the same values as `load`.

Not tried: a scanned page through `io.tables.read`, network drives, Windows.

## [0.16.10] — 2027-01-01

- **After a failed `.h5` save on a full disk, the next `.h5` save could crash Python; mended.** The
  failed save gave its error as it should, but the next one could end the whole program
  (segmentation fault), and everything not saved yet was lost. Files saved earlier were not harmed.
  The same for `compress_hdf5`. The cause is in HDF5 (HDFGroup/hdf5#6601, h5py/h5py#3049):
  now it is never told of a failed write, and `scitex-io` raises the error itself.
- When a quota was used up, saving one group to an `.h5` file could be tried again for
  about 50 seconds before the error came. Now it comes at once.
- Saving very many small entries to one `.h5` file takes longer: 2,000 entries 0.53 instead of
  0.36 seconds. Large arrays take as long as before.
- Ctrl-C while an `.h5` file is saved now waits until the array being written is done, and then
  stops the save. With `key=` it can also wait until all entries are copied into the file. The
  earlier file is not touched. The same holds for other signals a program handles.
- Not tried: h5py versions other than 3.16.0, network drives, Windows.

## [0.16.9] — 2027-01-01

- Loading a `.parquet` file could stop with an error such as "corrupt file?" when another program
  saved the same file again at that moment. **No data was lost and the file was whole:** loading it
  once more worked. The file was opened twice while it was read, and had been replaced in between.
  Now it is opened once.

## [0.16.8] — 2027-01-01

- A link (`symlink_to=`, `symlink_from_cwd=True`) is moved on in one step. Before, there was no link
  for a moment, and a program that opened it then found no file.

## [0.16.7] — 2027-01-01

- `symlink_to="./data"` makes the folder `./data` if there is none, and collects the links there.
  Before, it made one link called `data`, which every save moved on. This holds for names without
  an ending, and for any name with a slash at the end; `symlink_to="latest.npy"` is a link as before.
  So a new `symlink_to="latest"` is a folder now, also for a `.zarr` store: write `"latest.zarr"` for
  a link to the store. A folder name with a dot needs the slash: `symlink_to="./results_v1.2/"`.
- The CSV beside a picture is linked in that folder, too; before, as `data.csv` beside it.
- Pillow pictures are saved whatever was saved before them. When the first picture of a program was
  saved before `PIL.Image` was loaded, every Pillow picture after it was refused with an error.
- Help page: before 0.16.6, `symlink_to="latest.zarr"` stayed on the first store saved with it.

## [0.16.6] — 2027-01-01

**Please update if you save with `symlink_to=`.** Versions 0.2.12 to 0.16.5 can lose earlier results
there, without an error:

- Two files saved with the same link, such as `symlink_to="latest.npy"`: the second save deleted the
  first **file** and put a link to the second one in its place. The same happened to the CSV beside
  a picture, and with `symlink_to="./data"` if there was no folder `./data` yet.
- A real file at the place of the link was deleted, also in a folder given as `symlink_to=`.

Now only the link changes, never what it points to. A real file, or an earlier `.zarr` store, stays
as it is; no link is made then, and the log says so. To find results that were lost, look for links
among your result files (`find FOLDER -type l`); the content itself is only in a backup.

Also:

- Pictures (`.png`, `.jpg`, `.tif`, `.gif`, `.svg`, `.pdf`) are replaced in one step, too: whoever
  looks at a figure while it is saved again sees the earlier or the new one. Before, there was no
  file for a moment, or half a picture. Not so for figures of figrecipe
  and figures with their own `savefig`, which may write more files beside the picture.
- A picture can be saved without matplotlib; before, the search for separate legends failed.
- If a separate legend cannot be written, the earlier picture stays.
- A picture saved again keeps its access rights (such as 640). Before, it got those of a new file.

## [0.16.5] — 2027-01-01

Please update if several threads or programs save the same file, or if you add to `.zarr` stores.

What could be lost before (0.16.4 and earlier):

- **Groups in a `.zarr` ZIP file**, without an error, when several added groups (`key=`) at once.
- **A whole file:** several saving the same file at once could leave a mix of two saves, and a reader
  could find half a file or none.
- **Whole new arrays:** a failed save into a `.zarr` store (without `key=`) could leave some of the
  new arrays, one of them half written.

What is safe now:

- `.json`, `.yaml`, `.csv`, `.npy`, `.npz`, `.pkl`, `.txt`, `.xlsx`, `.bib` and other files with one
  part are written beside and replaced in one step: everyone sees the earlier or the new file.
- Savers of the same `.zarr` store wait for each other. All groups are kept.
- A `.zarr` save adds nothing before all its arrays are written. A name that exists is refused before
  anything is written. A `.zarr` ZIP file is written whole or not at all.

What changes for you:

- **Saving a `.zarr` can wait:** while another program has locked the folder of the store, the save
  waits until the lock ends. After 10 seconds the log says which folder it waits for.
- The new file keeps the permissions of the earlier one.
- A `.csv` with a second name (hard link) no longer changes under the other name.

What still can happen:

- Pictures, bundles, `.mp4`, adding to a `.csv` or `.bib` file, and savers you registered yourself:
  not yet replaced in one step.
- A `.zarr` save stopped while its arrays are moved in: some of them are there, each of them whole.
- A folder that cannot be locked, as on some network drives: `.zarr` savers are not kept apart.

## [0.16.4] — 2027-01-01

Please update: 0.1.0 to 0.16.3 can lose earlier data. 0.16.3 mended a part only; every fault below
is in 0.16.3, too.

These lost data although the disk was fine (all others: page "Earlier data and failed saves"):

1. `.bib` with `append=True`, and `.CSV` in capital letters with `mode="a"`: look for the earlier
   data in a backup or in the git history.
2. Pictures saved as `.PNG`, `.JPG` and so on in capital letters.
3. `.h5` with `key=`: **keep files that "cannot be opened", the earlier data is still in them.**
   `scitex_io.load("file.h5")` reads them.

### Fixed

- Adding entries to a `.bib` file with `append=True` removed the earlier entries, without an error.
  **Affected: 0.2.12 to 0.16.3**, with a `Paper` or `PaperCollection` from 0.1.0.
- Endings with capital letters: a picture (`.PNG`, `.JPG`, ...) was not written, without an error,
  and an earlier file of that name was removed, as was an earlier `a.NPY`: the new one became
  `a.NPY.npy`. `.XLSX` was refused.
  All are written now. **Affected: 0.2.12 to 0.16.3.**
- Rows added to a `.CSV` file with `mode="a"` removed the earlier rows, without an error.
  **Affected: 0.1.0 to 0.16.3**, with `.csv` in small letters 0.1.0 to 0.8.0.
- What was saved with an ending in capital letters can be loaded, too.
- If a saver writes nothing, the earlier file stays, with a warning.
- Adding to an `.h5` file with `key=` left a file that h5py cannot open, if an array had about
  2000 values or more. The file is now copied, and the complete copy takes its place: the disk
  holds it twice for a moment. **Affected: 0.12.0 to 0.16.3** (tried with h5py 3.16, HDF5 2.0).
- A `.jpg` saved on a full disk replaced the earlier picture by half a picture, without an error.
  **Affected: 0.16.3 and earlier, first version not checked.**
- `compress_hdf5` could end without an error on a full disk, with values missing. Now it fails, and
  an earlier file of that name is kept.
  **Affected: 0.16.3 and earlier, first version not checked.**
- `bundle.copy(..., overwrite=True)` deleted the earlier bundle first. It was lost if the copy
  failed, and always if a bundle was copied onto itself. **Affected: 0.2.21 to 0.16.3.**
- Saving a figure bundle as `name.figure.zip` deleted a folder `name.figure` beside it, without
  a message. **Affected: 0.2.21 to 0.16.3.**
- Saving a figure again with its own panel as the source lost the panel.
  **Affected: 0.16.3 and earlier, first version not checked.**
- `bundle.unpack` ignored the name of the target folder. Files of an archive without a top
  folder landed in the folder above, over files of the same name there. It also wrote through
  links in the target folder into files outside.
  **Affected: 0.2.21 or earlier, to 0.16.3.**
- `cache` gives the earlier values back if the new ones cannot be stored.
  **Affected: 0.1.0 to 0.16.3.**
- `embed_metadata` gives the earlier picture back if it fails, for example on a full disk.
  **Affected: 0.16.3 and earlier, first version not checked.**
- `migrate_h5_to_zarr(..., overwrite=True)` gives the earlier store back if it fails. A conversion
  that fails leaves no half store. On a full disk it filled arrays with zeros and reported success;
  now it raises. **Affected: 0.16.3 and earlier, first version not checked.**
- Saving to `.zarr` with `key=` gives the earlier group back if it fails, and a key with `..` is
  refused. **Affected: 0.16.3 and earlier, first version not checked.**
- Saving with `key=` to an existing Zarr store in a ZIP file (`store_type="zip"`) keeps the other
  groups; up to now they were thrown away.
  **Affected: 0.2.21 or earlier, to 0.16.3.**
- A group added to a `.zarr` store with consolidated metadata can be read at once.
- Saving to a `.zarr` store that cannot be opened is an error; up to now the store was emptied.
  **Affected: 0.16.3 and earlier, first version not checked.**
- Replaced bundle archives keep their permissions; a private one became readable for others.
- Replaced `.h5` files keep their permissions, too.

### Known faults

- On a full disk, h5py 3.16 can crash Python itself while an `.h5` file is written. The earlier
  file is kept; a hidden `.<name>.<random>.tmp` can stay beside it.
- If a save fails and there was no earlier file, half a new file can stay.
- Several threads or programs saving the same file at once can leave a file mixed from two saves
  (seen with `.json`; 0.16.1 and 0.16.3, too).
- Rows added to a CSV with `mode="a"`: after a failure the last row can be cut short. The earlier
  rows are kept.
- `bundle.unpack` into a folder that exists replaces its files one by one. If it is broken off in
  between, some files are new and some are the earlier ones; none is cut short.
- If saving to `.zarr` without `key=` fails, a half-written new array can stay in the store. The
  arrays that were there before are kept. Look at the store after an error before you use it.
- Groups can be added to a store of Zarr format 2 with `compressor=None` only.

## [0.16.3] — 2026-12-31

The versions 0.16.2 and 0.16.3 are one release; 0.16.2 was not published.

### Fixed

- A save that fails gives the earlier file back. Up to now the earlier file was removed first, so
  that an error (a value that JSON cannot hold, a missing Excel engine) left no file or half a
  file. While a file is being written, the disk holds the earlier one, too. Rows added to a CSV
  with `mode="a"` are written as before, without a copy.
  **Affected: 0.1.0 to 0.16.1.** Up to 0.2.19 a failed save raised no error; it logged a message
  and returned `False`.
- `save(obj, "name.json")` in a script no longer deletes a file or link `name.json` of your own in
  the working folder. With `symlink_from_cwd=True`, a real file there stays, and a warning says that
  no link was made; up to now the link replaced it. **Affected: 0.2.12 to 0.16.1.**
- `.xls` is no longer listed as a format to save in. Saving it always failed (`No engine for
  filetype`); the message now says to use `.xlsx`. Loading `.xls` is unchanged.
- `ZipBundle` saves a bundle also when the system's temporary folder is on another disk. Up to now
  this stopped with `Invalid cross-device link`. `zip_directory` no longer removes the old archive
  before the new one is complete. A missing target folder is reported on opening, not after the work.
- Loading Markdown and `scitex_io.path.find_the_git_root_dir` work after a plain
  `pip install scitex-io`. Libraries they need were not declared.
- `scitex-io load-configs --json` prints only JSON on standard output, and errors in the
  YAML files appear as a short message instead of a traceback.
- `scitex-io docs list` and `docs get` show the documentation bundled with the package.
- `scitex-io list-python-apis` lists the public names only, with `*`, `**` and `/` in the
  signatures and no color codes in the JSON.
- `scitex-io mcp install` shows a client configuration that starts the installed command.
- The MCP tool `io_save` returns the path where the file was written, not the requested one.
- The bundled guide to `glob` has examples that run as written.
- Links and pictures in the README work outside GitHub too, for example on PyPI.
- These examples run as printed: the first steps and custom formats in the README and the
  Sphinx quickstart, the Sphinx examples page, and the complete examples in the bundled
  guides (first steps, Python API, saving, configuration, metadata, cache, formats, paths,
  provenance and custom formats).
- The documentation names Python 3.11 as the oldest version, as the package does, and
  the EXIF field in which JPEG metadata are stored.
- `examples/00_run_all.sh` runs the example scripts in a folder of their own.
  The example scripts need `scitex` for `@stx.session`; they now say so.
- The bundled HTML documentation is that of this version, with its logo, icons and fonts.
- The results in `examples/*_out` are those of the present example scripts.

### Changed

- `load_configs(IS_DEBUG=False)` and `scitex-io load-configs --no-debug` now turn debug
  mode off even if `IS_DEBUG.yaml` says `true` or the environment has `CI=True`.
  Earlier versions ignored the `False` and used the `DEBUG_` values.
  **Who has to look at old results:** anyone who passed `False` with either of them set.
- `scitex-io load-configs -d DIR` reports an error if the directory does not exist.
- `scitex-io mcp doctor` checks that the server can be imported and exits with status 1
  if a check fails. Its messages no longer repeat raw settings values.
- `scitex-io mcp start` says that it serves over standard input/output. `--host` and
  `--port` never had an effect; they are still accepted, with a warning.
- `markdown` and `GitPython` are installed with the package. `html2text` is not: it comes
  with the new extra `pip install 'scitex-io[markdown]'`. Without it, a `.md` file loads as
  it is written, with a warning; with it, the result is as before.
- New `style="html2text"` for `.md` files: the same conversion as the default, but an error
  that names the extra if `html2text` is missing.

### Added

- A bundled guide to custom formats, `scitex-io skills get 18_custom-formats`, and a page on
  the Claude Code hook in `docs/`.

## [0.16.1] — 2026-12-31

### Changed

- Loading JSON now raises `ValueError` for numeric literals that overflow to infinity
  (for example, `1e309`) or for nonzero literals that underflow to zero (for example,
  `1e-400`). Earlier versions silently returned infinity or zero in these cases.
  The error includes the source path.

### Fixed

- YAML loading with `lower=True` reports collisions between keys that lowercase to
  the same spelling. It preserves non-string keys and accepts empty documents,
  scalars, and sequences.
- SQLite files ending in `.sqlite` use the same optional `scitex-db` provider as
  `.db` files.

## [0.16.0] — 2026-12-25

### Changed
- **`load_configs` refuses `FLAG: no`.** An unquoted `yes`, `no`, `on` or `off` as the value of a key
  is text since 0.12.0, and `if CONFIG.X.FLAG:` takes any text for true, so `no` switched a thing on.
  There was only a warning. Now `load_configs` raises `ConfigLoadError` with file, line and key: write
  `true` or `false`, or quotes if the word is meant (`COUNTRY: "NO"`).
  **Who has to look at old results:** anyone who loaded such a config with 0.12.0 to 0.15.0. With
  0.11.1 and earlier `no` was false.
  Words in a list (`[NO, SE]`) and `load` itself are as before: text, with a warning.

### Changed
- Saving a pandas Series as JSON warns when its row names are more than 0, 1, 2, ...: the file has
  only the values, as before. `series.to_frame()` or `series.to_dict()` keeps the names. Look at
  JSON files made from `value_counts()`, `groupby(...)` or a filtered column: the numbers are right,
  but nothing in the file says which row each belongs to.

### Changed
- `glob` and `parse_glob`: patterns are read as text.

### Fixed
- **Bundles can be saved with the default settings.** Until 0.15.0 `Bundle(path, create=True,
  kind=...).save()` ended with an error for every kind of bundle, and so did saving a loaded one and
  `from_matplotlib`. No file has to be saved again: what could be written, with `validate=False,
  render=False`, is complete.
  - `save` now writes `manifest.json`. A bundle without one is still read and can be saved again.
  - A table or image bundle without its data is saved with a warning that names the missing file.
    `validate()` still calls it an error, and so does `save(validation_level="strict")`.
- **`Bundle.save(other_path)` takes the data and the children of the bundle along.** With
  `validate=False, render=False` it wrote the new bundle without them and said nothing. Whoever saved
  a loaded bundle to another path in this way should save it again from the first one.
  - If another bundle is at that path, `save` raises `FileExistsError` and changes nothing. Files that
    belong to no bundle stay there.
- A bundle whose saving was interrupted is recognized. A `.zip` is replaced in one step; in a folder
  `canonical/spec.json` and `manifest.json` are written last, and `Bundle(path)` raises
  `BundleNotFoundError` without the first (before: a bundle without content).
- `Bundle.load_children` gives only the children the bundle names, not those left in the same folder by
  an older bundle.
- **A new bundle no longer takes the data of an older one at the same path for its own.**
  `Bundle(path, create=True).save()` over another bundle leaves its payload files there and now names
  those that were not written again. Such a file is not drawn, not copied to another path, and does not
  count as data: a new table without data is reported as one. Nothing is refused or deleted,
  also when the new bundle is of another kind (before: `Type mismatch`).
  `save()` draws it anew instead of keeping the picture of an older `from_matplotlib` bundle.
- Saving a bundle made by `from_matplotlib` again keeps the pictures of the original figure and says
  so: `Bundle.render` draws lines only.
- Pictures of bundles are drawn with matplotlib in the size of the bundle; figrecipe is not needed.
  Bundles other than statistics can be saved without scitex-stats.
- `embed_child(..., validate=True)` refused every child, also a valid one.

### Changed
- `scitex_io.bundle.load` on a table, text, shape, image or statistics folder written by
  `Bundle.save` says to open it with `Bundle(path)`.

## [0.15.0] — 2026-12-25

### Fixed
- **Save again: every bundle of statistical results (`payload/stats.json`) written with
  `save_stats` of scitex-stats up to 1.5.3, or with `test_result_to_stats` of scitex-io up to
  0.14.0.** A value the conversion did not find was stored as p = 1.0, statistic 0 or "not
  significant". It did not find the p-value of the tests of scitex-stats, which is named `pvalue`.
  - Which files: `load_stats` now warns when a result has p = 1.0, statistic 0 and no name of the
    statistic. It cannot see a file in which only the p-value was made up: check every p of exactly
    1.0 that stands beside another statistic.
  - Not affected: `.stats.zip` files written with `scitex_io.save`; they hold what they were given.
  - Now a value that is absent is stored as missing. After a correction for several tests the bundle
    holds both p-values and the verdict of the corrected one.
- `scitex_io.bundle.kinds._stats.save_stats` and `load_stats` work. Until 0.14.0 both ended with an
  error, so `save_stats` wrote no wrong file.

### Changed
- These functions now call scitex-stats and hold no conversion of their own. They need scitex-stats
  1.6.0 and refuse an older one. New extra: `pip install 'scitex-io[stats]'`.

## [0.14.0] — 2026-12-25

### Added
- `scitex-io list-reading-changes --count-only` prints numbers only: files compared, files with a
  difference, places by kind, files not compared by kind of reason, folders skipped, HDF5 files. It
  names no file, folder, key, column or value, also not in `--json`, warnings or errors, so the
  result can be shown to somebody who may not see the files. Also `count_only=True` in
  `scitex_io.list_reading_changes` and in the MCP tool `io_list_reading_changes`.
- `list-reading-changes`: every entry in `not_checked` has a `kind` beside its `reason`.
- The documentation says which versions `list-reading-changes` was compared with: 0.9.1 and 0.11.1
  read these files in the same way, so its result also holds for results made with 0.9.1. It also
  names one more thing it cannot see: data changed in memory and loaded again, before 0.11.1.

### Fixed
- `list-reading-changes` stopped with an error at a folder that may not be read and at a file whose
  name is not UTF-8. Now the first is named as not compared, and the second is read.
- `list-reading-changes --json` on an `.xls` file could print a warning of the library that reads it
  before the JSON.

## [0.13.0] — 2026-12-25

### Added
- `scitex-io list-reading-changes PATHS` lists what `load` reads differently since 0.12.0 in the
  YAML, CSV, TSV, Excel and text files of a folder: file, line, key or column, old and new value. It
  also lists table cells that hold only a few values of a long array, and says what it cannot see.
  It only reads. Exit code 0: nothing found, 1: something found, 2: wrong call. Also as
  `scitex_io.list_reading_changes` and as the MCP tool `io_list_reading_changes`.

## [0.12.0] — 2026-12-25

Many of these repairs concern old results and old files; each says whose.

### Fixed
- **Lost data in HDF5 files, since 0.1.0 (the first release):** what HDF5 has no type for was left
  out of the file, with only a warning in the log, while `save` reported success. This concerned a
  table with a text column (the whole table was missing), arrays of text, dates or Python objects,
  and dicts with integer keys. Now such data is stored and comes back from `load`; what cannot be
  stored at all, such as a function, raises `ValueError`.
  **Who has to look at old files:** anyone who saved such data as `.h5` or `.hdf5`. The missing part
  is not in the file; save it again from its source.
- **Old results kept, since 0.1.0:** a second `save(..., "x.h5", key="g")` wrote nothing and said
  nothing, so the file kept what was saved first. Now it replaces what is under `g`.
  **Who has to look at old files:** anyone who ran such a save again on an existing file, for
  example after a script was corrected. The file holds the first result; run the save again.
- **Lost files, since 0.1.0:** `save(obj, "x.h5")` deleted an existing `x.h5` before it wrote the new
  one, so a save that failed also lost the earlier data. Now a save that fails because something
  cannot be stored leaves the file exactly as it was, with or without `key`. The old file
  stays in place until the new one is whole; until then both need disk space.
- **YAML did not give back what was saved, since 0.1.0:** files are written by YAML 1.2 and were read
  by YAML 1.1. `1e-05` and `1e+20` came back as text, `"NO"` as `False`, `"12:30"` as 750 and a key
  `"on"` as `True`, in `load`, `load_configs` and `CONFIG` alike. Now they are read by YAML 1.2, with
  the library that writes them.
  **Who has to look at old results:** anyone whose YAML files hold a number such as `1e-05` (with an
  exponent and no point), an unquoted `yes`, `no`, `on` or `off` meant as text, or a time such as
  `12:30`. The files are right; what was read from them was not.
- **Names and data did not belong together, since 0.1.0:** `glob("f*.csv")` gives f1, f2, f10, but
  `load("f*.csv")` gave the data in the order f1, f10, f2. Now the order and the files are the same,
  also for `**`, which `load` took for a single `*`.
  **Who has to look at old results:** anyone who paired the two, as in `zip(glob(p), load(p))`, or
  counted on natural order from `load`, with files numbered without leading zeros past 9.
- **Groups disappeared, since 0.1.0:** the texts `None`, `NA`, `null`, `N/A` and others of this kind in
  a `.csv`, `.tsv` or Excel file were loaded as missing values, so a control group named "None" was
  dropped by `groupby` without a word. Now only the empty cell, `NaN` and `nan` are missing. (Before
  0.2.2 only `.csv` is concerned; the other two could not be loaded.)
  **Who has to look at old results:** anyone who loaded a table in which such a word is a name.
- **Columns were lost, since 0.1.0:** `load` of a `.csv` removed every column without a title and every
  column whose title begins with "Unnamed". Now it removes only a first column without a title that
  counts the rows (0, 1, 2, ...), which `DataFrame.to_csv` writes by default.
  **Who has to look at old results:** anyone whose CSV files have such columns. The files are right.
- **Values were lost, since 0.1.0:** a list with arrays in it was saved to CSV with each array as the
  text of one cell, and an array of more than 1000 values as `[0. 1. 2. ... 1998. 1999.]`, without
  the values in between; the same for such an array in a cell of a table, in CSV and Excel. Now a list
  with arrays or Series in it raises `ValueError`, and so does a table with an array of more than 1000
  values in a cell.
  **Who has to look at old files:** anyone who saved arrays in this way as `.csv` or Excel: search the
  files for `...`. The values that are left out are not in the file.
- **Row names were left out, since 0.1.0:** saving a table to `.csv`, Excel or `.json` dropped its index
  without a word, so the result of `df.groupby("group").mean()` was saved without its groups. Now the
  index is written, unless it is a plain 0, 1, 2, ... without a title; then the file is as before.
  **Who has to look at old files:** anyone who saved a table with names in its index. The names are not
  in the file.
- **Columns were lost, since 0.1.0:** of two columns with the same name only the later one was saved to
  JSON and YAML; in YAML also only the later one of two rows with the same name. Now this raises
  `ValueError`. **Who has to look at old files:** anyone who saved such a table; the earlier column is
  not in the file.
- **Debug values were ignored, since 0.1.0:** with debug on, `DEBUG_NET` replaces `NET`, but when `NET`
  was a mapping and stood after `DEBUG_NET` in the file, the normal values came back. Now the order
  does not matter. **Who has to look at old results:** nobody for results of normal runs; a debug run
  of such a config used the normal values.
- **Japanese text files were read as nonsense, since 0.1.0:** a text file in Shift-JIS or EUC-JP was
  read as Latin-1, without a word. Now both are recognized, `load(path, encoding=...)` sets the
  encoding, and a warning names the encoding of every file that is not UTF-8.
  **Who has to look at old results:** anyone who loaded Japanese `.txt`, `.log` or similar files that are
  not UTF-8. The files are right.

### Changed
- **YAML: unquoted `yes`, `no`, `on` and `off` are text now, not true or false.** `if CONFIG.X.FLAG:`
  is then true for `no` as well. One warning per file names line, key and word; write `true` or
  `false`. `load_configs` refuses text for `IS_DEBUG`. There is no setting for the old way.
- `load` with a pattern returns the files in natural order (1, 2, 10), no longer in text order.
- CSV, TSV, Excel: a column of numbers in which `NA`, `N/A`, `None` or `null` stands for a missing
  value (R writes `NA`) is loaded as text now. Give `load(path, keep_default_na=True)`, or
  `na_values=["NA"]`, for such files.
- CSV: columns without a title are loaded as `Unnamed: <number>`, as pandas names them. Code that
  counts columns by position may see more of them than before.
- CSV: a list with arrays or Series in it raises `ValueError`, also when they are short.
- Tables whose index has a title or is not 0, 1, 2, ... get one more column (one for each level) at the
  front in CSV and Excel, and one more list in JSON. This is also so for the numbers left after
  filtering or sorting. `save(..., index=False)` leaves them out of CSV and Excel;
  `df.reset_index(drop=True)` works for all. Without a title, `load` names the column `Unnamed: 0`; in
  JSON it is `index`. The index of a Series is still left out of JSON.
- YAML: `1e-05` and `1e5` are numbers (were text), `010` is 10 (was 8; write `0o10`), `09` is 9 (was
  text), `12:30` is text (was 750), and a file that has the same key twice in one mapping raises
  `yaml.YAMLError` (the last one won before). `save` puts quotes around the text `yes`, `no`, `on` and
  `off`, so that YAML 1.1 readers get it right too.
- **`load` has no cache any more:** it reads the file every time. A cache that is safe has to hand
  out copies, and a copy takes as long as reading: for a 100 MB `.npy` file already in the memory of
  the system, a load from the cache of 0.11.1 took 512 ms and `numpy.load` 447 ms on a busy machine
  (39-61 ms and 53-80 ms at a quieter time), while the first load took twice as long. Without the
  cache every load takes as long as `numpy.load` (442 and 462 ms). From a slow disk or network,
  loading the same file again now takes the time of reading it; keep the array in a variable.
- The argument `cache=` and `configure_cache`, `get_cache_info` and `clear_load_cache` still work
  but have no effect. The first use in a process gives one `DeprecationWarning`.
- A loader you register for `.npy` or `.npz` is now used; before, only with `cache=False`.
- HDF5: `override` is `True` by default. The whole content of the key is replaced, not merged with
  what was there. `override=False` raises `ValueError` when the key exists, instead of doing nothing.
- HDF5: keys that are not text are stored as text, so `{1: x}` comes back as `{"1": x}`. Two keys
  that are the same as text, such as `1` and `"1"`, raise `ValueError`.

## [0.11.1] — 2026-12-25

### Fixed
- **Wrong data, since 0.1.0 (the first release):** loading the same `.npy` file twice in one
  process gave the same array object both times. After `x = load("a.npy"); x -= x.mean()`, the
  next `load("a.npy")` returned the changed numbers, not those in the file, and said nothing.
  The same held for `.npz` files with a single unnamed array, and for objects that were still in
  use, such as a scikit-learn model from a `.pkl` file or a PIL image. Now every `load` returns
  what is in the file. The files themselves were never changed.
  **Who has to look at old results:** anyone whose program loads one such file more than once in
  the same process and changes the loaded data in place (`x -= ...`, `x[mask] = ...`,
  `np.log(x, out=x)`, `model.fit(...)`). Run it again. Programs that load each file once, or never
  change loaded data in place, or use `cache=False`, gave right results.
- An `.npz` file with named arrays could not be read again after the first one was closed.
- `load("a.npy", mmap_mode="r")`, `allow_pickle=False` and every other argument for
  `numpy.load` were ignored without a word unless `cache=False` was given. Now a call with such
  arguments goes past the cache and hands them to NumPy.

### Changed
- `load` of a `.npy` file copies the array, on the first call and on every repeated one. That
  takes time in proportion to its size; before, a repeated call took none. The cache holds up
  to 16 arrays beside the copies, so memory can double for large files; `cache=False` avoids it.
- Objects other than arrays, `.npz` files with named arrays, and arrays of Python objects are
  no longer cached: they are read from the file each time.

## [0.11.0] — 2026-12-25

### Added
- `scitex_io.register_info()` returns how to add a format of your own, with examples to copy;
  before, only the MCP tool `io_register_info` did.

### Fixed
- A function whose optional library is not installed (`compress_hdf5`, `migrate_h5_to_zarr`,
  ... without `h5py`) was `None`, and calling it said `'NoneType' object is not callable`.
  Now the call says which library is missing.
- Figure bundles: a composite figure with embedded figures, the traces of line, bar and scatter plots, and
  `validate_figure_json` stopped with `ModuleNotFoundError`; they imported from modules' former places.

### Changed
- The tests of a release run on GitHub's machines, with the same driver and private PostgreSQL
  as before. The package is still built on our own machines, and only after every test passed.

## [0.10.0] — 2026-12-25

### Added
- `load("x.jpeg")` works like `load("x.jpg")`; `.jpeg` could be saved but not loaded.
- MCP tools `io_migrate_h5_to_zarr`, `io_migrate_h5_to_zarr_batch`, `io_compress_hdf5` and
  `io_read_cells`.

### Changed
- `has_h5_key` never changes the file any more. When reading failed, it deleted the entry it
  was asked about, by default and also through the MCP tool `io_has_h5_key`; a file that is
  still being written can fail in the same way. Now a file that cannot be read, or is still
  locked after the retries, raises `OSError`; `False` means the key is not there.
  `action_on_corrupted="delete"` still deletes, for a caller who asks for it, and
  `"ignore"` answers `False`.

### Fixed
- `scitex_io.path`, `mv_to_tmp`, `migrate_h5_to_zarr` and `migrate_h5_to_zarr_batch` were
  always `None`: the lazy imports pointed at wrong names.
- `save(obj, 'f"run_{epoch}.csv"')` raised `KeyError`, and `use_caller_path=False` wrote into
  the installed scitex-dev package: both took a decorator for the calling script.
- `scitex-io show-info` counted 0 formats; `scitex-io --json <command>` ignored `--json`.
- Skill pages, README, docs and docstrings: statements that did not match the code (load types
  per format, cache, `{a,b}` in `glob`, case collisions in `load_configs`, PDF metadata,
  environment variables, `use_caller_path`, linter aliases).
- `scitex-io skills install` put the skills into the old folder
  `~/.scitex/dev/skills/`. It now puts them into
  `~/.scitex/skills/io/public/` and links them into `~/.agents/skills/`
  (read by Codex) and `~/.claude/skills/`. The old folder is used only with a
  scitex-dev older than 0.70.
- `scitex-io` names what is missing when a command of scitex-dev (`docs`, shell completion)
  cannot be imported. The command was left out without a word.

## [0.9.1] — 2026-12-24

### Fixed
- `flush()` flushes stdout and stderr only. It also called `os.sync()`, which writes back the
  unwritten data of the whole machine and waits for it: on a busy host a script could stand
  still for minutes, and every call added load for everybody else. Sessions of scitex-session
  before 0.8.1 call it at every start.
- `ZarrExplorer.show()` prints the compression and the stored size of an array. With recent
  zarr versions it printed `compressor=None` and, for the size, the name of a function.

## [0.9.0] — 2026-12-23

### Added
- `read_cells("release.xlsx")` reads a spreadsheet (`.xlsx`, `.xls`) cell by cell with what
  a DataFrame drops: the A1 place (`cell.ref`) and the text a reader sees (`cell.printed`:
  `1,517,761`, `▲0.3`, `1.2%`). For work that has to show where a number came from. A form
  that cannot be known is empty, never guessed.

## [0.8.1] — 2026-12-22

### Fixed
- `save(obj, "x.csv")` always writes. It used to skip the write when the new table and the
  existing file PRINTED alike, and pandas prints about six significant digits: a value that
  changed beyond that (0.12345678 to 0.12345699), or a second save with another `sep=`, was
  dropped without a message and the old file stayed. **If a CSV was saved again over an
  existing one with an earlier version, delete it and re-run the script that writes it.**

## [0.8.0] — 2026-12-22

### Added
- `load(pdf, mode="tables", ocr=True)` reads tables on image-only pages.
  A page whose text layer is empty is rendered at `ocr_dpi` (default 300)
  and read by `scitex_cv.read_tables` (CPU ONNX; optional `vlm=` fallback,
  `ocr_engine=` to choose). Before, `mode="tables"` returned only the
  picture frame of a scanned page as a "table". The return shape is
  unchanged: `Dict[page, List[DataFrame]]` (#220).
- Every table DataFrame carries `attrs["page"]`, `attrs["bbox"]` (PDF
  points) and `attrs["method"]`; OCR tables add `bbox_px`, `dpi`, `ok`,
  `warnings`, `notes` and `html`.
- `mode="tables"` takes `numeric=True` to turn cells that are exactly one
  printed number into floats (via `scitex_cv.parse_number`: full-width
  digits, thousands commas, `△`/`▲` negatives). Default: strings as printed.
- `ocr=True` and `numeric=True` need `pip install 'scitex-cv[tables]>=0.5.0'`;
  `ocr=True` also needs `scitex-cv models fetch` once. Without them, everything
  else works as before.

### Fixed
- Linter: the scitex-io rules (STX-IO001-IO019, STX-PA001/002/003/005,
  STX-I003) no longer carry `requires="scitex"`, so they fire whenever
  scitex-io is installed. Before, the scitex-dev engine dropped every one of
  these findings unless the `scitex` umbrella was importable, so a standalone
  `pip install scitex-io` got no IO lint at all. **Behaviour change:**
  environments without the umbrella now see these findings. The test
  conftest that faked the umbrella as available is removed; a new test lints
  a real file in a `python -I` child where `import scitex` is impossible.
  To silence a finding, add `# stx-allow: STX-IO002  (reason: ...)` to its
  line, or put `disable = ["STX-IO002"]` under `[tool.scitex-dev.linter]` in
  `pyproject.toml` (#213).

### Changed
- README follows the SciTeX template and has an ecosystem section (#209); it
  uses the round SciTeX icon (#215) and names the Four Freedoms for
  Scientific Research (#217).
- The docs use the current CLI command names, such as `show-info` and
  `load-configs` (#214).
- The `dev` extra accepts newer scitex-clew versions, from 0.21.0 (#216).

## [0.7.2] — 2026-12-03

### Fixed
- BibTeX load -> save is now byte-identical for field values. The loader
  returns each value as BibTeX source, verbatim: it no longer rewrites `--` to
  an en dash (which corrupted page ranges such as `pages = {1--10}`, and was
  applied before `---` so an em dash was unreachable), `~` to a space, or
  `\&` `\%` `\$` `\#` `\_` to bare characters. **Behaviour change:** callers
  that relied on the partial unescape now receive the TeX source.
- BibTeX saver: only a bare `&`, `%` or `#` in a text field is escaped, and an
  already escaped one is left alone, so saving loaded source does not double
  escape it (`\&` stayed `\&`, not `\\&`). Inline math (`$x_i$`) and `_` are no
  longer escaped. Identifier fields (`url`, `doi`, `eprint`, `file`, `pdf`)
  are written as given, so `%20` and `_` in a URL survive.

## [0.7.1] — 2026-12-03

### Fixed
- BibTeX loader: a braced field value nested more than one level deep (e.g.
  `title={{XScientist}: with {\em nested {RNA} groups}}`) was silently dropped,
  because the field regex matched only one level of nesting. Values are now
  read by brace-depth scanning to any depth, honouring `\{`/`\}` escapes.
- BibTeX loader: `\{` and `\}` are no longer unescaped to bare `{` / `}`. A bare
  brace is a BibTeX grouping brace, so the old rewrite turned a literal brace
  into case protection. Braces now stay as BibTeX source, as `{DNA}` already did.

## [0.7.0] — 2026-11-19

### Added
- **Linter: `STX-I003` (`import pickle`) and `STX-S007` (`load_configs()` naming) now owned and emitted by scitex-io** (moved from the
  scitex-dev engine, which yields it to this plugin). Same ids, severities,
  messages and gates, so findings are unchanged; proven identical with
  `scitex-dev linter fingerprint` on the SciTeX examples corpus. Requires
  `scitex-dev>=0.65.0`.

## [0.6.2] — 2026-11-18

Ships the 0.6.1 changes below (0.6.1 was tagged but never published).

### Fixed
- Test-only: the headless-notebook tests give their kernels a private
  `$TMPDIR` / `$JUPYTER_RUNTIME_DIR`. jupyter_client sets the sticky bit on
  the directory that holds a kernel's connection file, which turned the
  release driver's owned scratch root from mode 700 into 1700, and the driver
  then refused to clean it up. That failed the `v0.6.1` tag workflow before
  build, so 0.6.1 was never published. 0.6.2 ships the 0.6.1 changes.
- `save_optuna_study_as_csv_and_pngs` called before anything else touched
  the `scitex_io` public API failed with "No save handler registered for
  '.csv'". It now goes through the public `save`, which registers the
  built-in handlers.

## [0.6.1] — 2026-11-18 (tagged, not published)

### Fixed
- Notebooks executed headless (`jupyter nbconvert --execute`, `papermill`,
  `jupyter execute`, nbclient scripts) now save relative paths to
  `<notebook dir>/<stem>_out/` instead of `<cwd>/notebook_out/`. The notebook
  is resolved by the new `scitex_io._notebook.resolve_notebook`, with the same
  order as scitex-session 0.4.0: `$SCITEX_NOTEBOOK_PATH` > `__vsc_ipynb_file__`
  > `__session__` / `$JPY_SESSION_NAME` > a `.ipynb` on the launching
  process's command line that contains the running cell > a Jupyter-server
  query. The kernel's own `sys.argv` (never the notebook) and the
  non-standard `__notebook__` / optional `ipynbname` probes are no longer
  consulted. Shared conformance vectors
  (`tests/scitex_io/conformance/notebook-path-vectors.json`) are kept
  byte-identical with scitex-session. The fallback WARNING now names the
  sources tried (#197).

### Changed
- New runtime dependency `scitex-context>=0.1.4` (pure stdlib) for the
  Jupyter-server query.

## [0.6.0] — 2026-11-17

### Added
- `save(obj, path, derived_from=[...])`: declare the inputs an output was
  computed from (file paths, or objects returned by `load()` -- resolved to
  their source file through a weakref identity registry). Forwarded to
  post-save observers as realpaths in `kwargs["derived_from"]` for the
  primary and every sidecar; scitex-clew uses it for `slice(level=2)`.
  Never inferred; unresolvable items raise before anything is written (#192).

### Fixed
- Provenance capture gap: the public convenience savers (`save_text`,
  `save_image`, `save_mp4`, `save_listed_dfs_as_csv`,
  `save_listed_scalars_as_csv`, and every `scitex_io._save_modules.save_<fmt>`)
  resolved to raw format handlers and never fired the post-save hook, so a
  file written with `stx.io.save_text(text, "/abs/REPORT.md")` under
  `@stx.session` was not recorded by scitex-clew. They now capture their
  writes like `save()` and fire the hook once per written file with its
  realpath, for relative and absolute paths alike; `track=` /
  `derived_from=` are honoured. Where they write is unchanged (#193).
- `save()` failure report no longer raises `UnboundLocalError` (masking the
  real error) when the failure happens before path resolution (#192).

### Changed
- The generated Sphinx HTML (`docs/sphinx/_build`) is no longer tracked; CI
  and Read the Docs build it (#191).

## [0.5.0] — 2026-11-16

### Added
- Linter: own the raw-file-I/O rules that keep research scripts on
  `stx.io` (provenance). `RawIOChecker` emits STX-PA002 (bare `open()` /
  `io.open` / `codecs.open`, moved from the scitex-dev engine and now also
  caught in helpers above `main`), STX-IO016 (pathlib write), STX-IO017
  (pathlib read), STX-IO018 (`shutil.copy/copy2/copyfile/copytree/move`) and
  STX-IO019 (`os.rename/replace/remove/unlink`, `Path.rename/replace/unlink`
  on a data path). These carry `scope="research-script"`, which scitex-dev
  applies: research scripts only, never tests or library code. The plugin
  declares the `raw-io` capability scitex-dev requires for research projects.
- Linter: PIL `img.save(path)` -> STX-IO012; `np.fromfile` -> IO002,
  `arr.tofile` -> IO001, `pd.ExcelWriter` -> IO004; `scipy.io.savemat/loadmat`
  under any alias -> IO011; bare calls of from-imported readers/writers get
  the same rule as the attribute form.
- Requires `scitex-dev>=0.63.0` (`Rule.scope` plugin SPI).

### Fixed
- Linter: STX-IO014 read the extension registry through a wrong relative
  import, so a hard-coded fallback list ALWAYS ran — `.parquet`, `.feather`
  and user-registered extensions were reported as unknown. The live registry
  is now used and a broken registry fails loudly.
- Observers: provenance loss is loud. A raising post-save/post-load hook is
  counted and WARNed once per (kind, hook, error) instead of being logged at
  debug level; `SCITEX_IO_STRICT_PROVENANCE=1` raises `ProvenanceError`.
  New public API: `observer_failures()`, `reset_observer_failures()`,
  `provenance_scope()`, `ProvenanceError`. Glob loads fire one post-load hook
  per matched file, and `save()` fires a post-save hook for every file it
  writes (CSV/legend sidecars, figrecipe recipe files). Missing outputs and
  failed sidecar scans are reported as provenance loss (#188).

## [0.4.3] — 2026-11-08

### Fixed
- Preserve untouched ZIP members, their metadata and archive comments when
  updating a `ZipBundle` in append mode. Repeated writes commit the final value
  once; failed transactions discard pending archives and preserve the original.

## [0.4.2] — 2026-10-03

### Fixed
- Preserve valid YAML for nested mappings and sequences by reserving space for the sequence dash and separator. Mapping and sequence indentation stay unchanged; path conversion and the safe loader retain their existing behavior.

## [0.4.0] — 2026-07-18

### Added
- **`STX-IO015` linter rule — raw sqlite detection.** Flags raw
  `sqlite3.connect(...)`, so SQLite IO that bypasses `stx.io` is caught
  rather than silently breaking provenance. The rule is `category=io`,
  so in research projects it inherits the existing error-promotion and
  the blocking pre-save lint hook — i.e. it ERRORS and blocks the save.
  (Incident 2026-07-05: boundary PAC scripts used raw `sqlite3.connect`
  + `to_csv`, bypassing `stx.io`, so clew recorded no data edges.)
- **`iter_io_bypass_targets()`** — exposes the STX-IO rule registry as
  module+attr pairs so callers can enumerate IO-bypass targets without
  parsing the AST-shaped `call_rules` mapping.
- **OCR for image-only PDFs** — `ocr=` option on the PDF loader, backed
  by `scitex_cv`.

### Changed
- **Linter modules grouped into the `scitex_io._linter` subpackage**
  (`plugin.py`, `ext_checker.py`, `rules.py`, plus an `__init__`
  re-exporting `get_plugin` / `iter_io_bypass_targets`), replacing the
  flat `_linter_*.py` cluster. The plugin entry point is now
  `scitex_io._linter.plugin:get_plugin`. (PS-108 src-prefix-cluster)
- CI migrated to the shared `scitex-ai/.github` reusable workflows.

### Fixed
- **Load cache invalidated on save** — a same-size overwrite no longer
  serves a stale cached object.
- **`scitex_io.observers` auto-activates on import**, so provenance
  observers are registered without an explicit opt-in call.

## [0.3.3] — 2026-06-27

### Fixed
- **`save()` never creates self-referential symlinks.** When the save
  target already resolved to the cwd-relative location (the common
  `save(obj, "./out/x.png", symlink_from_cwd=True)` case), `ln -sfr`
  collapsed the relative target to the file's own basename, producing an
  `x.png -> x.png` self-loop that replaced the real artefact and crashed
  any reader doing `Path.resolve()`. Both `_symlink` and `_symlink_to`
  now refuse a link whose target resolves to the link itself — checked
  before any `rm`, so the saved file survives. Legitimate cross-directory
  links are unaffected.

## [0.3.2] — 2026-06-20

### Changed
- **CI workflows realigned to the canonical fleet-standard explicit
  set.** The transitional `ci.yml` / `release.yml` (and the
  `pr-ci.yml` / `release-ci.yml` brought in by the L1–L5 speedup) are
  replaced by the per-concern workflow set used across the ecosystem:
  `pytest-matrix-on-ubuntu-py3-11-3-12-3-13.yml`,
  `import-smoke-on-ubuntu-py3-12.yml`,
  `pypi-publish-and-github-release-on-tag.yml`,
  `rtd-sphinx-build-on-ubuntu-latest.yml`,
  `newb-docs-quality-on-ubuntu-latest.yml`,
  `auto-merge-to-develop.yaml`, and a leaf-scoped
  `scitex-io-quality-audit-on-ubuntu-latest.yml`. The pytest-matrix job
  preserves the required status-check names
  (`pytest-matrix-on-ubuntu-py3.11/3.12/3.13`) and the per-job-HOME
  codecov-race guard so the matrix legs do not contend on a shared
  `~/.gitconfig`. `cla.yml` (PS-168 owner-bypass variant) is unchanged.

## [0.3.1] — 2026-06-07

### Changed
- **`mne` is no longer a core dependency.** Bare `pip install
  scitex-io` no longer pulls mne + sklearn + pooch + decorator (~150MB
  install footprint) just because two niche loaders
  (`_load_modules/_con.py`, `_load_modules/_eeg.py`) use it. Install
  with `pip install 'scitex-io[mne]'` to opt back in. The loaders
  already imported optionally; this PR makes the dep optional at the
  packaging layer too. Companion fix: `_load_eeg_data` now raises a
  clear `ImportError` naming the `[mne]` extra when called without mne
  installed and without a `mne_module=` injection (previously
  AttributeError'd on the first `mne_module.io.*` call).

  Motivation: same SIF-dogfood signal as scitex-gen v0.1.13
  (proj-paper-ripple-wm, 2026-06-07). Bare ecosystem installs in slim
  research containers shouldn't drag heavy optional chains in for
  niche loaders.

- **Publish workflow gates on STRUCTURAL checks only.** The
  `pypi-publish-and-github-release-on-tag` workflow's pre-publish
  `pytest tests/ -x` step has been dropped. It duplicated the PR
  matrix and fast-failed on the known-tolerated
  `tests/develop/test_audit.py::test_audit_all_clean` F that every
  scitex-* repo carries as accepted drift under the
  {CLEAN, UNSTABLE} merge framework. The `test` job is now a
  matrix install-smoke (pip install -e .[all,dev]) — that's the
  structural correctness gate the publish pipeline owes the user.
  Functional coverage continues to run on every PR via the matrix
  workflow. Same fix as scitex-gen PR #23.

- **`[all]` and `[dev]` extras now list deps literally** (no
  `scitex-io[mcp]`-style self-references, which fail to resolve
  during `pip install -e` because the package isn't on PyPI at
  install time). `[dev]` ⊇ `[all]` by enumeration — the suite covers
  every optional code path. Invariant captured inline as a comment.

- **`faulthandler_timeout = 120` in pytest config.** Pytest dumps
  every thread's stack on a 120s deadlock — so CI logs name the
  exact wedged test instead of leaving us reading the runner clock.
  Same hygiene as scitex-gen v0.1.13. Cost: zero on green runs.

## [0.3.0] — 2026-06-07

Minor bump motivated by two intentional behaviour breaks, both
no-silent-failure antipattern removals. Both surfaces are also the
documented release reason — the changes were lead-mandated and
called out in commit messages before the version bump.

### Removed
- **Silent-fallback `.db` loader stub (#59).** Deleted
  `src/scitex_io/_load_modules/_sqlite3.py` — the 8-line primitive
  `SQLite3` class that wrapped a raw `sqlite3.Connection` and
  shadowed `scitex_db`'s full SQLite3 wrapper. Calling
  `stx.io.load("foo.db")` used to return that raw Connection wrapped
  in the stub; user code lost access to `get_rows` / `load_array` /
  `save_array` and silently bypassed scitex-db's compression / array
  / blob / transaction layer. Replaced by the existing
  optional-provider mechanism (`_optional_providers.py`,
  `_register_scitex_db()` via
  `scitex_dev.try_import_optional("scitex_db", extra="db",
  pkg="scitex-io")`).
  - When **scitex-db is installed**: `stx.io.load("foo.db")`
    delegates to `scitex_db.SQLite3(path, **kwargs)`; kwargs flow
    through to support `mode='ro'` / `timeout=` (companion
    `scitex-db v0.1.12`).
  - When **scitex-db is absent**: registration silently no-ops and
    `stx.io.load("foo.db")` fails through the standard registry
    error path: `ValueError("No load handler registered for
    '.db'. Use register_loader('.db', your_fn) to add one.")`.
    Install `scitex-io[db]` to get the scitex-db dispatch.
  - **Breaking** for any caller relying on the silent stub return
    value. Umbrella consumers are not affected (the `scitex`
    umbrella core-pins `scitex-db>=0.1.11` already, so the dispatch
    is always active there).
- **Silent-empty `load_configs` fallback on processing errors
  (#65).** Removed the outer `try/except Exception: print(...);
  return DotDict({})` from
  `src/scitex_io/_loading/_load_configs.py`. The swallow turned
  every YAML processing bug — malformed YAML, an int-keyed mapping
  crashing the debug-promotion walker, a missing required file
  under `categories/` — into a silent empty `DotDict({})` and a
  cryptic downstream `'DotDict' object has no attribute 'X'` three
  frames away from the actual failure.

### Changed
- **`load_configs` raises `ConfigLoadError` on processing errors
  (#65).** New `scitex_io._loading._load_configs.ConfigLoadError`
  exception class. Each error names the offending YAML file in the
  message and chains the original exception as `__cause__`. The
  `IS_DEBUG.yaml` read is wrapped the same way so a malformed flag
  file surfaces with its path in the error. Case-collision
  `ValueError` from `_normalize_to_upper` keeps propagating as
  before — no behaviour change for that path. **Breaking** for any
  caller depending on the silent-empty return value (the
  documented antipattern being removed); the typical consumer
  pattern of `CONFIG = load_configs(); CONFIG.MODEL.HIDDEN_DIM` is
  unchanged on the happy path.

### Fixed
- **`apply_debug_values` no longer crashes on non-string YAML keys
  (#64).** YAML mapping keys can be non-string — neurovista's
  `SEIZURE.yaml` carries literal integer event-code tables
  (`INT2STR: {-1: interictal, 1: seizure, 2: sle}`). When
  `load_configs` ran with `IS_DEBUG=True` (any of: explicit kwarg,
  `CI=True`, or `IS_DEBUG.yaml` with `IS_DEBUG: true`), the inner
  `apply_debug_values` walker raised
  `AttributeError: 'int' object has no attribute 'startswith'` on
  the first int key. Now guards with `isinstance(key, str)` before
  `key.startswith(("DEBUG_", "debug_"))` — the `DEBUG_<KEY>` rule
  only applies to string keys by definition. Combined with the
  `load_configs` fail-loud rewrite above, every config bug now
  surfaces at load time with the offending file + root exception
  in the traceback instead of as a downstream `AttributeError`.

## [0.2.21] — 2026-06-04

### Fixed
- **`scitex_io.save(symlink_from_cwd=True)` no longer self-loops on repeat invocation (#55, #56).** Two consecutive `save(obj, "./x.csv", symlink_from_cwd=True)` calls from the same cwd produced a `./x.csv -> x.csv` self-loop symlink, and a third call then tripped `OSError [Errno 40]` inside `clean()`. Root cause was twofold: (a) `spath_cwd = clean(spath_cwd)` called `Path.resolve()`, which on call 2 silently followed call 1's symlink and rebound the cwd anchor onto the routed target file — so the next rm deleted the just-written artefact; (b) `_symlink()` received the un-normalised `spath` (containing `./` from `os.path.join(sdir, "./x.csv")`), and `ln -sfr` collapsed the relative target to the symlink's own basename, producing the self-loop. Fix: switch `spath_cwd` to `os.path.normpath` (anchor stays at the literal cwd location), pre-emptively `unlink` any pre-existing broken/self-loop symlink, and pass `spath_final` (cleaned) into `_symlink()` with a defence-in-depth self-loop guard. Regression test pins double-save + third-save round-trip and stale-self-loop cleanup.

## [0.2.20] — 2026-06-01

### Changed
- **`scitex_io.save()` fails LOUD now (#51).** The outer `try/except` previously caught every exception, logged it as `ERRO`, and returned `False`. Callers doing `path = sio.save(obj, p)` proceeded as if the save had succeeded, and the failure surfaced much later — typically as a `FileNotFoundError` in a downstream consumer. The exception now re-raises at the call site; the log still carries the `spath` / `specified_path` debug trail for forensics. **Breaking** for any caller relying on the `False`-on-error sentinel; an internal audit found only test-suite users of the sentinel, which were updated in the same PR.

### Fixed
- **Per-extension lazy registry — JSON save no longer imports PIL / pymupdf / pdfminer / pdfplumber / pyarrow / h5py / plotly / scipy (#52).** `_builtin_handlers.py` used to eagerly `from ._save_modules import save_X` for every saver at first `import scitex_io`, and `_load_modules/__init__.py` scanned its own directory and `importlib.import_module()`-ed every `.py` in it. A JSON-only `stx.io.save({"a":1}, "/tmp/x.json")` consequently pulled in ~200 heavy modules, several of which transitively link `libgthread-2.0.so.0` and fail on minimal containers (paper-scitex-clew WSL2 incident, 2026-06-01). Switched to a per-extension lazy `(module_path, attr_name)` registry that resolves+memoises on first `get_saver()`/`get_loader()` lookup. Verification: `import scitex_io as sio; sio.save({"a":1}, "/tmp/x.json")` followed by `sys.modules` filter for `PIL|pymupdf|pdfminer|pdfplumber|pyarrow|h5py|plotly|scipy` returns **0 entries** (before: ~200).

## [0.2.17]

- perf: accessing `register_post_save_hook`/`register_post_load_hook` no longer eager-registers the built-in format handlers (catboost/zarr/pandas/…). The observer hook registry is registry-independent, so `__getattr__` now skips `_ensure_builtin_handlers_registered()` for `._observers` attrs. Cuts the hot path for observer packages (e.g. scitex-clew registers hooks at import): `import scitex_clew` dropped ~3700ms → ~100ms.

## [0.2.16]

- feat(bundle): host the `scitex_io.bundle` subpackage incl. scitex-stats bundle integration (SOC R5 / Task 8) — makes `scitex_io.bundle` available on PyPI (previously only on develop), unblocking the umbrella to pin `scitex-io==0.2.16` instead of a git+https dev ref.
- feat(hooks): neutral post-save / post-load hook registry (`register_post_save_hook` / `register_post_load_hook`) for observer packages (SOC R6); scitex-clew self-registers.

## [0.2.15] — 2026-05-23

### Added
- **Case-insensitive `DotDict` lookup** (#32, #33). `load_configs()`
  results and any `DotDict` now resolve string keys case-insensitively
  via `key.upper()` (e.g. `CONFIG.path` matches a `PATH` key), and
  raise loudly on case collisions so ambiguous configs fail fast
  instead of silently picking one.

### Fixed
- **Test suite green on Python 3.11–3.13.** Restored two `DotDict`
  tests whose mutating operation (`setdefault` / `pop`) had been
  dropped during an earlier test-quality refactor, and added a
  registry-isolation fixture so a leaked custom `.json` saver no
  longer fails a sibling test. `catboost_info/` (a regenerated ML
  test artifact) is now gitignored.

## [0.2.14] — 2026-05-07

### Fixed
- **Top-level `scitex_io._load_cache` shim restored.** The published
  umbrella `scitex.io._load` imports
  `from scitex_io._load_cache import cache_data, get_cached_data,
  load_npy_cached`. After standalonization the implementation moved
  to `scitex_io._loading._load_cache`, breaking every umbrella
  consumer's CI on Python 3.12/3.13 (clean sites that pull from
  PyPI). The shim re-exports the three names from the new path.

## [0.2.13] — 2026-05-07

### Fixed
- **`logger.success()` now works under stdlib Python on every
  supported version.** Previously `_save.py` used
  `logger = logging.getLogger()` (stdlib), which has no `.success()`
  method — every save raised
  `AttributeError: 'RootLogger' object has no attribute 'success'`
  on a clean Python 3.10 install. Switched to
  `from scitex_logging import getLogger` so the SciTeX-extended
  logger (with `.success()`, `.fail()`) is used instead.
- **`color_text(..., c="yellow")` → `color_text(..., "yellow")`**
  in the dry-run success message. The kwarg was named `color`,
  not `c`; the call was raising `TypeError: missing 1 required
  positional argument: 'color'` on every dry-run save.

## [0.2.12] — 2026-05-07

### Fixed
- **Notebook save routing** (`scitex_io.save` from inside a `.ipynb`)
  now lands at the canonical `<notebook_dir>/<stem>_out/<file>`
  instead of the legacy `<cwd>/name/path_out/<file>` shape.
  Root cause: `get_notebook_info_simple()` was a stub returning a
  dict `{"path": None, "name": None}`, but the caller in `_save.py`
  unpacked it as a 2-tuple — iterating dict keys produced
  `notebook_name="path"`, `notebook_dir="name"`. Fixed by
  implementing real notebook-name detection (env-var override,
  VS Code `__vsc_ipynb_file__`, `ipynbname`, `sys.argv` scan) and
  hardening the caller to verify the 2-tuple shape.
- **Symlink helpers** (`symlink_from_cwd=True`, `symlink_to=...`)
  now actually create the symlink. Two bugs fixed:
  - `sh(["ln", "-sfr", src, dst])` was running with `shell=True`,
    which on POSIX uses only the first list element as the command
    and silently discards the rest. Switched to `shell=False`.
  - `_symlink_from_cwd` success message used `color_text("...")`
    without the required `color` arg — that raised mid-routine and
    surfaced as a "missing 1 required positional argument" error
    on every save with `symlink_from_cwd=True`.

### Added
- **`SCITEX_NOTEBOOK_PATH` env var** — explicit notebook path for
  contexts where automatic detection fails (CI, `jupyter nbconvert`,
  custom kernels). Example:
  `SCITEX_NOTEBOOK_PATH=demo.ipynb jupyter nbconvert --execute --inplace demo.ipynb`.
- **`SCITEX_IO_QUIET_NOTEBOOK_WARN` env var** — silences the
  one-time hint that fires when notebook detection falls back to
  `<cwd>/notebook_out/`.
- **20 new unit tests** in `tests/scitex_io/test__save_routing.py`
  covering: 2-tuple return contract, env-var override, env-var
  fall-through, sys.argv detection, abs-path bypass, jupyter
  routing with/without detection, fallback warning, once-per-
  process latch, env-var silencer, symlink creation,
  `symlink_to` custom path, `symlink_from_cwd` round-trip,
  `dry_run`, `makedirs=False`, defensive guard against the legacy
  `name/path_out/` shape.

### Documentation
- **Path-resolution skill leaf** (`_skills/scitex-io/16_path-resolution.md`)
  expanded with a "Jupyter notebook routing" section: detection
  layers, env-var override, fallback behavior, recommended
  in-cell pattern (absolute path or `Path.cwd()` anchor).

## [0.2.11]

- Initial CHANGELOG entry — see git log for prior history.
