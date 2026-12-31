"""Show help for public CLI commands and their descendants."""

import click


def print_help_recursive(ctx):
    command = ctx.command
    click.secho(f"━━━ {ctx.command_path} ━━━", fg="cyan", bold=True)
    click.echo(ctx.get_help())
    if not isinstance(command, click.Group):
        return
    for name in command.list_commands(ctx):
        child = command.get_command(ctx, name)
        if child is None or child.hidden:
            continue
        click.echo()
        with child.context_class(
            child, info_name=name, parent=ctx, **child.context_settings
        ) as child_ctx:
            print_help_recursive(child_ctx)
