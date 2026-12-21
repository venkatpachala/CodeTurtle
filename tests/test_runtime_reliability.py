"""Offline failure injection; threads are simulated load, never model latency."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from types import SimpleNamespace
import pytest
from core.review.budget import ReviewBudget,BudgetExceeded
from core.gateway.spend import SpendLedger,Reservation
from core.gateway.pricing import quote_nano
from core.review.jobs import JobStore,QueueFull
from core.review.checkpoints import BundleCheckpoints
from core.runtime.models import Bundle


def test_atomic_call_admission():
    budget=ReviewBudget(max_model_calls=4)
    gate=Barrier(16)
    def reserve(_):
        gate.wait()
        try:budget.reserve('x');return True
        except BudgetExceeded:return False
    with ThreadPoolExecutor(max_workers=16) as pool:rows=list(pool.map(reserve,range(16)))
    assert sum(rows)==budget.calls==4 and budget.prompt_chars==4


def test_cancelled_budget_cannot_forward_reserved_request():
    budget=ReviewBudget();budget.reserve('x');budget.cancel('worker_cancelled')
    with pytest.raises(BudgetExceeded,match='cancelled'):budget.provider_start()
    assert budget.provider_attempts==0 and budget.to_dict()['cancellation_reason']=='worker_cancelled'


def test_atomic_financial_reservations_and_reconciliation():
    unit=quote_nano('gpt-6-luna',1,1)
    ledger=SpendLedger(limit_nano=unit*3,lanes={'test':unit*3})
    gate=Barrier(16)
    def reserve(_):
        gate.wait()
        try:return ledger.reserve(lane='test',model='gpt-6-luna',prompt='not an exact count',max_output_tokens=1,qualified_input_tokens=1)
        except BudgetExceeded:return None
    with ThreadPoolExecutor(max_workers=16) as pool:rows=[r for r in pool.map(reserve,range(16)) if r]
    assert len(rows)==3 and ledger.committed()==unit*3
    def reconcile(_):
        try:ledger.reconcile(rows[0],{'input_tokens':1,'output_tokens':1},outcome='completed');return True
        except BudgetExceeded:return False
    with ThreadPoolExecutor(max_workers=8) as pool:done=list(pool.map(reconcile,range(8)))
    assert sum(done)==1 and ledger.outstanding_nano==2*unit and ledger.spent_nano==unit


def test_unqualified_estimated_cost_fails_closed():
    ledger=SpendLedger(limit_nano=100000,lanes={'test':100000})
    with pytest.raises(BudgetExceeded,match='unqualified'):ledger.reserve(lane='test',model='gpt-6-luna',prompt='x',max_output_tokens=1)
    assert ledger.requests==0


@pytest.mark.parametrize('details',[[],['bad'],42,'not usage'])
def test_malformed_usage_holds_charge_and_halts(details):
    ledger=SpendLedger(limit_nano=100000,lanes={'test':100000},allow_estimates=True)
    row=ledger.reserve(lane='test',model='gpt-6-luna',prompt='x',max_output_tokens=1)
    ledger.reconcile(row,{'input_tokens':1,'output_tokens':1,'input_tokens_details':details},outcome='completed')
    assert ledger.halted and ledger.missing_usage==1 and ledger.spent_nano==row.reserved_nano
    assert ledger.outstanding_nano==0


def test_foreign_or_mutated_reservations_cannot_change_balances():
    ledger=SpendLedger(limit_nano=100000,lanes={'test':100000},allow_estimates=True)
    row=ledger.reserve(lane='test',model='gpt-6-luna',prompt='x',max_output_tokens=1)
    before=ledger.committed()
    with pytest.raises(BudgetExceeded,match='foreign'):ledger.release_unsent(replace(row))
    row.reserved_nano+=1
    with pytest.raises(BudgetExceeded,match='altered'):ledger.reconcile(row,None,outcome='failed')
    assert ledger.committed()==before


def test_atomic_queue_backpressure_preserves_duplicate_admission(tmp_path):
    store=JobStore(tmp_path/'jobs.db',max_queued=3)
    gate=Barrier(12)
    def submit(n):
        gate.wait()
        try:return store.submit({'n':n})
        except QueueFull:return None
    with ThreadPoolExecutor(max_workers=12) as pool:rows=[r for r in pool.map(submit,range(12)) if r]
    assert len(rows)==3 and store.metrics()['queue_depth']==3
    assert store.submit(rows[0]['payload'])['id']==rows[0]['id']
    claim=store.claim();assert store.metrics()['active_reviews']==1
    store.cancel(claim['id']);store.finish(claim['id'],claim['token'],error='cancelled')
    store.submit({'other':True})
    with pytest.raises(QueueFull):store.retry(claim['id'])


def test_checkpoint_rejects_symlink_and_oversized_bytes(tmp_path):
    checkpoints=BundleCheckpoints(tmp_path,{'snapshot':'pinned'});bundle=Bundle(id='B1',paths=['app.py'])
    path=checkpoints._path(bundle);outside=tmp_path/'outside';outside.write_text('{}');path.symlink_to(outside)
    assert checkpoints.load(bundle) is None
    path.unlink();path.write_bytes(b' '*4_000_001)
    assert checkpoints.load(bundle) is None


def test_prelaunch_cancel_does_not_start_process(tmp_path,monkeypatch):
    import core.review.worker as worker
    monkeypatch.setattr(worker,'reviewer_identity',lambda:'trusted');monkeypatch.setattr(worker,'review_config',lambda:{})
    store=JobStore(tmp_path/'jobs.db');job=store.submit({'repo':'never','base_sha':'a','head_sha':'b','reviewer':'trusted','review_config':{},'static_only':True,'bundle_max':1,'timeout_seconds':5})
    original=store.claim
    def claim():
        row=original();store.cancel(row['id']);return row
    monkeypatch.setattr(store,'claim',claim)
    monkeypatch.setattr(worker.subprocess,'Popen',lambda *a,**k:pytest.fail('cancelled before launch'))
    assert worker.work_once(store)['state']=='cancelled'


def test_actual_serialized_openai_billing_identity_rejects_forgery():
    from core.gateway.providers.openai_provider import prepare,invoke_prepared
    call=prepare('bounded source',model='gpt-6-luna',effort='low',max_tokens=10)
    forged=replace(call,model='gpt-6.2-sol')
    with pytest.raises(BudgetExceeded,match='billing identity'):
        invoke_prepared(forged,api_key='test-not-real',transport=lambda *a:pytest.fail('must not forward'))


def test_gateway_nonretryable_error_redacts_payload(monkeypatch):
    from core.gateway.gateway import AIGateway
    gateway=AIGateway();calls=[]
    def fail(**kwargs):calls.append(1);raise ValueError('SECRET and source bytes must not escape')
    monkeypatch.setattr(gateway,'_get_provider',lambda *a:(SimpleNamespace(__name__='scripted',generate=fail),'same-model'))
    with pytest.raises(RuntimeError) as error:gateway.generate('x',retries=3)
    assert len(calls)==1 and 'SECRET' not in str(error.value)


def test_gateway_cancel_during_retry_backoff(monkeypatch):
    from core.gateway.gateway import AIGateway
    gateway=AIGateway();budget=ReviewBudget();budget.reserve('x');calls=[]
    def fail(**kwargs):calls.append(1);budget.cancel();raise TimeoutError()
    monkeypatch.setattr(gateway,'_get_provider',lambda *a:(SimpleNamespace(__name__='scripted',generate=fail),'same-model'))
    with pytest.raises(BudgetExceeded,match='cancelled'):gateway.generate('x',budget=budget,retries=3)
    assert len(calls)==1 and budget.provider_failures==1


def test_worker_interrupt_always_cleans_child(tmp_path,monkeypatch):
    import core.review.worker as worker
    import subprocess,sys
    store=JobStore(tmp_path/'jobs.db')
    payload={'repo':'fixture','reviewer':'trusted','review_config':{},'base_sha':'a','head_sha':'b','bundle_max':1,'static_only':True,'timeout_seconds':5}
    store.submit(payload)
    monkeypatch.setattr(worker,'reviewer_identity',lambda:'trusted')
    monkeypatch.setattr(worker,'review_config',lambda:{})
    original=subprocess.Popen;children=[]
    def controlled(*a,**k):
        process=original([sys.executable,'-c','import time; time.sleep(30)'],start_new_session=True)
        children.append(process);return process
    monkeypatch.setattr(worker.subprocess,'Popen',controlled)
    original_get=store.get
    def interrupt(job_id):
        if children:raise KeyboardInterrupt()
        return original_get(job_id)
    monkeypatch.setattr(store,'get',interrupt)
    with pytest.raises(KeyboardInterrupt):worker.work_once(store,poll_seconds=.01)
    assert children[0].poll() is not None


def test_provider_timeout_is_remaining_review_time(monkeypatch):
    from core.gateway.gateway import AIGateway
    from core.gateway.request import PreparedRequest
    gateway=AIGateway();seen=[];budget=ReviewBudget(max_wall_seconds=.2);budget.reserve('x')
    # Actual gateway dispatch contract; no transport/network/model execution.
    provider=SimpleNamespace(__name__='scripted.ollama_provider',prepare=lambda *a,**k:SimpleNamespace(request=PreparedRequest('{}','endpoint')))
    def invoke(call,*,admitted_count,timeout):
        seen.append(timeout);return SimpleNamespace(content='ok',usage={},metadata={})
    provider.invoke_prepared=invoke
    monkeypatch.setattr(gateway,'_get_provider',lambda *a:(provider,'pinned'))
    gateway.generate('x',budget=budget,retries=0)
    assert 0<seen[0]<=.2


def test_late_provider_response_cannot_become_success(monkeypatch):
    from core.gateway.gateway import AIGateway
    gateway=AIGateway();budget=ReviewBudget(max_wall_seconds=.02);budget.reserve('x')
    def late(**kwargs):time.sleep(.03);return SimpleNamespace(content='late',usage={},metadata={})
    monkeypatch.setattr(gateway,'_get_provider',lambda *a:(SimpleNamespace(__name__='scripted',generate=late),'pinned'))
    with pytest.raises(BudgetExceeded,match='deadline'):gateway.generate('x',budget=budget,retries=0)
    assert budget.calls==1


def test_worker_exception_links_existing_partial_artifact(tmp_path,monkeypatch):
    import core.review.worker as worker
    store=JobStore(tmp_path/'jobs.db');store.submit({'repo':'fixture','reviewer':'trusted','review_config':{},'base_sha':'a','head_sha':'b','bundle_max':1,'static_only':True,'timeout_seconds':5})
    monkeypatch.setattr(worker,'reviewer_identity',lambda:'trusted');monkeypatch.setattr(worker,'review_config',lambda:{})
    def process(argv,**kwargs):
        from pathlib import Path
        Path(argv[argv.index('--json-output')+1]).write_text('interrupted partial data')
        return SimpleNamespace(poll=lambda:0,returncode=0)
    monkeypatch.setattr(worker.subprocess,'Popen',process)
    result=worker.work_once(store)
    assert result['state']=='failed' and result['artifact'].endswith('review.json') and result['error']=='JSONDecodeError'


def test_concurrent_explicit_publication_is_serialized(tmp_path,monkeypatch):
    from core.output.publication import deliver_review,PublicationPlan
    from core.user_config import home_dir
    monkeypatch.setattr('core.user_config.home_dir',lambda:tmp_path)
    published=[];calls=[]
    plan=PublicationPlan(repo='org/repo',number=1,head_sha='a'*40,base_sha='b'*40,event='COMMENT',body='bounded',marker='unique-marker')
    def create(**kwargs):
        time.sleep(.02);calls.append(1)
        row=SimpleNamespace(user=SimpleNamespace(login='owner'),commit_id=plan.head_sha,body='unique-marker',state='COMMENTED',id=1,html_url='example')
        published.append(row);return row
    repo=SimpleNamespace(full_name='org/repo',get_commit=lambda sha:sha)
    pr=SimpleNamespace(number=1,base=SimpleNamespace(repo=repo,sha=plan.base_sha),head=SimpleNamespace(sha=plan.head_sha),update=lambda:None,get_reviews=lambda:list(published),create_review=create)
    with ThreadPoolExecutor(max_workers=6) as pool:results=list(pool.map(lambda _:deliver_review(pr,plan,dry_run=False,publisher_login='owner'),range(6)))
    assert len(calls)==1 and sum(r.status=='published' for r in results)==1
    assert sum(r.status=='already_published' for r in results)==5


def test_mutable_reservation_status_cannot_repeat_charge():
    ledger=SpendLedger(limit_nano=10000,lanes={'test':10000},allow_estimates=True)
    row=ledger.reserve(lane='test',model='gpt-6-luna',prompt='x',max_output_tokens=1)
    with pytest.raises(BudgetExceeded,match='outcome'):ledger.reconcile(row,None,outcome='outstanding')
    ledger.reconcile(row,None,outcome='failed');before=ledger.committed()
    row.status='outstanding'
    with pytest.raises(BudgetExceeded,match='already'):ledger.release_unsent(row)
    assert ledger.committed()==before and ledger.outstanding_nano==0


@pytest.mark.parametrize('seconds',[float('nan'),float('inf'),-1])
def test_invalid_deadlines_rejected(seconds):
    with pytest.raises(ValueError,match='deadline'):ReviewBudget(max_wall_seconds=seconds)


def test_nested_checkpoint_is_cache_miss(tmp_path):
    checkpoints=BundleCheckpoints(tmp_path,{'snapshot':'pinned'});bundle=Bundle(id='B1',paths=['app.py'])
    checkpoints._path(bundle).write_text('['*1100+'0'+']'*1100)
    assert checkpoints.load(bundle) is None


@pytest.mark.parametrize('cached',['2',1.2,True,-1])
def test_malformed_cache_usage_never_becomes_measured(cached):
    ledger=SpendLedger(limit_nano=100000,lanes={'test':100000},allow_estimates=True)
    row=ledger.reserve(lane='test',model='gpt-6-luna',prompt='x',max_output_tokens=1)
    ledger.reconcile(row,{'input_tokens':1,'output_tokens':1,'input_tokens_details':{'cached_tokens':cached}},outcome='completed')
    assert ledger.missing_usage==1 and ledger.halted


def test_exited_worker_leader_cannot_leave_live_descendant(tmp_path):
    import subprocess,sys,os,signal
    from pathlib import Path
    from core.review.worker import terminate_tree
    if os.name!='posix':pytest.skip('POSIX worker process-group qualification')
    sentinel=tmp_path/'child.pid'
    code="import subprocess,sys; p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)']); open(sys.argv[1],'w').write(str(p.pid))"
    process=subprocess.Popen([sys.executable,'-c',code,str(sentinel)],start_new_session=True)
    process.wait(timeout=5);child=int(sentinel.read_text())
    try:
        terminate_tree(process)
        for _ in range(100):
            status=Path(f'/proc/{child}/status')
            if not status.exists() or '\nState:\tZ' in status.read_text():break
            time.sleep(.01)
        else:pytest.fail('worker descendant remained live')
    finally:
        try:os.kill(child,signal.SIGKILL)
        except ProcessLookupError:pass


def test_qualified_bound_cannot_be_relabelled_estimated():
    ledger=SpendLedger(limit_nano=100000,lanes={'test':100000})
    row=ledger.reserve(lane='test',model='gpt-6-luna',prompt='x',max_output_tokens=10,qualified_input_tokens=1)
    row.estimator='estimated_utf8_bytes_div_3_not_exact'
    with pytest.raises(BudgetExceeded,match='altered'):
        ledger.reconcile(row,{'input_tokens':2,'output_tokens':1,'input_tokens_details':{'cached_tokens':2}},outcome='completed')
    assert ledger.outstanding_nano==row.reserved_nano


def test_existing_execution_service_receives_cancellation(verification_case,tmp_path,monkeypatch):
    from tests.test_behavioral_execution import setup_check
    from core.review.behavioral_execution import BubblewrapCheckRunner
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,BubblewrapCheckRunner())
    verifier.executable_verifier=service;seen=[]
    def execute(spec,provider,snapshot,*,deadline,cancelled):
        verifier.budget.cancel();seen.append(cancelled())
        raise BudgetExceeded('review cancelled')
    monkeypatch.setattr(service,'execute',execute)
    assert verifier.verify(c,None,[])=='UNCERTAIN' and seen==[True]
    assert verifier.records[-1].status=='budget_exhausted'


from tests.test_source_finding_verifier import verification_case
from tests.test_input_snapshot import repository


def test_qualified_boundary_cooperates_with_explicit_cancel():
    from core.review.behavioral_execution import BubblewrapCheckRunner
    runner=BubblewrapCheckRunner()
    if not runner.qualify()['qualified']:pytest.skip('actual existing Bubblewrap boundary unavailable')
    start=time.monotonic()
    result=runner._invoke(b'# trusted cancellation probe','while True: pass',cancelled=lambda:time.monotonic()-start>.05)
    assert result['status']=='cancelled' and result['cleanup'] and result['wall_seconds']<2


def test_openai_timeout_preserves_configured_transport_ceiling(monkeypatch):
    from config import settings
    from core.gateway.gateway import AIGateway
    from core.gateway.request import PreparedRequest
    budget=ReviewBudget(max_wall_seconds=10);budget.reserve('x');seen=[]
    monkeypatch.setattr(settings,'openai_timeout_seconds',1)
    provider=SimpleNamespace(__name__='scripted.openai_provider',prepare=lambda *a,**k:SimpleNamespace(request=PreparedRequest('{}','endpoint')))
    def invoke(call,*,admitted_count,timeout):
        seen.append(timeout);return SimpleNamespace(content='ok',usage={},metadata={})
    provider.invoke_prepared=invoke;gateway=AIGateway()
    monkeypatch.setattr(gateway,'_get_provider',lambda *a:(provider,'pinned'))
    gateway.generate('x',budget=budget,retries=0)
    assert seen==[1.0]
