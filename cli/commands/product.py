"""Public report-only entry points over the qualified preview service."""
import contextlib
import json
import math
import subprocess
import sys
from pathlib import Path

import typer

from core.review import preview
from core.input.snapshot import InputError

config_app = typer.Typer(help='Inspect and validate private user configuration.')
models_app = typer.Typer(help='Inspect the configured local model service.')


def doctor():
    """Check installation and configuration without generation."""
    try:
        typer.echo(json.dumps(preview.doctor(), indent=2))
    except (ValueError, OSError):
        typer.echo('Configuration is invalid. Check your private config.toml.', err=True)
        raise typer.Exit(3)


@config_app.command('show')
def config_show():
    """Show nonsecret configuration and credential presence."""
    doctor()


@config_app.command('validate')
def config_validate():
    """Validate configuration without contacting a provider."""
    doctor()


@models_app.command('list')
def models_list():
    """List models from the configured Ollama server."""
    from core.gateway.providers.ollama_provider import list_models
    try:
        typer.echo(json.dumps({'models': list_models()}))
    except (RuntimeError, ValueError):
        typer.echo('Ollama unavailable. Start ollama serve and check OLLAMA_BASE_URL.', err=True)
        raise typer.Exit(3)


def review(
    ctx: typer.Context,
    target: str | None = typer.Argument(None),
    repo: Path = typer.Option(Path('.'), exists=True, file_okay=False),
    base: str = typer.Option('HEAD~1'),
    head: str = 'HEAD',
    provider: str = typer.Option('static', help='static, ollama, or openai'),
    model: str | None = None,
    output: Path | None = None,
    format: str = typer.Option('markdown', help='markdown or json'),
    max_cost: float | None = typer.Option(None, min=0),
    max_requests: int = typer.Option(12, min=1, max=12),
    timeout: float = typer.Option(300, min=.01, max=300),
    profile: str = 'graph_assisted',
    local_only: bool = False,
    working_tree: bool = False,
    staged: bool = False,
):
    """Review committed revisions and write an evidence-backed report."""
    if target is not None:
        from cli.commands.review import review as legacy_review
        legacy = typer.Typer()
        legacy.command()(legacy_review)
        from typer.main import get_command
        get_command(legacy).main(args=[target, *ctx.args], prog_name='codeturtle review-pr', standalone_mode=False)
        return
    if ctx.args:
        raise typer.BadParameter('Unknown review options: ' + ' '.join(ctx.args))
    import tempfile
    from config import settings
    from core.output.publication import render_review_report
    from core.gateway.spend import SpendLedger, install_ledger

    if provider not in {'static', 'ollama', 'openai'} or format not in {'markdown', 'json'}:
        raise typer.BadParameter('Choose static, ollama, or openai and markdown or json.')
    if local_only and provider == 'openai':
        raise typer.BadParameter('Local-only mode requires static or Ollama.')
    if max_cost is not None and not math.isfinite(max_cost):
        raise typer.BadParameter('--max-cost must be finite.')
    if provider == 'openai' and (max_cost is None or max_cost <= 0):
        raise typer.BadParameter('OpenAI requires --max-cost with a positive estimated admission limit.')
    if working_tree and staged:
        raise typer.BadParameter("Choose --working-tree or --staged.")
    import os
    previous_model_env = os.environ.get('OPENAI_MODEL')
    previous_local = getattr(settings, 'ollama_local_only', False)
    previous = settings.llm_backend, settings.openai_model, settings.ollama_model
    try:
        if working_tree or staged:
            from core.input.local_changes import capture
            base, head = capture(repo, staged=staged)
        if provider != 'static':
            settings.llm_backend = provider
            settings.ollama_local_only = local_only or previous_local
            if model:
                setattr(settings, provider + '_model', model)
                if provider == 'openai':
                    os.environ['OPENAI_MODEL'] = model
        if provider == 'ollama':
            from core.gateway.providers.ollama_provider import endpoint
            endpoint()
        if provider == 'openai':
            cap = int(max_cost * 1_000_000_000)
            install_ledger(SpendLedger(limit_nano=cap, lanes={settings.openai_spend_lane: cap}, allow_estimates=True))
        with tempfile.TemporaryDirectory(prefix='codeturtle-report-') as directory:
            path = Path(directory) / 'review.json'
            # Existing engine diagnostic prints go to stderr, keeping JSON clean.
            with contextlib.redirect_stdout(sys.stderr):
                result = preview.local_review(repo, base, head, path, model=provider != 'static',
                    profile=profile, calls=max_requests, seconds=timeout)
            body = json.dumps(result.to_dict(), indent=2) if format == 'json' else render_review_report(result)
            if output:
                output.write_text(body + '\n', encoding='utf-8')
                typer.echo(str(output.resolve()), err=True)
            else:
                typer.echo(body)
            raise typer.Exit(result.policy_outcome.exit_code)
    except (ValueError, OSError, subprocess.SubprocessError, InputError):
        typer.echo('Review unavailable. Check Git revisions, local changes, provider configuration and limits.', err=True)
        raise typer.Exit(3)
    finally:
        settings.llm_backend, settings.openai_model, settings.ollama_model = previous
        settings.ollama_local_only = previous_local
        if previous_model_env is None:
            os.environ.pop('OPENAI_MODEL', None)
        else:
            os.environ['OPENAI_MODEL'] = previous_model_env


def demo(output: Path = Path('demo-review.md'), control: bool = False):
    """Run a synthetic repository through scripted inference and independent verification."""
    import tempfile
    import sys
    from core.review.demo import run_demo
    from core.output.publication import render_review_report
    with tempfile.TemporaryDirectory(prefix='codeturtle-demo-') as directory:
        with contextlib.redirect_stdout(sys.stderr):
            result = run_demo(Path(directory) / 'repo', control=control)
        body = 'Synthetic demonstration with scripted inference.\n\n' + render_review_report(result)
        output.write_text(body + '\n', encoding='utf-8')
        typer.echo(body)
