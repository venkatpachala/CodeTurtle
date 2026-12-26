"""Safe preview commands; policy exit status is distinct from artifact creation."""
from pathlib import Path
import json
import typer
from core.review import preview as service
app=typer.Typer(help='Local single-user report-only preview; never executes target code or publishes')

def _error(exc):
    typer.echo('Preview unavailable: '+type(exc).__name__,err=True)
    raise typer.Exit(3)

@app.command()
def doctor():
    """Offline configuration/dependency checks. Never probes a model."""
    try:typer.echo(json.dumps(service.doctor(),indent=2))
    except (ValueError,OSError) as exc:_error(exc)

@app.command('local')
def local(repo:Path=typer.Option(Path('.'),exists=True,file_okay=False),base:str=typer.Option(...),head:str='HEAD',
          output:Path=Path('review.json'),model:bool=False,profile:str='graph_assisted',calls:int=typer.Option(12,min=1,max=12),
          seconds:float=typer.Option(300,min=.01,max=300),requirements:Path|None=typer.Option(None,exists=True,dir_okay=False)):
    """Review committed BASE/HEAD. Default: static, incomplete, no inference."""
    try:result=service.local_review(repo,base,head,output,model=model,profile=profile,calls=calls,seconds=seconds,requirements=requirements)
    except Exception as exc:_error(exc)
    typer.echo(f'Report: {output.resolve()}; disposition: {result.policy_outcome.review_disposition}')
    raise typer.Exit(result.policy_outcome.exit_code)

@app.command('pr')
def pull_request(target:str,base:str=typer.Option(...,help='Expected full BASE SHA'),head:str=typer.Option(...,help='Expected full HEAD SHA'),
                 output:Path=Path('review.json'),model:bool=False,profile:str='graph_assisted',github_auth:str='configured',calls:int=typer.Option(12,min=1,max=12),seconds:float=typer.Option(300,min=.01,max=300)):
    """Pinned GitHub ingestion; static report-only by default; no publication."""
    from core.cli_parse import parse_review_target
    from cli.commands.review import ReviewPipeline
    try:
        import re
        if not all(re.fullmatch('[0-9a-fA-F]{40}',x) for x in (base,head)):raise ValueError('full revisions required')
        repo,number=parse_review_target(target)
        with service.profile_settings(profile):
            ReviewPipeline().run(repo,number,True,False,json_output=str(output),expected_head_sha=head,expected_base_sha=base,
                github_auth=github_auth,static_only=not model,preview_only=True,preview_limits=dict(calls=calls,seconds=seconds))
        result=service.load_report(output)
    except (Exception,SystemExit) as exc:_error(exc)
    raise typer.Exit(result.policy_outcome.exit_code)

@app.command('mcp')
def mcp(workspace:Path=typer.Option(...,exists=True,file_okay=False)):
    """Serve narrow static/report tools on stdio within an explicit workspace."""
    from core.review.preview_mcp import create_server
    try:create_server(workspace).run(transport='stdio')
    except Exception as exc:_error(exc)

@app.command('plan-evaluation')
def plan_evaluation(manifest:Path=typer.Argument(...,exists=True),output:Path=Path('evaluation-plan.json')):
    """Freeze pinned local mirrors without inference; reviewer manifest excludes labels."""
    from core.review.preview_evaluation import prepare
    try:plan=prepare(manifest,output)
    except Exception as exc:_error(exc)
    typer.echo(plan['plan_id'])

@app.command('evaluate-static')
def evaluate_static(plan:Path=typer.Argument(...,exists=True),output_dir:Path=Path('evaluation-results')):
    """Execute a frozen static-only plan; never models or repository code."""
    from core.review.preview_evaluation import run_static
    try:rows=run_static(plan,output_dir)
    except Exception as exc:_error(exc)
    typer.echo(json.dumps(rows))

@app.command('score')
def score(index:Path=typer.Argument(...,exists=True),adjudication:Path=typer.Argument(...,exists=True),output:Path=Path('scores.json')):
    """Score independent evaluator-only adjudication; never feeds labels to reviews."""
    from core.review.preview_evaluation import score as evaluate
    try:result=evaluate(index,adjudication,output)
    except Exception as exc:_error(exc)
    typer.echo(json.dumps(result['totals']))
