"""Offline canonical reports. Reproduction descriptions never execute checks."""
import json
from pathlib import Path
import typer
from core.runtime.models import ReviewResult
from core.input.snapshot import InputError
from core.output.publication import render_review_report


def _show(path, finding_id=None, reproduction=False, output=None):
    try:
        if path.stat().st_size>32_000_000:raise ValueError('report exceeds supported input size')
        from core.review.artifacts import read_json_bounded
        raw=read_json_bounded(path)
        if not isinstance(raw,dict) or not isinstance(raw.get('result',raw),dict):raise ValueError('invalid report object')
        try:
            result=ReviewResult.from_dict(raw)
            from core.review.evidence_transport import authenticate_recorded_sources
            authenticate_recorded_sources(result)
        except (ValueError,InputError,OSError):
            # Cold execution receipts are intentionally not rehydrated as proof.
            # Do not render unvalidated finding claims or verdicts as qualified.
            lines=['UNQUALIFIED STORED OBSERVATIONS: canonical validation unavailable. Authorized reexecution/revalidation is required; nothing was executed. These recorded values are not proof or a publication verdict.']
            payload=raw.get('result',raw)
            selected={f.get('verification_id') for f in payload.get('findings',[]) if finding_id is None or f.get('id')==finding_id}
            from core.review.behavioral_execution import CheckSpec
            from core.domain.finding_verification import Outcome
            for record in payload.get('finding_verifications',[]):
                if finding_id and record.get('id') not in selected:continue
                check=record.get('execution_check')
                if not check:continue
                try:spec=CheckSpec.model_validate(check['spec'])
                except (ValueError,KeyError,TypeError):continue
                lines.extend([f"Recorded check: {spec.id}; hypothesis {spec.hypothesis_id}",
                    f"Recorded BASE {spec.base_revision}; HEAD {spec.head_revision}",f"Recorded input: {spec.inputs_json}"])
                for side,rows in check.get('sides',{}).items():
                    if side not in {'base','head'}:continue
                    for row in rows[:spec.limits.repetitions]:
                        try:outcome=Outcome.model_validate(row.get('outcome'))
                        except (ValueError,TypeError):continue
                        lines.append(f"Recorded {side.upper()} outcome (unqualified): {outcome.describe()}")
            body='\n'.join(lines)
            if output:output.write_text(body+'\n',encoding='utf-8')
            else:typer.echo(body)
            raise typer.Exit(3)
        if reproduction and finding_id and all(finding.id != finding_id for finding in result.findings):
            raise ValueError("reproduction requires a finding ID")
        body=render_review_report(result,finding_id=finding_id)
        if reproduction:
            body='Reproduction description only: no check was executed. An owner-enabled executor and freshly authenticated source are required.\n\n'+body
        if output:output.write_text(body+'\n',encoding='utf-8')
        else:typer.echo(body)
        historical=result.schema_version!='2.6'
        raise typer.Exit(3 if historical else result.policy_outcome.exit_code)
    except (ValueError,OSError,KeyError,TypeError,AttributeError,InputError) as exc:
        typer.echo('Unable to render canonical report: '+str(exc),err=True)
        raise typer.Exit(3) from exc


def report(path: Path|None=typer.Argument(None,exists=True,dir_okay=False),input: Path|None=typer.Option(None,"--input",exists=True,dir_okay=False),output: Path|None=typer.Option(None,'--output')):
    """Render stored canonical JSON as Markdown; exit 0/1/2/3 by policy."""
    selected = input or path
    if selected is None:
        raise typer.BadParameter("Supply a report path or --input.")
    _show(selected,output=output)


def explain(path: Path=typer.Argument(...,exists=True,dir_okay=False),finding_id: str=typer.Argument(...)):
    """Explain one finding or advisory with canonical evidence and policy rationale."""
    _show(path,finding_id)


def reproduce(path: Path=typer.Argument(...,exists=True,dir_okay=False),finding_id: str=typer.Argument(...)):
    """Describe stored reproduction inputs; does not execute repository code."""
    _show(path,finding_id,reproduction=True)
