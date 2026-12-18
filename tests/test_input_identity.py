"""Offline current-behavior observations and intentionally red future invariants."""
from pathlib import Path
from types import SimpleNamespace
import json
import subprocess
import pytest
from cli.commands.review import ReviewPipeline, PipelineContext
from core.input.snapshot import GitSnapshotProvider
from core.runtime.review_runtime import _provenance
from core.review.checkpoints import reviewer_identity
from tests.test_input_snapshot import git, repository

PATCH = '@@ -1 +1 @@\n-limit = 1\n+limit = 2'

def pipeline(files, expected):
    p = ReviewPipeline()
    p.context.pr = SimpleNamespace(get_files=lambda: iter(files), changed_files=expected, title='', body='')
    p._build_full_diff()
    return p

def remote_file(name='app.py', patch=PATCH, status='modified', previous=None):
    return SimpleNamespace(filename=name, patch=patch, status=status, previous_filename=previous)

def mismatched_comparison(repository):
    root, base = repository
    (root / 'extra.py').write_text('new_value = 7\n')
    git(root, 'add', 'extra.py')
    git(root, 'commit', '-m', 'additional change')
    p = pipeline([remote_file()], 2)
    p.context.repo_dir = str(root)
    p.context.pr_base_sha = base
    p.context.pr_head_sha = git(root, 'rev-parse', 'HEAD')
    p._prepare_source_snapshot()
    return p




def test_desired_prepared_review_uses_canonical_git_diff(repository):
    p = mismatched_comparison(repository)
    assert p.context.full_diff == p.context.pr_input_provider.diff(p.context.pr_review_snapshot)

def test_control_missing_patch_already_has_gap():
    assert pipeline([remote_file(patch=None)], 1).context.intake_omissions == [
        {'file': 'app.py', 'reason': 'missing_patch'}]

def test_control_complete_iterable_is_fully_consumed():
    p = pipeline([remote_file('one.py'), remote_file('two.py')], 2)
    assert p.context.files_changed == ['one.py', 'two.py']


def test_desired_reviewer_revision_is_not_foreign_cwd(repository, monkeypatch):
    root, _ = repository
    monkeypatch.chdir(root)
    assert _provenance(None)['reviewer_commit'] != git(root, 'rev-parse', 'HEAD')


def test_desired_nonzero_git_exit_keeps_cleanliness_unknown(monkeypatch):
    monkeypatch.setattr(subprocess, 'run', lambda *a, **k: SimpleNamespace(returncode=128, stdout='', stderr='no metadata'))
    assert _provenance(None)['dirty'] is None

def ambiguous_hashes(tmp_path, monkeypatch):
    import core.review.checkpoints as checkpoints
    (tmp_path / 'core').mkdir()
    (tmp_path / 'core/runtime').mkdir()
    (tmp_path / 'core/runtime/review_runtime.py').write_text('')
    (tmp_path / 'cli').mkdir()
    (tmp_path / 'cli/main.py').write_text('')
    (tmp_path / 'config.py').write_bytes(b'')
    a = tmp_path / 'core/a.py'
    b = tmp_path / 'core/b.py'
    monkeypatch.setattr(checkpoints, '__file__', str(tmp_path / 'core/review/checkpoints.py'))
    a.write_bytes(b'alpha' + b'core/b.py' + b'beta')
    first = reviewer_identity()
    a.write_bytes(b'alpha')
    b.write_bytes(b'beta')
    return first, reviewer_identity()


def test_desired_distinct_source_manifests_have_distinct_identity(tmp_path, monkeypatch):
    before, after = ambiguous_hashes(tmp_path, monkeypatch)
    assert before != after

def wrong_reviewer_artifact(tmp_path):
    from core.runtime.models import ReviewResult
    from core.review.contract import ReviewTarget
    payload = dict(repo='offline-repository', base_sha='a'*40, head_sha='b'*40,
                   diff_sha256='c'*64, reviewer='queued-implementation')
    result = ReviewResult(target=ReviewTarget(base_sha=payload['base_sha'], head_sha=payload['head_sha']),
        provenance={'input_snapshot': {'repository_identity': payload['repo'], 'diff_sha256': payload['diff_sha256']},
                    'reviewer_identity': 'different-implementation'})
    path = tmp_path / 'artifact.json'
    path.write_text(json.dumps(result.to_dict()))
    return path, payload


def test_desired_worker_requires_matching_reviewer(tmp_path):
    from core.review.worker import _validate
    path, payload = wrong_reviewer_artifact(tmp_path)
    with pytest.raises(ValueError):
        _validate(path, payload)
