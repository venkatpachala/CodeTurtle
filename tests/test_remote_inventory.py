"""Offline remote acquisition and independently pinned source controls."""
from types import SimpleNamespace
import hashlib
import json
from pathlib import Path
import pytest

from cli.commands.review import ReviewPipeline
from core.input.preparation import prepare_pr_snapshot, validate_prepared_input, inventory_digest
from core.input.snapshot import GitSnapshotProvider, InputError
from core.runtime.review_runtime import ReviewRuntime
from tests.test_input_snapshot import git, repository
from tests.test_input_identity import remote_file, PATCH


def prepared(repository, *, rows=None, expected=1, patterns=(), mutate=None):
    root, base = repository
    head = git(root, 'rev-parse', 'HEAD')
    p = ReviewPipeline()
    p.context.repo = 'offline/project'; p.context.number = 9
    p.context.repo_dir = str(root); p.context.pr_base_sha = base; p.context.pr_head_sha = head
    p.context.repo_cfg = SimpleNamespace(ignore_paths=list(patterns))
    pr = SimpleNamespace(number=9, base=SimpleNamespace(sha=base, repo=SimpleNamespace(full_name='offline/project')),
                         head=SimpleNamespace(sha=head), title='', body='', changed_files=expected)
    count = [0]
    def update():
        count[0] += 1
        if mutate and count[0] == 2: mutate(pr)
    pr.update = update
    pr.get_files = lambda: iter([remote_file()] if rows is None else rows)
    p.context.pr = pr
    p._build_full_diff(); p._prepare_source_snapshot()
    return p


@pytest.mark.parametrize('patch', [None, PATCH, '@@ -1,8 +1,8 @@\n-old\n+new', 'unrelated patch text'])
def test_api_patch_cannot_override_canonical_input(repository, patch):
    p = prepared(repository, rows=[remote_file(patch=patch)])
    report = p.context.source_preparation
    assert report['status'] == 'ready' and report['reconciliation']['status'] == 'matched'
    assert p.context.full_diff == p.context.pr_input_provider.diff(p.context.pr_review_snapshot)
    assert p.context.intake_omissions == []
    assert report['api_diff_sha256'] != report['review_diff_sha256']


@pytest.mark.parametrize('rows,expected,reason', [([remote_file()], 2, 'remote_count_mismatch'),
    ([remote_file(), remote_file()], 2, 'duplicate_remote_paths'),
    ([remote_file('other.py')], 1, 'remote_git_path_mismatch'),
    ([remote_file(status='added')], 1, 'remote_git_status_mismatch')])
def test_inventory_conflicts_are_explicit(repository, rows, expected, reason):
    p = prepared(repository, rows=rows, expected=expected)
    assert reason in p.context.source_preparation['reconciliation']['reasons']
    assert any(e['reason'] == reason for e in p.context.intake_omissions)
    assert p.context.files_changed == ['app.py']


def test_pagination_failure_preserves_prefix_without_claiming_completion(repository):
    class FailingPages:
        def __iter__(self):
            yield remote_file()
            raise OSError('offline page failure')
    p = prepared(repository, rows=FailingPages(), expected=2)
    assert p.context.remote_inventory['status'] == 'incomplete'
    assert len(p.context.remote_inventory['entries']) == 1
    assert 'remote_pagination_failed' in p.context.source_preparation['reconciliation']['reasons']


@pytest.mark.parametrize('field', ['head', 'base', 'repo'])
def test_remote_identity_movement_rejects_before_analysis(repository, field):
    def mutate(pr):
        if field == 'repo': pr.base.repo.full_name = 'foreign/project'
        else: getattr(pr, field).sha = 'f'*40
    p = prepared(repository, mutate=mutate)
    assert p.context.source_preparation['status'] == 'unavailable'
    result = ReviewRuntime(llm=lambda _: pytest.fail('inference forbidden')).run(p.context)
    assert result.health.status == 'failed' and result.provenance['budget']['calls'] == 0
    assert result.target.head_sha == p.context.pr_head_sha


def test_all_ignored_scope_is_skipped_not_clean(repository):
    p = prepared(repository, patterns=['*.py'])
    report = p.context.source_preparation
    assert len(report['inventory']) == 1 and not report['scope']['admitted_paths']
    assert p.context.change_units_payload == {'change_units': []}
    result = ReviewRuntime(llm=lambda _: pytest.fail('inference forbidden')).run(p.context)
    assert result.health.status == 'skipped' and result.decision is None
    assert result.target.head_sha == p.context.pr_head_sha and result.target.repo == p.context.repo
    assert result.target.diff_sha256 == p.context.pr_review_snapshot.diff_sha256
    assert result.provenance['budget']['calls'] == 0


@pytest.mark.parametrize('tamper', ['inventory', 'scope', 'diff', 'revision', 'repo', 'number', 'status', 'stripped_target'])
def test_runtime_reauthenticates_input_not_supplied_markers(repository, tamper):
    p = prepared(repository)
    if tamper == 'inventory':
        p.context.source_preparation['inventory'] = []
        p.context.source_preparation['inventory_sha256'] = inventory_digest(p.context.pr_review_snapshot, [])
    elif tamper == 'scope': p.context.source_preparation['scope']['ignore_paths'] = ['*.py']
    elif tamper == 'diff': p.context.full_diff += '\nforeign'
    elif tamper == 'revision': p.context.pr_head_sha = 'f'*40
    elif tamper == 'repo': p.context.repo = 'foreign/project'
    elif tamper == 'number': p.context.number += 1
    elif tamper == 'status': p.context.source_preparation['status']='unavailable'
    else:
        p.context.source_preparation.pop('remote_target')
        p.context.repo='';p.context.number=0
    with pytest.raises(InputError): ReviewRuntime(llm=lambda _: pytest.fail('inference forbidden')).run(p.context)


@pytest.mark.parametrize('kind', ['added', 'deleted', 'renamed', 'binary', 'mode', 'symlink', 'space', 'unicode'])
def test_pinned_inventory_retains_supported_and_unsupported_changes(repository, kind):
    root, _ = repository
    base = git(root, 'rev-parse', 'HEAD')
    path = root / 'app.py'
    if kind == 'added': (root/'new.py').write_text('flag = True\n')
    elif kind == 'deleted': path.unlink()
    elif kind == 'renamed': path.rename(root/'moved.py')
    elif kind == 'binary': (root/'data.py').write_bytes(b'\0binary')
    elif kind == 'mode': path.chmod(0o755)
    elif kind == 'symlink': (root/'link.py').symlink_to('app.py')
    elif kind == 'space': (root/'two words.py').write_text('flag = True\n')
    else: (root/'unicode-λ.py').write_text('flag = True\n')
    git(root,'add','--all'); git(root,'commit','-m',kind)
    provider = GitSnapshotProvider(root); snapshot = provider.resolve(base)
    entries = provider.change_inventory(snapshot)
    assert len(entries) == 1
    row = entries[0]
    assert row['old_blob'] and row['new_blob']
    if kind in {'added','deleted'}:
        assert not row['limitations'] and row['status'] == ('A' if kind == 'added' else 'D')
    else:
        assert row['limitations']
    if kind == 'renamed': assert row['old_path'] == 'app.py' and row['path'] == 'moved.py' and row['status'] == 'R'


def test_unsupported_encoding_is_not_replacement_proof(repository):
    root, base = repository
    (root/'app.py').write_bytes(b'flag = "\xff"\n')
    git(root,'commit','-am','unsupported encoding')
    with pytest.raises(InputError, match='encoding'):
        prepare_pr_snapshot(root, base, git(root,'rev-parse','HEAD'), '')


def test_valid_prepared_runtime_ignores_forged_cached_units(repository):
    p = prepared(repository); p.context.analysis_mode = 'static_only'
    p.context.change_units_payload = {'change_units': [{'id':'forged','path':'foreign.py','kind':'source'}]}
    result = ReviewRuntime(rule_engine=lambda *a, **k: []).run(p.context)
    assert all(a.path != 'foreign.py' for a in result.inspection.assessments)
    assert result.provenance['input_snapshot'] == p.context.pr_review_snapshot.model_dump()


def test_mixed_exclusions_retain_complete_inventory_but_restrict_units(repository):
    root,base=repository
    (root/'ignored.py').write_text('flag = True\n');git(root,'add','ignored.py');git(root,'commit','-m','extra source')
    p=prepared(repository,rows=[remote_file(),remote_file('ignored.py',status='added')],expected=2,patterns=['ignored.py'])
    assert len(p.context.source_preparation['inventory'])==2
    assert 'ignored.py' in p.context.full_diff and p.context.files_changed==['app.py']
    p.context.analysis_mode='static_only'
    review=ReviewRuntime(rule_engine=lambda *a,**kw:[]).run(p.context)
    assert {a.path for a in review.inspection.assessments}=={'app.py'}


def test_submodule_inventory_is_explicitly_unsupported(repository):
    root,base=repository
    commit=git(root,'rev-parse','HEAD')
    git(root,'update-index','--add','--cacheinfo',f'160000,{commit},dependency')
    git(root,'commit','-m','gitlink')
    provider=GitSnapshotProvider(root);entries=provider.change_inventory(provider.resolve(base))
    row=next(e for e in entries if e['path']=='dependency')
    assert row['new_mode']=='160000' and 'unsupported_file_type' in row['limitations']


def test_remote_blob_conflict_is_explicit(repository):
    row=remote_file();row.sha='f'*40
    assert 'remote_git_blob_mismatch' in prepared(repository,rows=[row]).context.source_preparation['reconciliation']['reasons']


def test_remote_byte_limit_is_incomplete_not_successful_prefix(repository):
    p=prepared(repository,rows=[remote_file(patch='x'*5_000_001)])
    assert p.context.remote_inventory['status']=='incomplete'
    assert 'remote_inventory_byte_limit' in p.context.remote_inventory['reasons']


def test_repository_override_cannot_change_captured_target(repository):
    p=prepared(repository)
    with pytest.raises(InputError):
        ReviewRuntime(llm=lambda _: pytest.fail('no inference')).run(p.context,repo='foreign/project')


def test_scope_configuration_is_snapshot_bound(repository):
    p=prepared(repository)
    report=p.context.source_preparation
    report['scope']['ignore_paths']=['other.py']
    report['preparation_config']['ignore_paths']=['other.py']
    p.context.repo_cfg.ignore_paths=['other.py']
    with pytest.raises(InputError):ReviewRuntime(llm=lambda _: pytest.fail('no inference')).run(p.context)


def test_binary_asset_exclusion_is_distinct_from_unsupported_python(repository):
    root,base=repository
    (root/'image.png').write_bytes(b'\0asset');git(root,'add','image.png');git(root,'commit','-m','asset')
    p=prepared(repository,rows=[remote_file(),remote_file('image.png',status='added')],expected=2)
    assert p.context.files_changed==['app.py']
    assert p.context.source_preparation['scope']['excluded']==[{'path':'image.png','reason':'non_source_binary'}]
    assert p.context.intake_omissions==[]


@pytest.mark.parametrize('unsupported',[False,True])
def test_mutable_omission_list_cannot_hide_authenticated_input_gaps(repository,unsupported):
    if unsupported:
        root,base=repository
        (root/'data.py').write_bytes(b'\0binary');git(root,'add','data.py');git(root,'commit','-m','binary source')
        p=prepared(repository,rows=[remote_file(),remote_file('data.py',status='added')],expected=2)
    else:p=prepared(repository,expected=2)
    p.context.intake_omissions=[];p.context.analysis_mode='static_only'
    review=ReviewRuntime(rule_engine=lambda *a,**kw:[]).run(p.context)
    assert review.health.status=='partial' and not review.approval_eligible
    assert any(e.get('reason') in {'unsupported_change','remote_count_mismatch'} for e in review.unresolved)


def test_canonical_fact_rebuild_preserves_original_untrusted_title_and_body(repository):
    p=prepared(repository)
    p.context.pr.title='Refine the public API'
    p.context.pr.body='Retain the documented caller behavior.'
    p.context.pr_facts={'title':'forged','body':'forged','files_changed':['foreign.py']}
    p.context.analysis_mode='static_only'
    ReviewRuntime(rule_engine=lambda *a,**kw:[]).run(p.context)
    assert p.context.pr_facts['title']==p.context.pr.title
    assert p.context.pr_facts['body_excerpt']==p.context.pr.body[:800]
    assert p.context.pr_facts['files_changed']==['app.py']
