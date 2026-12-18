"""Framed application source identity and honest Git availability, offline only."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
import pytest

import core.review.checkpoints as checkpoints
from core.agent.bundle_agent import AgentRunResult
from core.input.snapshot import GitSnapshotProvider
from core.review.worker import _validate
from core.runtime.review_runtime import ReviewRuntime
from tests.test_input_snapshot import git, repository
from tests.input_identity_helpers import bind_remote_fixture
from tests.test_production_contract import result


def source_root(root):
    for path in ('config.py', 'cli/main.py', 'core/runtime/review_runtime.py'):
        p=root/path; p.parent.mkdir(parents=True, exist_ok=True);p.write_text('flag = True\n')
    return str(root/'core/review/checkpoints.py')


def test_nested_foreign_git_root_is_not_reviewer_repository(repository, monkeypatch):
    root, _ = repository
    nested=root/'site-packages';nested.mkdir()
    monkeypatch.setattr(checkpoints,'__file__',source_root(nested))
    identity=checkpoints.capture_reviewer_identity()
    assert identity['digest'] and identity['git_commit']=='' and identity['git_dirty'] is None


def test_dirty_tracked_untracked_and_documentation_identity(repository, monkeypatch):
    root, _=repository
    monkeypatch.setattr(checkpoints,'__file__',source_root(root))
    git(root,'add','--all');git(root,'commit','-m','reviewer sources')
    first=checkpoints.capture_reviewer_identity()
    assert first['git_dirty'] is False
    (root/'notes.md').write_text('documentation\n')
    docs=checkpoints.capture_reviewer_identity()
    assert docs['git_dirty'] is True and docs['digest']==first['digest']
    (root/'core/new.py').write_text('value = 23\n')
    new=checkpoints.capture_reviewer_identity()
    assert new['digest']!=first['digest'] and new['git_dirty'] is True
    (root/'config.py').write_text('flag = False\n')
    assert checkpoints.reviewer_identity()!=new['digest']


@pytest.mark.parametrize('failure',['exit','timeout','missing'])
def test_git_failures_never_mean_clean(tmp_path, monkeypatch, failure):
    monkeypatch.setattr(checkpoints,'__file__',source_root(tmp_path))
    def fail(*a,**kw):
        if failure=='exit':return SimpleNamespace(returncode=128,stdout='misleading',stderr='private')
        if failure=='timeout':raise subprocess.TimeoutExpired('git',10)
        raise FileNotFoundError('git')
    monkeypatch.setattr(checkpoints.subprocess,'run',fail)
    value=checkpoints.capture_reviewer_identity()
    assert value['digest'] and value['git_dirty'] is None and value['git_commit']==''


def test_known_commit_does_not_imply_known_cleanliness(repository,monkeypatch):
    from core.input.snapshot import InputError
    root,_=repository
    monkeypatch.setattr(checkpoints,'__file__',source_root(root))
    original=GitSnapshotProvider._git
    def failed_status(self,*args,**kw):
        if args[0]=='status':raise InputError('status unavailable')
        return original(self,*args,**kw)
    monkeypatch.setattr(GitSnapshotProvider,'_git',failed_status)
    value=checkpoints.capture_reviewer_identity()
    assert value['git_commit']==git(root,'rev-parse','HEAD') and value['git_dirty'] is None


def test_ignored_application_source_cannot_appear_clean(repository,monkeypatch):
    from core.runtime.review_runtime import _provenance
    root,_=repository
    monkeypatch.setattr(checkpoints,'__file__',source_root(root))
    (root/'.gitignore').write_text('core/ignored.py\n')
    git(root,'add','--all');git(root,'commit','-m','source baseline')
    first=checkpoints.reviewer_identity()
    (root/'core/ignored.py').write_text('extra = True\n')
    capture=checkpoints.capture_reviewer_identity()
    assert capture['git_dirty'] is False and capture['source_git_status']=='differs'
    assert capture['digest']!=first and _provenance(None)['dirty'] is True


def test_missing_source_identity_is_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(checkpoints,'__file__',str(tmp_path/'core/review/checkpoints.py'))
    assert checkpoints.capture_reviewer_identity()['digest'] is None


def test_fifo_source_is_rejected_without_opening_it(tmp_path,monkeypatch):
    import os
    if not hasattr(os,'mkfifo'):pytest.skip('requires FIFO support')
    monkeypatch.setattr(checkpoints,'__file__',source_root(tmp_path))
    os.mkfifo(tmp_path/'core/blocked.py')
    assert checkpoints.capture_reviewer_identity()['digest'] is None


def test_source_drift_during_runtime_is_not_stable(repository, monkeypatch):
    root,base=repository
    monkeypatch.setattr(checkpoints,'__file__',source_root(root))
    provider=GitSnapshotProvider(root);snapshot=provider.resolve(base)
    class Mutator:
        def run_result(self,bundle,tools):
            (root/'config.py').write_text('flag = False\n')
            return AgentRunResult(status='VALID_EMPTY')
    ctx=SimpleNamespace(repo='',number=0,review_snapshot=snapshot,input_provider=provider,
        full_diff=provider.diff(snapshot),files_changed=['app.py'],pr_base_sha=base,pr_head_sha=snapshot.head_sha)
    review=ReviewRuntime(agent=Mutator(),rule_engine=lambda *a,**kw:[]).run(ctx)
    assert review.provenance['reviewer_identity']['status']=='drifted'
    assert review.provenance['reviewer_commit']=='' and review.provenance['dirty'] is None
    assert not review.approval_eligible
    assert any(e.get('stage')=='reviewer_identity' for e in review.unresolved)


@pytest.mark.parametrize('tamper',['missing','digest','drift','manifest'])
def test_worker_rejects_missing_or_mismatched_identity(tmp_path,tamper):
    review,diff=bind_remote_fixture(result(findings=[]),tmp_path/'repo')
    payload={'reviewer':checkpoints.reviewer_identity(),'repo':review.provenance['input_snapshot']['repository_identity'],
        'base_sha':review.target.base_sha,'head_sha':review.target.head_sha,'diff_sha256':review.target.diff_sha256}
    artifact=tmp_path/'review.json';artifact.write_text(json.dumps(review.to_dict()))
    assert _validate(artifact,payload)['schema_version']=='2.6'
    raw=json.loads(artifact.read_text())
    if tamper=='missing':raw['provenance'].pop('reviewer_identity')
    elif tamper=='digest':payload['reviewer']='f'*64
    elif tamper=='drift':raw['provenance']['reviewer_identity']['status']='drifted'
    else:raw['provenance']['reviewer_identity']['files'].pop()
    artifact.write_text(json.dumps(raw))
    with pytest.raises(ValueError):_validate(artifact,payload)


@pytest.mark.parametrize('field',['reviewer_identity','source_preparation','input_snapshot'])
def test_historical_current_schema_remains_readable_without_publication_eligibility(tmp_path,field):
    from core.output.publication import build_publication_plan
    from core.runtime.models import ReviewResult
    review,diff=bind_remote_fixture(result(findings=[]),tmp_path/'repo')
    raw=review.to_dict();raw['provenance'].pop(field)
    historical=ReviewResult.from_dict(raw)
    assert historical.schema_version=='2.6'
    with pytest.raises(ValueError):build_publication_plan(historical,full_diff=diff)


def test_forged_self_consistent_empty_inventory_does_not_authenticate_nonempty_diff(tmp_path):
    from core.output.publication import build_publication_plan
    from core.input.preparation import inventory_digest, admitted_scope
    from core.input.snapshot import ReviewSnapshot
    review,diff=bind_remote_fixture(result(findings=[]),tmp_path/'repo')
    report=review.provenance['source_preparation'];snapshot=ReviewSnapshot.model_validate(review.provenance['input_snapshot'])
    report.update(inventory=[],inventory_sha256=inventory_digest(snapshot,[]),scope=admitted_scope([],[]))
    report['remote_inventory']={'entries':[],'expected_count':0,'status':'complete','reasons':[]}
    report['reconciliation']={'status':'matched','reasons':[],'expected_count':0,'observed_count':0}
    with pytest.raises(ValueError):build_publication_plan(review,full_diff=diff)
