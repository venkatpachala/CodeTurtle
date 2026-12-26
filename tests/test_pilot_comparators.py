"""Offline pilot adapters. Scripted provider transport, never native inference."""
import json
import pytest
from benchmark.pilot_comparators import capture_discovery, prepare_arm, extract_discovery
from core.agent.semantic import DISCOVER
from core.review.budget import ReviewBudget, BudgetExceeded
from tests.test_offline_discovery import _repo, _bundle


def _capture(tmp_path):
    provider, snapshot = _repo(tmp_path,
        {'api.py': 'def send(item):\n    return item\n',
         'caller.py': 'from api import send\ndef unchanged():\n    return send(1)\n'},
        {'api.py': 'def send(item, required):\n    return item\n',
         'caller.py': 'from api import send\ndef unchanged():\n    return send(1)\n'})
    bundle, tools = _bundle(provider, snapshot, ['api.py'])
    # Same authenticated diff excerpt for every arm.
    bundle.units[0]['excerpt'] = provider.diff(snapshot)
    budget = ReviewBudget()
    captured = capture_discovery(bundle, tools, budget=budget)
    return captured, tools, budget


def test_three_arms_share_native_discovery_contract_and_input_identity(tmp_path):
    capture, tools, budget = _capture(tmp_path)
    arms = [prepare_arm(capture, a, provider='openai', model='gpt-6.2-sol')
            for a in ('diff_only', 'repository_context', 'full_codeturtle')]
    bodies = [json.loads(x.call.request.payload) for x in arms]
    assert len({json.dumps(b['text']['format']['schema'], sort_keys=True) for b in bodies}) == 1
    assert all(b['model'] == 'gpt-6.2-sol' and b['reasoning'] == {'effort': 'low'} for b in bodies)
    assert all('temperature' not in b and 'top_p' not in b and b['store'] is False for b in bodies)
    packages = [json.loads(b['input'].split('\nPACKAGE\n', 1)[1]) for b in bodies]
    assert all(p['units'] == packages[0]['units'] for p in packages)
    assert packages[0]['impact_context'] == [] and packages[0]['call_binding_facts'] == []
    assert packages[1]['impact_context'] and 'unchanged' in json.dumps(packages[1]['impact_context'])
    assert 'caller.py' in bodies[1]['input'] and bodies[2]['input'] == capture.prompt
    assert budget.calls == 0 and budget.provider_attempts == 0  # only canonical retrieval preparation
    assert capture.preparation['retrieval_work']  # charged, not hidden/reset


def test_predictions_use_canonical_schema_and_never_become_verified_findings(tmp_path):
    cap, _, _ = _capture(tmp_path)
    body = {'assessments': [{'unit_id': 'CU-001', 'behavioral_delta': 'signature changed',
        'contract': 'call compatibility', 'contract_basis': 'source_inference', 'contract_reference': 'source',
        'outcome': 'no_regression_identified', 'evidence_refs': ['CU-001'], 'missing_evidence': [], 'hypothesis': None}]}
    parsed = extract_discovery(cap, json.dumps(body))
    assert parsed['raw_assessments'] and parsed['raw_hypotheses'] == []
    assert parsed['final_verified_findings'] is None
    with pytest.raises(ValueError):extract_discovery(cap, json.dumps({'assessments': []}))
    body['assessments'][0]['unit_id'] = 'foreign'
    with pytest.raises(ValueError):extract_discovery(cap, json.dumps(body))


def test_ollama_prepared_payload_and_character_limits(tmp_path):
    cap, _, _ = _capture(tmp_path)
    p = prepare_arm(cap, 'diff_only', provider='ollama', model='qwen2.5-coder:7b')
    body = json.loads(p.call.request.payload)
    assert body['model'] == 'qwen2.5-coder:7b' and body['options']['temperature'] == 0
    assert body['options']['num_ctx'] == 8192 and body['options']['num_predict'] == 1100
    assert body['format'] == cap.schema.model_json_schema()
    with pytest.raises(BudgetExceeded):prepare_arm(cap, 'diff_only', provider='openai', model='gpt-6.2-sol', character_cap=1)
    with pytest.raises(ValueError):prepare_arm(cap, 'unknown', provider='openai', model='gpt-6.2-sol')


def test_serialized_openai_boundary_and_real_shared_reservation_mechanics(tmp_path, monkeypatch):
    from core.gateway.providers.openai_provider import invoke_prepared
    from core.gateway import spend
    ledger = spend.SpendLedger(allow_estimates=True, limit_nano=1_000_000_000,
                              lanes={'sol_baseline': 1_000_000_000})
    monkeypatch.setattr(spend, '_LEDGER', ledger)
    cap, _, budget = _capture(tmp_path)
    seen = []
    def transport(url, headers, payload, timeout):
        seen.append(payload.decode())
        # No invented usage; absence must remain unknown and halt further spend.
        return 200, json.dumps({'status':'completed','output':[{'type':'message','content':[
            {'type':'output_text','text':'{}'}]}]}).encode()
    arm = prepare_arm(cap, 'repository_context', provider='openai', model='gpt-6.2-sol')
    budget.reserve(arm.call.prompt, lane='discovery')
    response = invoke_prepared(arm.call, transport=transport, api_key='offline-dummy-not-a-key')
    assert seen == [arm.call.request.payload]
    assert budget.calls == 1 and budget.prompt_chars == len(arm.call.prompt)
    assert ledger.requests == 1 and ledger.missing_usage == 1 and ledger.halted
    assert response.usage['prompt_tokens'] is None and response.usage['completion_tokens'] is None
    with pytest.raises(BudgetExceeded):invoke_prepared(arm.call, transport=transport, api_key='offline-dummy-not-a-key')
    assert len(seen) == 1


def test_current_financial_authority_blocks_unqualified_native_transmission(tmp_path, monkeypatch):
    from core.gateway import spend
    from core.gateway.providers.openai_provider import invoke_prepared
    ledger = spend.SpendLedger(limit_nano=1_000_000_000, lanes={'sol_baseline':1_000_000_000})
    monkeypatch.setattr(spend, '_LEDGER', ledger)
    cap, _, _ = _capture(tmp_path)
    arm = prepare_arm(cap, 'full_codeturtle', provider='openai', model='gpt-6.2-sol')
    def forbidden(*args):raise AssertionError('must not transmit')
    with pytest.raises(BudgetExceeded, match='unqualified'):
        invoke_prepared(arm.call, transport=forbidden, api_key='offline-dummy-not-a-key')
    assert ledger.requests == 0


def test_full_default_runtime_request_and_prediction_records(tmp_path, monkeypatch):
    from core.review import preview
    from core.gateway.providers import openai_provider
    from core.gateway import spend
    from config import settings
    monkeypatch.setattr(settings, 'llm_backend', 'openai')
    monkeypatch.setattr(settings, 'openai_model', 'gpt-6.2-sol')
    monkeypatch.setattr(settings, 'openai_reasoning_effort', 'low')
    monkeypatch.setenv('OPENAI_API_KEY','offline-dummy-not-a-key')
    monkeypatch.setattr(spend, '_LEDGER', spend.SpendLedger(allow_estimates=True,
        limit_nano=1_000_000_000, lanes={'sol_baseline':1_000_000_000}))
    seen=[]
    def transport(url, headers, payload, timeout):
        body=json.loads(payload);seen.append(body)
        package=json.loads(body['input'].split('\nPACKAGE\n',1)[1])
        rows=[dict(unit_id=u['unit_id'],behavioral_delta='signature changed',contract='not assessed',
                   contract_basis='unknown',contract_reference='unknown',outcome='unassessed',
                   evidence_refs=[u['unit_id']],missing_evidence=['semantic judgment intentionally not performed'],
                   hypothesis=None) for u in package['units']]
        return 200,json.dumps({'status':'completed','output':[{'type':'message','content':[
            {'type':'output_text','text':json.dumps({'assessments':rows})}]}]}).encode()
    monkeypatch.setattr(openai_provider,'_post',transport)
    provider,snapshot=_repo(tmp_path,{'api.py':'def send(item):\n    return item\n','caller.py':'from api import send\ndef unchanged():\n    return send(1)\n'},
        {'api.py':'def send(item, required):\n    return item\n','caller.py':'from api import send\ndef unchanged():\n    return send(1)\n'})
    result=preview.local_review(provider.root,snapshot.base_sha,snapshot.head_sha,tmp_path/'review.json',model=True,calls=1)
    assert len(seen)==1 and seen[0]['input'].startswith(DISCOVER)
    assert 'caller.py' in seen[0]['input'] and 'unchanged' in seen[0]['input']
    assert result.provenance['budget']['calls']==1 and not result.approval_eligible
    assert result.policy_outcome.review_disposition in {'NEEDS_REVIEW','INCONCLUSIVE'}
    assert 'semantic judgment intentionally not performed' in json.dumps(result.to_dict())


def test_oracle_and_future_source_are_outside_snapshot_tools_and_wire(tmp_path):
    from core.input.snapshot import InputError, SourceNotFound
    from tests.test_input_snapshot import git
    oracle = tmp_path/'oracle.json'
    oracle.write_text('EVALUATOR_ONLY_CANARY_AND_SUBSEQUENT_FIX')
    provider,snapshot=_repo(tmp_path,{'api.py':'def work(value):\n    return value\n'},
        {'api.py':'def work(value, other):\n    return value\n'})
    (provider.root/'future_fix.py').write_text('FUTURE_FIX_CANARY = 1\n')
    git(provider.root,'add','future_fix.py');git(provider.root,'commit','-m','review comment oracle canary')
    bundle,tools=_bundle(provider,snapshot,['api.py']);bundle.units[0]['excerpt']=provider.diff(snapshot)
    cap=capture_discovery(bundle,tools,budget=ReviewBudget())
    for arm in ('diff_only','repository_context','full_codeturtle'):
        wire=prepare_arm(cap,arm,provider='openai',model='gpt-6.2-sol').call.request.payload
        assert 'EVALUATOR_ONLY_CANARY' not in wire and 'FUTURE_FIX_CANARY' not in wire
        assert 'review comment oracle canary' not in wire
    with pytest.raises(InputError):provider.read(snapshot,'../oracle.json')
    with pytest.raises(SourceNotFound):provider.read(snapshot,'future_fix.py')
    with pytest.raises(InputError):provider.read(snapshot,'api.py',side='future')


def test_cross_unit_only_citations_are_not_the_canonical_discovery_contract(tmp_path):
    from dataclasses import replace
    from core.agent.semantic import _assessment_schema
    cap,_,_=_capture(tmp_path)
    package=json.loads(cap.prompt.split('\nPACKAGE\n',1)[1])
    package['units'].append({**package['units'][0], 'unit_id':'CU-002'})
    cap=replace(cap,prompt=DISCOVER+'\nPACKAGE\n'+json.dumps(package),schema=_assessment_schema(('CU-001','CU-002')))
    rows=[dict(unit_id=uid,behavioral_delta='changed',contract='unknown',contract_basis='unknown',
               contract_reference='unknown',outcome='unassessed',evidence_refs=[other],
               missing_evidence=['not assessed'],hypothesis=None)
          for uid,other in [('CU-001','CU-002'),('CU-002','CU-001')]]
    with pytest.raises(ValueError,match='own admitted unit'):extract_discovery(cap,json.dumps({'assessments':rows}))


def test_actual_runtime_diff_units_are_the_baseline_not_handwritten_excerpts(tmp_path):
    from benchmark.pilot_comparators import capture_review
    provider,snapshot=_repo(tmp_path,{'api.py':'def send(item):\n    return item\n',
        'caller.py':'from api import send\ndef unchanged():\n    return send(1)\n'},
        {'api.py':'def send(item, required):\n    return item\n',
        'caller.py':'from api import send\ndef unchanged():\n    return send(1)\n'})
    cap=capture_review(provider,snapshot)
    wire=prepare_arm(cap,'diff_only',provider='openai',model='gpt-6.2-sol').call.request.payload
    p=json.loads(json.loads(wire)['input'].split('\nPACKAGE\n',1)[1])
    assert p['units'] and all('@@' in u['excerpt'] and '+def send' in u['excerpt'] for u in p['units'])
    assert 'def unchanged(' not in json.dumps(p) and 'caller.py' not in wire
    assert 'unchanged' in cap.prompt and 'caller.py' in cap.prompt


def test_canonical_parser_and_authority_reference_transport(tmp_path):
    from dataclasses import replace
    from core.agent.semantic import _assessment_schema
    cap,_,_=_capture(tmp_path)
    package=json.loads(cap.prompt.split('\nPACKAGE\n',1)[1]);package['explicit_requirements']=[{'id':'R1','text':'public compatibility'}]
    cap=replace(cap,prompt=DISCOVER+'\nPACKAGE\n'+json.dumps(package),schema=_assessment_schema(('CU-001',),package['explicit_requirements']))
    row=dict(unit_id='CU-001',behavioral_delta='changed',contract='public compatibility',contract_basis='explicit_requirement',
             contract_reference='R1 (api.py)',outcome='unassessed',evidence_refs=['CU-001'],missing_evidence=['not assessed'],hypothesis=None)
    raw='```json\n'+json.dumps({'assessments':[row]})+'\n```'
    result=extract_discovery(cap,raw)
    assert result['raw_assessments'][0]['contract_reference']=='R1'
    row['contract_reference']='R2'
    with pytest.raises(ValueError,match='authority'):extract_discovery(cap,json.dumps({'assessments':[row]}))


def test_comparisons_preserve_current_navigation_and_specialist_instruction(tmp_path):
    from benchmark.pilot_comparators import capture_review
    from core.review.source_tools import GUIDE
    from dataclasses import replace
    provider, snapshot = _repo(tmp_path, {'api.py': 'def f(x): return x\n'},
                               {'api.py': 'def f(x, y): return x\n'})
    captured = capture_review(provider, snapshot)
    prefix = captured.prompt.split('\nPACKAGE\n', 1)[0]
    assert GUIDE in prefix
    for arm in ('diff_only', 'repository_context', 'full_codeturtle'):
        call = prepare_arm(captured, arm, provider='openai', model='gpt-6.2-sol')
        assert json.loads(call.call.request.payload)['input'].split('\nPACKAGE\n', 1)[0] == prefix
    with pytest.raises(ValueError, match='canonical'):
        prepare_arm(replace(captured, prompt='Injected instruction' + captured.prompt),
                    'diff_only', provider='openai', model='gpt-6.2-sol')
