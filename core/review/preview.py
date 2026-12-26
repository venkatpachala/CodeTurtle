"""Single-user report-only facade over existing snapshots, runtime and reports."""
from contextlib import contextmanager
from pathlib import Path
from threading import RLock
from types import SimpleNamespace
from core.review.budget import ReviewBudget
from core.review.artifacts import read_json_bounded,write_json_atomic
from core.input.snapshot import GitSnapshotProvider
from core.runtime.review_runtime import ReviewRuntime
from core.runtime.models import ReviewResult

_lock=RLock()

@contextmanager
def profile_settings(profile):
    from config import settings
    if profile not in {'lexical','graph_assisted','combined'}:raise ValueError('unsupported preview profile')
    with _lock:
        old=settings.retrieval_profile
        try:
            settings.retrieval_profile=profile
            yield
        finally:settings.retrieval_profile=old


def local_review(repo,base,head,output,*,model=False,profile='graph_assisted',calls=12,seconds=300,requirements=None):
    if type(calls) is not int or not 1<=calls<=12 or not 0<seconds<=300:raise ValueError('limits must not exceed12calls/300seconds')
    from core.intent.service import load_intent
    from core.verification.diff_index import build_diff_index
    intent=load_intent(Path(requirements)) if requirements else None
    with profile_settings(profile):
        from core.review.worker import review_config
        provider=GitSnapshotProvider(repo)
        snapshot=provider.resolve(base,head,config=dict(review_config(),analysis_mode='model' if model else 'static_only',calls=calls,seconds=seconds,intent_hash=intent.source.content_hash if intent else None))
        diff=provider.diff(snapshot)
        context=SimpleNamespace(repo='',number=0,repo_dir='',review_snapshot=snapshot,input_provider=provider,
            pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,files_changed=sorted(build_diff_index(diff).files),full_diff=diff,
            review_intent=intent,analysis_mode='model' if model else 'static_only',requirement_strategy='investigate',max_requirements=8)
        runtime=ReviewRuntime(review_limits=(calls,seconds))
        result=runtime.run(context)
        result.provenance['analysis_mode']=context.analysis_mode
        write_json_atomic(output,result.to_dict())
        return result


def load_report(path):
    from core.review.evidence_transport import authenticate_recorded_sources
    result=ReviewResult.from_dict(read_json_bounded(path))
    authenticate_recorded_sources(result)
    return result


def report(path,finding_id=None):
    from core.output.publication import render_review_report
    result=load_report(path)
    return {'disposition':result.policy_outcome.review_disposition,'exit_code':result.policy_outcome.exit_code,
            'report':render_review_report(result,finding_id=finding_id),'native_quality':'UNQUALIFIED'}


def doctor():
    import importlib.util,shutil
    from config import settings
    from core.user_config import load_user_config,config_path
    # Validate configuration without printing its content or contacting providers.
    if config_path().exists():
        import tomllib
        from core.review.artifacts import read_bytes_bounded
        tomllib.loads(read_bytes_bounded(config_path(),limit=64000).decode())
    if settings.llm_backend not in {'ollama','openai'}:raise ValueError('unsupported provider')
    from core.repository_knowledge.retrieval_profile import retrieval_mode
    profile = retrieval_mode(settings)
    import os
    return dict(preview='local-single-user-report-only',git_available=bool(shutil.which('git')),
        provider=settings.llm_backend,model=settings.openai_model if settings.llm_backend=='openai' else settings.ollama_model,
        provider_contacted=False,github_credential_available=bool(os.environ.get('GITHUB_TOKEN') or settings.github_token),
        openai_credential_available=bool(os.environ.get('OPENAI_API_KEY')),paid_admission='requires_explicit_authorization',
        graph_optional=True,mcp_available=importlib.util.find_spec('mcp') is not None,execution_default='disabled',
        native_quality='UNQUALIFIED',retrieval_profile=profile,
        limits={'calls':12,'wall_seconds':300,'retrieval_queries':settings.retrieval_initial_queries,
                'retrieval_max_queries':settings.retrieval_max_queries},
        restrictions=['no absolute synchronous SDK interruption','no durable cross-process financial authority','no production qualification'])
