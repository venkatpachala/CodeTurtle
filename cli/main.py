import os
import sys

import typer
from rich.console import Console
from rich.panel import Panel

from cli.commands import add_repo, init, review, session
from cli.commands.report import report,explain,reproduce
from cli.commands.graphify_cmd import graphify_test
from cli.commands.inspect_kb import inspect_kb
from cli.commands.local_review import review_local
from cli.commands.jobs import app as jobs_app
from cli.commands.preview import app as preview_app
from cli.commands.sandbox import sandbox_check

app = typer.Typer(
    name="codeturtle",
    help="CodeTurtle - Local Agentic Code Review & Repository Intelligence System",
    add_completion=False,
    pretty_exceptions_show_locals=False,
)

# Register all commands
app.command(name="new-session")(session.new_session)
app.command(name="list-sessions")(session.list_sessions)
app.command()(init.init)
app.command("review-pr")(review.review)
from cli.commands import product
app.command("review", context_settings={"allow_extra_args": True, "ignore_unknown_options": True})(product.review)
app.command("doctor")(product.doctor)
app.command("demo")(product.demo)
app.add_typer(product.config_app, name="config")
app.add_typer(product.models_app, name="models")
app.command("review-local")(review_local)
app.command("report")(report)
app.command("explain")(explain)
app.command("reproduce")(reproduce)
app.add_typer(jobs_app, name="jobs")
app.add_typer(preview_app,name="preview")
app.command("sandbox-check")(sandbox_check)
app.command()(add_repo.add_repo)
app.command()(inspect_kb)
app.command("graphify-test")(graphify_test)


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context, version: bool = typer.Option(False, "--version", is_eager=True),
         no_color: bool = typer.Option(False, "--no-color")):
    if version:
        from importlib.metadata import version as package_version
        from importlib.metadata import PackageNotFoundError
        try:
            current = package_version("codeturtle-review")
        except PackageNotFoundError:
            current = "development"
        typer.echo(current)
        raise typer.Exit()
    if no_color:
        os.environ["NO_COLOR"] = "1"
    """Open the first-run menu, or run a subcommand."""
    if ctx.invoked_subcommand is not None:
        return
    if os.environ.get("CODETURTLE_NO_WIZARD") or not sys.stdin.isatty():
        console = Console()
        console.print(
            Panel.fit(
                "[bold cyan]CodeTurtle[/bold cyan]\n\n"
                "Use [bold]codeturtle --help[/bold] to see commands.\n"
                "Interactive: run [bold]codeturtle[/bold] in a terminal.\n"
                "Scripts: [bold]codeturtle review owner/repo 123 --dry-run[/bold]",
                title="Welcome",
            )
        )
        return
    from cli.commands.wizard import run_wizard

    run_wizard()


if __name__ == "__main__":
    try:
        app()
    except Exception as e:
        from core.utils import handle_error

        handle_error(e, verbose=False)
