from dataclasses import replace
from core.runtime.models import Candidate
from core.runtime.verify_loop import verify_candidates
from core.verification.diff_index import build_diff_index

DIFF='diff --git a/service.py b/service.py\n--- a/service.py\n+++ b/service.py\n@@ -1,2 +1,2 @@\n def process(enabled):\n-    return not enabled\n+    return enabled\n'
def candidates(n):
    return [Candidate(bundle_id='B',candidate_id=f'C-{i}',file='service.py',symbol='process',start_line=2,title='Incorrect flag result',claim='Caller receives wrong flag',existing_code='return enabled',invariant='Caller receives the inverted flag',violating_condition='process(True)',expected='False',actual='True',execution_path=['process'],confidence=.9)for i in range(n)]
def test_unresolved_candidates_consume_attempt_quota():
    seen=[]
    kept,dropped=verify_candidates(candidates(7),index=build_diff_index(DIFF),source_verifier=lambda c,*_:seen.append(c.candidate_id)or'UNCERTAIN')
    assert seen==['C-0','C-1','C-2']
    assert not kept
    assert [d['drop_reason']for d in dropped]==['unproven']*3+['verification_limit']*4

import pytest
from types import SimpleNamespace
from core.review.budget import ReviewBudget, BudgetExceeded
from core.review.diagnostics import ReviewDiagnostics, capture
from tests.test_source_finding_verifier import verification_case, candidate
from tests.test_input_snapshot import repository


def test_budget_denied_inside_request_remains_deferred_not_provider_error(verification_case):
    from core.verification.source_verifier import SourceFindingVerifier
    provider, snapshot = verification_case()
    budget = ReviewBudget()
    def denied(_):
        raise BudgetExceeded('provider admission denied')
    verifier = SourceFindingVerifier(provider, snapshot, denied, budget)
    assert verifier.verify(candidate(), None, []) == 'UNCERTAIN'
    record = verifier.records[0]
    assert record.status == 'budget_exhausted'
    assert record.attempts[0].assessment.disposition == 'deferred'
    assert record.attempts[0].assessment.reason_category == 'budget'
    assert budget.provider_attempts == budget.provider_failures == 0


def test_wall_expiration_between_reservation_and_provider_admission(verification_case, monkeypatch):
    import core.review.budget as budget_module
    from core.gateway.gateway import AIGateway
    from core.verification.source_verifier import SourceFindingVerifier
    provider, snapshot = verification_case()
    now = [0.0]
    monkeypatch.setattr(budget_module.time, 'monotonic', lambda: now[0])
    budget = ReviewBudget(started=0.0, max_wall_seconds=1)
    seen = []
    fake = SimpleNamespace(__name__='offline.provider', generate=lambda **_: seen.append(1))
    monkeypatch.setattr(AIGateway, '_get_provider', lambda *_: (fake, 'offline'))
    def complete(prompt):
        now[0] = 1.0
        return AIGateway().generate(prompt, retries=0, budget=budget).content
    verifier = SourceFindingVerifier(provider, snapshot, complete, budget)
    assert verifier.verify(candidate(), None, []) == 'UNCERTAIN'
    assert budget.calls == 1 and not seen
    assert budget.provider_attempts == budget.provider_failures == 0
    assert verifier.records[0].attempts[0].assessment.disposition == 'deferred'


@pytest.mark.parametrize('limit', [0, 1, 3])
def test_exact_attempt_boundaries_and_shared_quota_across_batches(limit):
    budget = ReviewBudget(max_verification_attempts=limit)
    seen = []
    def verify(c, *_):
        seen.append(c.candidate_id)
        return 'UNCERTAIN'
    for item in candidates(5):
        verify_candidates([item], index=build_diff_index(DIFF), budget=budget, source_verifier=verify)
    assert len(seen) == budget.verification_work['attempted'] == limit
    assert budget.verification_work['deferred'] == 5 - limit

@pytest.mark.parametrize('status',['UNCERTAIN','DISPROVED'])
def test_attempts_survivors_and_deferred_are_distinct(status):
    budget=ReviewBudget(max_verification_attempts=2,max_verification_survivors=4)
    seen=[]
    kept,drops=verify_candidates(candidates(5),index=build_diff_index(DIFF),budget=budget,source_verifier=lambda c,*_:seen.append(c.candidate_id)or status)
    assert len(seen)==2 and not kept
    assert budget.verification_work==dict(admitted=5,attempted=2,survivors=0,refuted=0,unresolved=2,failed=0,deferred=3,exhausted=0,verified=0,deterministic=0)
    assert all(d['assessment']['work_status']=='deferred'for d in drops[2:])


def test_survivor_limit_independent_of_attempt_limit():
    budget=ReviewBudget(max_verification_attempts=5,max_verification_survivors=2)
    answers=iter(['UNCERTAIN','VERIFIED','VERIFIED'])
    kept,drops=verify_candidates(candidates(5),index=build_diff_index(DIFF),budget=budget,source_verifier=lambda *_:next(answers))
    assert len(kept)==2 and len(drops)==3
    assert budget.verification_work['attempted']==3
    assert budget.verification_work['verified']==budget.verification_work['survivors']==2
    assert budget.verification_work['deferred']==2


def test_invalid_admission_does_not_consume_attempt():
    budget=ReviewBudget(max_verification_attempts=1)
    items=candidates(2);items[0]=replace(items[0],existing_code='absent snippet')
    seen=[]
    verify_candidates(items,index=build_diff_index(DIFF),budget=budget,source_verifier=lambda c,*_:seen.append(c.candidate_id)or'UNCERTAIN')
    assert seen==['C-1'] and budget.verification_work['attempted']==1


def test_deterministic_work_and_runtime_failure_are_bounded(monkeypatch):
    import core.runtime.verify_loop as loop
    monkeypatch.setattr(loop,'source_proves_config_regression',lambda *_:True)
    budget=ReviewBudget(max_verification_attempts=2)
    seen=[]
    def record(c,*_):
        seen.append(c.candidate_id)
        raise OSError('failed source capture')
    kept,drops=verify_candidates(candidates(4),index=build_diff_index(DIFF),budget=budget,source_check_recorder=record)
    assert not kept and len(seen)==2
    assert budget.verification_work['failed']==budget.verification_work['deterministic']==2
    assert budget.provider_attempts==budget.calls==0
    assert drops[0]['assessment']['work_status']=='failed'


def test_graph_failures_consume_existing_graph_quota():
    from core.runtime.verify_loop import _graph_disproves, MAX_GRAPHIFY
    seen=[]
    class Client:
        def get_node(self,_):
            seen.append(1)
            raise OSError('unavailable')
    budget=[0]
    for _ in range(10):_graph_disproves(Client(),'process','contract',budget)
    assert len(seen)==budget[0]==MAX_GRAPHIFY

@pytest.mark.parametrize('mode',['off','on','broken'])
def test_trace_identity_and_diagnostic_noninterference(mode):
    class Broken(ReviewDiagnostics):
        def record(self,*a,**kw):raise RuntimeError('recorder unavailable')
    diag=None if mode=='off'else (Broken if mode=='broken'else ReviewDiagnostics)('quota-test')
    budget=ReviewBudget(max_verification_attempts=2)
    with capture(diag):
        kept,drops=verify_candidates(candidates(4),index=build_diff_index(DIFF),budget=budget,source_verifier=lambda *_:'UNCERTAIN')
    assert not kept and [d['candidate_id']for d in drops]==['C-0','C-1','C-2','C-3']
    assert budget.verification_work['attempted']==2 and budget.verification_work['deferred']==2
    if mode=='on':
        events=diag.to_dict()['events']
        assert [e['candidate_id']for e in events if e['event']=='verification.started']==['C-0','C-1']
        assert [e['candidate_id']for e in events if e['event']=='verification.finished']==['C-0','C-1']
        assert [e['candidate_id']for e in events if e['event']=='verification.deferred']==['C-2','C-3']


def test_gateway_retry_reservations_and_real_provider_failures(monkeypatch):
    from core.gateway.gateway import AIGateway
    import importlib
    module=importlib.import_module("core.gateway.gateway")
    budget=ReviewBudget(max_model_calls=2);budget.reserve('prompt')
    calls=[]
    def fail(**_):calls.append(1);raise ConnectionError('offline fake provider')
    provider=SimpleNamespace(__name__='offline.provider',generate=fail)
    monkeypatch.setattr(AIGateway,'_get_provider',lambda *_:(provider,'offline'))
    monkeypatch.setattr(module.time,'sleep',lambda _:None)
    monkeypatch.setattr(budget._cancelled,'wait',lambda _:False) # Scripted backoff; not model latency.
    with pytest.raises(BudgetExceeded):AIGateway().generate('prompt',retries=3,budget=budget)
    assert len(calls)==budget.calls==budget.provider_attempts==budget.provider_failures==2
    assert budget.provider_successes==0


def test_provider_no_reservation_does_not_invoke(monkeypatch):
    from core.gateway.gateway import AIGateway
    calls=[];provider=SimpleNamespace(__name__='offline.provider',generate=lambda **_:calls.append(1))
    monkeypatch.setattr(AIGateway,'_get_provider',lambda *_:(provider,'offline'))
    with pytest.raises(BudgetExceeded):AIGateway().generate('prompt',budget=ReviewBudget())
    assert not calls


def test_exhaustion_inside_attempt_and_refutation_validator_failure():
    for error in (BudgetExceeded('no call left'),OSError('capture failed')):
        budget=ReviewBudget(max_verification_attempts=1)
        def fail(*_):raise error
        _,drops=verify_candidates(candidates(2),index=build_diff_index(DIFF),budget=budget,source_verifier=fail)
        assert budget.verification_work['exhausted'if isinstance(error,BudgetExceeded)else'failed']==1
        assert budget.verification_work['deferred']==1
        assert drops[0]['assessment']['work_status']=='deferred'if isinstance(error,BudgetExceeded)else drops[0]['assessment']['work_status']=='failed'
    budget=ReviewBudget()
    def invalid_record(_):raise ValueError('corrupt producer')
    kept,drops=verify_candidates(candidates(1),index=build_diff_index(DIFF),budget=budget,source_verifier=lambda *_:'DISPROVED',refutation_validator=invalid_record)
    assert not kept and budget.verification_work['failed']==1
    assert drops[0]['verify_status']=='uncertain'


def test_successful_deterministic_shortcuts_count_even_with_unused_model(monkeypatch):
    import core.runtime.verify_loop as loop
    monkeypatch.setattr(loop,'source_proves_config_regression',lambda *_:True)
    budget=ReviewBudget()
    kept,_=verify_candidates(candidates(4),index=build_diff_index(DIFF),budget=budget,llm=lambda _:pytest.fail('no provider call'))
    assert len(kept)==3 and budget.verification_work['deterministic']==3
    assert budget.calls==budget.provider_attempts==0


def test_gateway_success_and_postprocessing_failure_are_not_double_counted(monkeypatch):
    import importlib
    module=importlib.import_module('core.gateway.gateway')
    provider=SimpleNamespace(__name__='offline.provider',generate=lambda **_:SimpleNamespace(usage={},content='ok',metadata={}))
    monkeypatch.setattr(module.AIGateway,'_get_provider',lambda *_:(provider,'offline'))
    budget=ReviewBudget();budget.reserve('prompt')
    assert module.AIGateway().generate('prompt',retries=0,budget=budget).content=='ok'
    assert budget.provider_attempts==budget.provider_successes==1 and budget.provider_failures==0
    for malformed in (SimpleNamespace(content='ok',metadata={}),
                      SimpleNamespace(content='ok',usage={},metadata=['invalid'])):
        provider.generate=lambda **_:malformed
        budget=ReviewBudget();budget.reserve('prompt')
        diagnostics=ReviewDiagnostics('postprocessing-failure')
        with capture(diagnostics), pytest.raises(Exception):
            module.AIGateway().generate('prompt',retries=0,budget=budget)
        assert budget.provider_attempts==budget.provider_successes==budget.gateway_failures==1
        assert budget.provider_failures==0
        events=diagnostics.to_dict()['events']
        assert sum(e['event']=='provider.attempt'for e in events)==budget.provider_attempts
        assert sum(e['event']=='provider.succeeded'for e in events)==budget.provider_successes
        assert sum(e['event']=='gateway.failed'for e in events)==budget.gateway_failures
