"""A shared gateway budget across independent immutable work groups."""
import json
import threading
from types import SimpleNamespace
import pytest
from tests.test_input_snapshot import git
from tests.test_semantic_review import assessment
from core.input.snapshot import GitSnapshotProvider
from core.runtime.review_runtime import ReviewRuntime
from core.agent.bundle_agent import BundleAgent
from core.review.diagnostics import capture, ReviewDiagnostics


def context(root):
    git(root,'init')
    git(root,'config','user.name','review')
    git(root,'config','user.email','local@invalid')
    files=['alpha.py','omega.py']
    for i,p in enumerate(files):
        (root/p).write_text(f'def check{i}(x): return x\n')
    git(root,'add','.')
    git(root,'commit','-m','base')
    base=git(root,'rev-parse','HEAD')
    for i,p in enumerate(files):
        (root/p).write_text(f'def check{i}(x, strict=False): return x+1\n')
    git(root,'commit','-am','head')
    provider=GitSnapshotProvider(root)
    snap=provider.resolve(base)
    return SimpleNamespace(review_snapshot=snap,input_provider=provider,files_changed=files,
                           pr_base_sha=snap.base_sha,pr_head_sha=snap.head_sha,full_diff=provider.diff(snap))


@pytest.mark.parametrize('bad',[False,True])
def test_parallel_runtime(tmp_path,monkeypatch,bad):
    from config import settings
    monkeypatch.setattr(settings,'retrieval_profile','lexical')
    barrier=threading.Barrier(2,timeout=3)
    seen=[]
    def answer(prompt):
        packet=json.loads(prompt.split('\nPACKAGE\n')[1])
        u=packet['units'][0]
        seen.append((threading.get_ident(),u['path']))
        barrier.wait()
        if bad and u['path']=='alpha.py':
            raise RuntimeError('scripted failure')
        return json.dumps({'assessments':[assessment(u['unit_id'])]})
    engine=ReviewRuntime(agent=BundleAgent(llm=answer,discovery_protocol='semantic',max_steps=1))
    diag=ReviewDiagnostics('parallel')
    with capture(diag):
        result=engine.run(context(tmp_path))
    assert len({i for i,p in seen})==2
    assert len(result.agent_runs)==2 and result.provenance['budget']['calls']==2
    assert all(r['specialists']==['api_compatibility','behavior'] for r in result.agent_runs)
    sources = {o.id: o.path for o in result.source_observations}
    assert [{sources[ref] for ref in r['source_observation_refs']} for r in result.agent_runs] == [
        {'alpha.py'}, {'omega.py'},
    ]
    assert len({e['request_id'] for e in diag.to_dict()['events'] if e.get('request_id')})==2
    if bad:
        assert not result.approval_eligible
        assert any(r['status']=='VALID_EMPTY' for r in result.agent_runs)
        assert any(r['status']!='VALID_EMPTY' for r in result.agent_runs)
