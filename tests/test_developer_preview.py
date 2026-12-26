"""Deterministic developer journey, never real inference/publication."""
import asyncio,json,os
from pathlib import Path
import pytest
from typer.testing import CliRunner
from cli.main import app
from core.review import preview
from tests.test_input_snapshot import repository


def test_doctor_is_offline_and_redacts_credentials(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY','secret-not-for-artifacts')
    result=CliRunner().invoke(app,['preview','doctor'])
    assert result.exit_code==0 and 'secret-not-for-artifacts' not in result.output
    assert 'requires_explicit_authorization' in result.output and '"provider_contacted": false' in result.output


def test_static_local_report_explain_and_mcp_agree(repository,tmp_path):
    root,base=repository;output=root/'review.json'
    run=CliRunner().invoke(app,['preview','local','--repo',str(root),'--base',base,'--output',str(output)])
    assert output.is_file(),run.output
    raw=json.loads(output.read_text());assert raw['provenance']['analysis_mode']=='static_only'
    result=preview.load_report(output)
    assert run.exit_code==result.policy_outcome.exit_code
    assert result.provenance['budget']['calls']==0
    from core.review.preview_mcp import PreviewTools
    report=PreviewTools(root).report('review.json')
    assert report['exit_code']==run.exit_code and report['disposition']==result.policy_outcome.review_disposition
    shown=CliRunner().invoke(app,['report',str(output)])
    assert shown.exit_code==run.exit_code and result.policy_outcome.review_disposition in shown.output


def test_mcp_workspace_and_tool_allowlist(repository):
    from core.review.preview_mcp import PreviewTools,create_server
    root,base=repository;tools=PreviewTools(root)
    with pytest.raises(ValueError):tools.path('../outside.json')
    server=create_server(root)
    names={t.name for t in asyncio.run(server.list_tools())}
    assert names=={'review_local','report','status','explain'}
    tools.review('.',base,'HEAD','first.json')
    with pytest.raises(ValueError,match='exists'):tools.review('.',base,'HEAD','first.json')


def test_invalid_profile_limits_and_missing_git_never_call_provider(repository,tmp_path):
    root,base=repository
    with pytest.raises(ValueError):preview.local_review(root,base,'HEAD',tmp_path/'x',calls=13)
    with pytest.raises(ValueError):preview.local_review(root,base,'HEAD',tmp_path/'x',profile='vector')
    run=CliRunner().invoke(app,['preview','local','--repo',str(root),'--base','missing-ref','--output',str(tmp_path/'x')])
    assert run.exit_code==3 and not (tmp_path/'x').exists()


def test_config_written_privately_and_invalid_config_detected(tmp_path,monkeypatch):
    from core.user_config import save_user_config
    path=save_user_config({'openai_model':'gpt-6.2-sol'},tmp_path/'config.toml')
    if os.name=='posix':assert path.stat().st_mode&0o777==0o600
    monkeypatch.setenv('CODETURTLE_HOME',str(tmp_path));path.write_text('invalid = [')
    result=CliRunner().invoke(app,['preview','doctor'])
    assert result.exit_code==3


def test_frozen_evaluation_excludes_labels_and_pins_sources(repository,tmp_path):
    from core.review.preview_evaluation import prepare,run_static
    root,base=repository
    from tests.test_input_snapshot import git
    head=git(root,'rev-parse','HEAD')
    manifest=tmp_path/'inputs.json';manifest.write_text(json.dumps({'cases':[dict(id='one',repo=str(root),base=base,head=head)]}))
    plan=prepare(manifest,tmp_path/'plan.json')
    assert plan['labels_included'] is False and plan['native_authorization'] is False
    rows=run_static(tmp_path/'plan.json',tmp_path/'results')
    assert len(rows)==1 and rows[0]['status']=='completed'
    bad={'cases':[dict(id='two',repo=str(root),base=base,head=head,oracle='known defect')]};manifest.write_text(json.dumps(bad))
    with pytest.raises(ValueError,match='labels'):prepare(manifest,tmp_path/'bad-plan.json')


def test_preview_pr_forbids_execution_and_publication_before_auth():
    from cli.commands.review import ReviewPipeline
    with pytest.raises(ValueError):ReviewPipeline().run('owner/repo',1,False,False,preview_only=True)
    with pytest.raises(ValueError):ReviewPipeline().run('owner/repo',1,True,False,preview_only=True,execute_tests=True)


def test_pr_preview_requires_full_revision_pins():
    result=CliRunner().invoke(app,['preview','pr','owner/repo#1','--base','main','--head','HEAD'])
    assert result.exit_code==3


def test_mcp_rejects_enclosing_git_root_outside_workspace(repository):
    from core.review.preview_mcp import PreviewTools
    root,base=repository;sub=root/'sub';sub.mkdir()
    with pytest.raises(ValueError,match='Git root'):PreviewTools(sub).review('.',base,'HEAD','report.json')
    assert not (sub/'report.json').exists()


def test_rehashed_plan_cannot_escape_outputs(repository,tmp_path):
    from core.review.preview_evaluation import prepare,run_static
    from core.review.jobs import digest
    from tests.test_input_snapshot import git
    root,base=repository;manifest=tmp_path/'m.json';manifest.write_text(json.dumps({'cases':[dict(id='safe',repo=str(root),base=base,head=git(root,'rev-parse','HEAD'))]}))
    prepare(manifest,tmp_path/'plan.json');plan=json.loads((tmp_path/'plan.json').read_text());plan['cases'][0]['id']='../escape'
    plan.pop('plan_id');plan['plan_id']=digest(plan);(tmp_path/'plan.json').write_text(json.dumps(plan))
    with pytest.raises(ValueError,match='identity'):run_static(tmp_path/'plan.json',tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_downward_limits_reach_actual_serialized_runtime(repository,tmp_path):
    root,base=repository
    result=preview.local_review(root,base,'HEAD',tmp_path/'bounded.json',calls=2,seconds=3)
    assert result.to_dict()['provenance']['budget']['max_model_calls']==2
    assert result.to_dict()['provenance']['budget']['max_wall_seconds']==3


def test_independent_score_preserves_unassessed_and_rejects_invented_tp(repository,tmp_path):
    from core.review.preview_evaluation import prepare,run_static,score
    from tests.test_input_snapshot import git
    root,base=repository;manifest=tmp_path/'m.json';manifest.write_text(json.dumps({'cases':[dict(id='one',repo=str(root),base=base,head=git(root,'rev-parse','HEAD'))]}))
    prepare(manifest,tmp_path/'plan.json');run_static(tmp_path/'plan.json',tmp_path/'results')
    judgments=tmp_path/'labels.json';judgments.write_text(json.dumps([dict(case_id='one',tp=0,fp=0,fn=0,assessed=False,notes='inconclusive static control')]))
    data=score(tmp_path/'results/index.json',judgments,tmp_path/'scores.json')
    assert data['totals']['unassessed']==1 and data['precision'] is None and data['recall'] is None
    judgments.write_text(json.dumps([dict(case_id='one',tp=100,fp=0,fn=0,assessed=True,notes='forged')]))
    with pytest.raises(ValueError,match='denominator'):score(tmp_path/'results/index.json',judgments,tmp_path/'bad.json')


@pytest.mark.parametrize('stale',[False,True])
def test_controlled_github_ingestion_is_pinned_static_and_never_posts(repository,tmp_path,monkeypatch,stale):
    from types import SimpleNamespace
    from cli.commands import review as module
    from tests.test_input_snapshot import git
    from tests.test_input_identity import remote_file
    root,base=repository;head=git(root,'rev-parse','HEAD');output=tmp_path/'remote.json'
    pr=SimpleNamespace(number=1,base=SimpleNamespace(sha=base,repo=SimpleNamespace(full_name='owner/repo')),head=SimpleNamespace(sha=head),title='',body='',changed_files=1,user=SimpleNamespace(login='author'),draft=False,
        get_files=lambda:iter([remote_file()]),update=lambda:None)
    monkeypatch.setattr(module,'Github',lambda *a,**k:SimpleNamespace(get_repo=lambda *a:SimpleNamespace(get_pull=lambda *a:pr)))
    monkeypatch.setattr('core.workspace.ensure_checkout',lambda *a,**k:root)
    monkeypatch.setattr('core.workspace.ensure_index',lambda *a,**k:pytest.fail('implicit graph extraction'))
    monkeypatch.setattr('core.repository_knowledge.paths.resolve_repo_dir',lambda *a:root)
    monkeypatch.setattr(module.ReviewPipeline,'_maybe_post',lambda *a,**k:pytest.fail('preview publication'))
    result=CliRunner().invoke(app,['preview','pr','owner/repo#1','--base',base,'--head',('0'*40 if stale else head),'--output',str(output),'--calls','2','--seconds','10'])
    assert output.is_file(),result.output
    data=json.loads(output.read_text());data=data.get('result',data)
    if stale:assert result.exit_code==3
    else:
        assert result.exit_code in {2,3} and data['target']['head_sha']==head
        assert data['provenance']['budget']['calls']==0 and data['provenance']['budget']['max_model_calls']==2
        assert data['source_preparation']['status']=='ready' if 'source_preparation' in data else True


def test_stdio_mcp_protocol_uses_installed_sdk_without_model(repository,tmp_path):
    import sys
    from mcp import ClientSession,StdioServerParameters
    from mcp.client.stdio import stdio_client
    root,base=repository
    async def exercise():
        params=StdioServerParameters(command=sys.executable,args=['-m','cli.main','preview','mcp','--workspace',str(root)],env={'PYTHONPATH':str(Path(__file__).resolve().parents[1]),'HOME':str(tmp_path),'LLM_BACKEND':'ollama','OLLAMA_BASE_URL':'http://127.0.0.1:9','CODETURTLE_NO_WIZARD':'1'})
        async with stdio_client(params) as (read,write):
            async with ClientSession(read,write) as session:
                await session.initialize();tools=await session.list_tools()
                assert {t.name for t in tools.tools}=={'review_local','report','explain','status'}
                reply=await session.call_tool('review_local',dict(repo='.',base=base,head='HEAD',output='mcp.json'))
                assert not reply.model_dump(by_alias=True)["isError"]
                status=await session.call_tool('status',dict(path='mcp.json'))
                assert not status.model_dump(by_alias=True)["isError"]
    asyncio.run(exercise())
    assert json.loads((root/'mcp.json').read_text())['provenance']['budget']['calls']==0


def test_preview_ignores_untrusted_cwd_dotenv(tmp_path):
    import subprocess,sys
    (tmp_path/'.env').write_text('LLM_BACKEND=untrusted-provider\nOPENAI_API_KEY=do-not-load\n')
    env={k:v for k,v in os.environ.items() if k in {'PATH','LANG'}}
    env.update(PYTHONPATH=str(Path(__file__).resolve().parents[1]),HOME=str(tmp_path/'home'),CODETURTLE_HOME=str(tmp_path/'config'))
    run=subprocess.run([sys.executable,'-m','cli.main','preview','doctor'],cwd=tmp_path,env=env,capture_output=True,text=True,timeout=30)
    assert run.returncode==0 and 'untrusted-provider' not in run.stdout and 'do-not-load' not in run.stdout
    assert '"openai_credential_available": false' in run.stdout


from tests.test_gateway_http import ollama_server

@pytest.mark.parametrize('unavailable',[False,True])
def test_scripted_provider_failure_and_exhaustion_preserve_partial_result(repository,tmp_path,ollama_server,unavailable):
    root,base=repository;requests,state=ollama_server
    state['content']='invalid protocol';state['failures']=10 if unavailable else 0
    result=preview.local_review(root,base,'HEAD',tmp_path/'model.json',model=True,calls=1,seconds=10)
    assert len(requests)==1 and result.provenance['budget']['calls']==1
    assert result.policy_outcome.review_disposition in {'NEEDS_REVIEW','INCONCLUSIVE'}
    assert not result.approval_eligible and result.provenance['budget']['max_model_calls']==1


def test_mcp_rejects_extra_work_while_busy(repository):
    from core.review.preview_mcp import PreviewTools
    root,base=repository;tools=PreviewTools(root);tools._admission.acquire()
    try:
        with pytest.raises(ValueError,match='busy'):tools.review('.',base,'HEAD','busy.json')
    finally:tools._admission.release()
    assert not (root/'busy.json').exists()


def test_preview_defaults_match_canonical_retrieval(monkeypatch):
    from config import settings
    import inspect
    from cli.commands.preview import local, pull_request
    assert inspect.signature(preview.local_review).parameters['profile'].default == 'graph_assisted'
    assert inspect.signature(local).parameters['profile'].default == 'graph_assisted'
    assert inspect.signature(pull_request).parameters['profile'].default == 'graph_assisted'
    monkeypatch.setattr(settings, 'retrieval_profile', 'combined')
    result = preview.doctor()
    assert result['retrieval_profile'] == 'graph_assisted'
    assert result['limits']['retrieval_queries'] == settings.retrieval_initial_queries
    assert result['limits']['retrieval_max_queries'] == settings.retrieval_max_queries
