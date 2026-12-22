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
