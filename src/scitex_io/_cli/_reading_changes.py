#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI command that lists what is read differently since scitex-io 0.12.0."""

import json
from itertools import groupby
from pathlib import Path

import click

from .._loading._reading_changes import DEFAULT_MAX_MB, list_reading_changes

LINES_PER_FILE = 20


class _Command(click.Command):
    """With --count-only, an error of the call does not repeat what was given."""

    def parse_args(self, ctx, args):
        is_count_only = "--count-only" in args
        try:
            return super().parse_args(ctx, args)
        except click.UsageError:
            if not is_count_only:
                raise
        raise click.UsageError("A path or an option is missing or wrong.", ctx)


@click.command("list-reading-changes", cls=_Command)
@click.argument("paths", nargs=-1, required=True, type=click.Path(readable=False))
@click.option(
    "--max-mb",
    type=click.FloatRange(min=0),
    default=DEFAULT_MAX_MB,
    show_default=True,
    help="Leave out larger YAML, Excel and non-UTF-8 text files. "
    "CSV and TSV files of any size are read.",
)
@click.option(
    "--count-only",
    is_flag=True,
    help="Print numbers only: no name of a file, folder, key or column, and no value, "
    "also not in an error.",
)
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
@click.pass_context
def list_reading_changes_cmd(ctx, paths, max_mb, count_only, as_json):
    """List what is read differently since scitex-io 0.12.0.

    Compares how `load` reads YAML, CSV, TSV, Excel and text files now with how
    0.11.1 and earlier read them. Each line gives the place, the old value and the
    new one. Also lists table cells that hold only a few values of a long array.

    PATHS are folders or files. They are only read. Folders such as .git, .github,
    .venv and node_modules are skipped, and links out of a folder are not followed.

    \b
    Exit code:
      0  no such place was found
      1  at least one was found
      2  the command was called in a wrong way

    \b
    Example:
      $ scitex-io list-reading-changes ./data ./config
      $ scitex-io list-reading-changes results.csv --json
      $ scitex-io list-reading-changes ./data --count-only
    """
    try:
        result = list_reading_changes(paths, max_mb=max_mb, count_only=count_only)
    except FileNotFoundError as error:
        raise click.UsageError(f"{error}.", ctx) from None
    if as_json:
        _echo(json.dumps(result, indent=2, ensure_ascii=False))
    elif count_only:
        _print_counts(result)
    else:
        _print_result(result)
    ctx.exit(1 if result["n_changes" if count_only else "changes"] else 0)


def _echo(text, **style):
    """Print also names that are not UTF-8; in JSON the result is an escape."""
    text = text.encode("utf-8", "backslashreplace").decode("utf-8")
    click.secho(text, **style)


def _print_counts(result):
    click.echo(f"Files compared: {result['n_checked']}")
    click.echo(f"Files with a difference: {result['n_changed']}")
    click.echo(f"Places found: {result['n_changes']}")
    for kind, count in sorted(result["changes_by_kind"].items()):
        click.echo(f"  {kind}: {count}")
    click.echo(f"Not compared: {sum(result['not_checked_by_kind'].values())}")
    for kind, count in sorted(result["not_checked_by_kind"].items()):
        click.echo(f"  {kind}: {count}")
    click.echo(f"Folders skipped: {result['n_skipped_folders']}")
    click.echo(f"HDF5 files: {result['n_hdf5_files']}")
    click.echo(f"This command cannot see: {'; '.join(result['not_visible'])}.")


def _print_result(result):
    changes = result["changes"]
    n_files = 0
    for file, group in groupby(changes, key=lambda change: change["file"]):
        n_files += 1
        group = list(group)
        _echo(file, fg="cyan")
        for change in group[:LINES_PER_FILE]:
            line = f"line {change['line']}" if change["line"] else None
            where = ", ".join(filter(None, [line, change["place"]]))
            _echo("  " + ": ".join(filter(None, [where, change["message"]])))
        if len(group) > LINES_PER_FILE:
            click.echo(f"  and {len(group) - LINES_PER_FILE} more; --json lists all")
    if changes:
        click.echo()

    click.secho(
        f"Places found: {len(changes)}, in {n_files} of {result['n_checked']} files "
        "compared.",
        fg="yellow" if changes else "green",
    )
    for left_out in result["not_checked"]:
        _echo(f"Not compared: {left_out['file']} {left_out['reason']}")
    if result["skipped_folders"]:
        names = sorted({Path(f).name for f in result["skipped_folders"]})
        n_skipped = len(result["skipped_folders"])
        click.echo(f"Folders skipped: {n_skipped} ({', '.join(names)})")
    if result["hdf5_files"]:
        click.echo(
            f"HDF5 files here: {len(result['hdf5_files'])}. Data may be missing in "
            "them; this command cannot tell."
        )
    click.echo(f"This command cannot see: {'; '.join(result['not_visible'])}.")


# EOF
