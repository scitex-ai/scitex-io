CLI Reference
=============

scitex-io provides a command-line interface via the ``scitex-io`` command.

.. code-block:: bash

   scitex-io --help-recursive    # Show all commands and subcommands

Commands
--------

.. list-table:: **Table 2.** CLI commands organized by category.
   :header-rows: 1
   :widths: 15 30 55

   * - Category
     - Command
     - Description
   * - **Core I/O**
     - ``scitex-io show-info``
     - Show all registered save/load formats
   * - **Core I/O**
     - ``scitex-io load-configs``
     - Load and display project YAML configurations
   * - **Core I/O**
     - ``scitex-io list-reading-changes``
     - List what is read differently since 0.12.0
   * - **Integration**
     - ``scitex-io mcp``
     - MCP server management (start, doctor, install, list-tools)
   * - **Integration**
     - ``scitex-io list-python-apis``
     - List all Python API functions with signatures
   * - **Other**
     - ``scitex-io docs``
     - View package documentation (list, get)
   * - **Other**
     - ``scitex-io skills``
     - Agent-facing skills bundled with scitex-io (list, get, install)
   * - **Other**
     - ``scitex-io print-shell-completion``
     - Print the shell completion script to stdout
   * - **Other**
     - ``scitex-io install-shell-completion``
     - Write TAB-completion drop-in files (never edits shell rc files)
   * - **Utility**
     - ``scitex-io --version``
     - Show version information (top-level flag)

The old names ``scitex-io info`` and ``scitex-io configs`` are deprecated:
they exit with an error that names the new command.

Format Inspection
-----------------

.. code-block:: bash

   # Show all registered formats
   scitex-io show-info
   scitex-io show-info --json   # machine-readable

   # Example output:
   #   Save formats (24 built-in):
   #     .csv, .json, .npy, .npz, .pkl, .yaml, ...
   #   Load formats (29 built-in):
   #     .csv, .json, .npy, .npz, .pkl, .yaml, ...

Configuration Inspection
------------------------

.. code-block:: bash

   # Load and display configs from default ./config/ directory
   scitex-io load-configs

   # Custom config directory
   scitex-io load-configs -d /path/to/project/config

   # Output as JSON (machine-readable)
   scitex-io load-configs --json

   # Force debug mode (promotes DEBUG_* keys)
   scitex-io load-configs --debug

Old Files and Results
---------------------

Version 0.12.0 repaired how files are read. This command lists the places that
``load`` reads differently than 0.11.1 and earlier did, in YAML, CSV, TSV, Excel and
text files:

.. code-block:: bash

   scitex-io list-reading-changes ./config ./data
   scitex-io list-reading-changes ./data --json        # machine-readable
   scitex-io list-reading-changes ./data --max-mb 100  # also read larger files

.. code-block:: text

   config/run.yaml
     line 2, key LR: was text '1e-05', is number 1e-05
     line 3, key GROUP: was false, is text 'NO'
   data/groups.csv
     line 3, column 'group': was a missing value, is text 'None' (2 cells)

   Places found: 3, in 2 of 7 files compared.

It also lists table cells that hold only a few values of a long array, such as
``[0. 1. 2. ... 1998. 1999.]``; the other values are not in the file.

The files are only read. Folders such as ``.git``, ``.github``, ``.venv`` and
``node_modules`` are skipped, and links that lead out of a folder are not followed.
YAML, Excel and non-UTF-8 text files above ``--max-mb`` (default 10) are left out. All of
this is named in the output, and so is what the command cannot see, such as a text
column that is missing in an HDF5 file.

The result also holds for results made with 0.9.1. The real 0.9.1, 0.11.1 and 0.13.0 were
compared on two sets of 9603 generated files: 0.9.1 and 0.11.1 read all of them in the same
way, except that 0.9.1 could not load ``.jpeg``. One difference is not in the files: before
0.11.1, data that a program changed in memory and loaded again in the same run came back
changed (see 0.11.1 in the changelog).

To show the result to somebody who may not see the files, ask for numbers only. No name of
a file, folder, key or column and no value is printed, also not in ``--json``, in a warning
or in an error:

.. code-block:: bash

   scitex-io list-reading-changes --count-only -- ./data

.. code-block:: text

   Files compared: 7
   Files with a difference: 2
   Places found: 3
     missing value: 1
     yaml value: 2
   Not compared: 1
     too large: 1
   Folders skipped: 1
   HDF5 files: 0

Exit code: 0 when no such place was found, 1 when at least one was found, 2 when the
command was called in a wrong way. Files that were not compared do not change it.

API Introspection
-----------------

.. code-block:: bash

   scitex-io list-python-apis         # List all public functions
   scitex-io list-python-apis -v      # With signatures
   scitex-io list-python-apis -vv     # With descriptions
   scitex-io list-python-apis -vvv    # Full details

Shell Completion
----------------

Activate tab completion in the current shell:

.. code-block:: bash

   # Bash
   eval "$(scitex-io print-shell-completion --shell bash)"

   # Zsh
   eval "$(scitex-io print-shell-completion --shell zsh)"

   # Fish
   scitex-io print-shell-completion --shell fish | source

To make it permanent, install a drop-in file that your shell's completion
framework loads (shell rc files are never edited):

.. code-block:: bash

   scitex-io install-shell-completion               # bash (default)
   scitex-io install-shell-completion --shell zsh
   scitex-io install-shell-completion --dry-run     # preview the target path
