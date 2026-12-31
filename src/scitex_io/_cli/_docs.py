"""Display the HTML documentation bundled with scitex-io."""

import json
from pathlib import Path

import click

_DOCS = Path(__file__).resolve().parents[1] / "_sphinx_html"


@click.group("docs", invoke_without_command=True)
@click.pass_context
def docs_group(ctx):
    """View package documentation (list / get)."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@docs_group.command("list")
@click.option("--json", "as_json", is_flag=True, help="List available pages as JSON.")
def docs_list(as_json):
    """List available documentation pages.

    \b
    Example:
      $ scitex-io docs list
      $ scitex-io docs list --json
    """
    paths = [page.relative_to(_DOCS) for page in sorted(_DOCS.rglob("*.html"))]
    if as_json:
        pages = []
        for path in paths:
            name = path.with_suffix("").as_posix()
            title = name.replace("_", " ").replace("-", " ").title()
            pages.append({"name": name, "title": title, "path": path.as_posix()})
        click.echo(json.dumps({"pages": pages}))
    else:
        for path in paths:
            click.echo(path.with_suffix("").as_posix())


@docs_group.command("get")
@click.argument("page_name", required=False)
@click.option(
    "--json", "as_json", is_flag=True, help="Return the page in a JSON object."
)
@click.option("--format", "fmt", type=click.Choice(["html", "json"]))
@click.pass_context
def get_docs_page(ctx, page_name, as_json, fmt):
    """Show a documentation page, or list available pages if no name is given.

    Use `docs get api` for the Python API reference.

    \b
    Example:
      $ scitex-io docs get quickstart
      $ scitex-io docs get api --json
    """
    as_json = as_json or fmt == "json"
    if page_name is None:
        ctx.invoke(docs_list, as_json=as_json)
        return

    page = page_name.removesuffix(".html")
    if page == "api":
        page = "api/scitex_io"
    path = (_DOCS / f"{page}.html").resolve()
    try:
        if not path.is_relative_to(_DOCS):
            raise FileNotFoundError(page)
        content = path.read_text(encoding="utf-8")
    except OSError:
        click.echo(
            f"No bundled documentation page named {page!r}. Run 'docs list'.", err=True
        )
        ctx.exit(2)

    if as_json:
        click.echo(json.dumps({"page": page, "format": "html", "content": content}))
    else:
        click.echo(content)
