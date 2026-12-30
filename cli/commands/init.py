"""Private user configuration for local and hosted review."""
import sys
import typer
from rich.prompt import Prompt


def init(provider: str = typer.Option('static'), model: str | None = None,
         non_interactive: bool = False):
    """Configure Ollama or OpenAI. Existing credentials are preserved."""
    from core.user_config import load_user_config, save_user_config
    if provider not in {'static', 'ollama', 'openai'}:
        raise typer.BadParameter('Choose static, ollama, or openai.')
    if not non_interactive and sys.stdin.isatty():
        provider = Prompt.ask('Review provider', choices=['static','ollama','openai'], default=provider)
    data = load_user_config()
    if provider != 'static':
        data['llm_backend'] = provider
        if model:
            data[provider + '_model'] = model
    path = save_user_config(data)
    typer.echo(f'Configuration saved to {path}')
    typer.echo('Try codeturtle demo, then codeturtle review --base main --head HEAD.')
