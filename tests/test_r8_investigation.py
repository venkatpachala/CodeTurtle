"""Deterministic investigation controls against inert, pinned Git sources."""
import hashlib
import json
from types import SimpleNamespace

import pytest

from core.agent.bundle_agent import BundleAgent
from core.agent.hypothesis import ReviewHypothesis
from core.agent.semantic import ChangeAssessment, RegressionLead
from core.domain.finding_verification import DispositionAssessment
from core.domain.observations import observation_id
from core.intent.observations import collect_observations
from core.review import investigation
from core.review.evidence_transport import EvidenceView, admit_investigation, resolve_evidence_context
from tests.test_hypothesis_investigation import observed_proof
from tests.test_investigation_evidence_admission import captured_case
from tests.test_semantic_review import assessment, pinned_tools, proof_for
from tests.test_input_snapshot import git


def resolve(tools, context, symbol):
    view = tools.evidence_view
    resolved = resolve_evidence_context(context, view, paths=('app.py',), candidate_path='app.py')
    admission = admit_investigation(context, resolved, view, paths=('app.py',), path='app.py', symbol=symbol)
    return resolved, admission


def prepare(bundle, tools, symbol, trigger, resolved, admission):
    hypothesis = ReviewHypothesis(id='H-001', bundle_id=bundle.id, file='app.py', symbol=symbol,
        observation='Operation changed', hypothesis='The transition violates the proposed contract',
        root_cause_id='boundary-root')
    lead = RegressionLead(symbol=symbol, trigger=trigger,
        expected={'kind': 'return_value', 'property': 'return_value', 'value': 'True'},
        suspected={'kind': 'return_value', 'property': 'return_value', 'value': 'False'})
    return investigation.prepare(hypothesis, lead, ChangeAssessment.model_validate(assessment(regression=True)),
                                 tools, bundle, [], resolved, admission=admission)


PROOF_STATUS = DispositionAssessment(work_status='completed', protocol_status='valid', evidence_status='valid')


@pytest.mark.parametrize('side', ['base', 'head'])
def test_reuse_whole_operation_keeps_dependency_truncation(tmp_path, monkeypatch, side):
    _, tools, _ = captured_case(tmp_path)
    expected = next(o for o in tools.evidence_view.observations.values() if o.revision_side == side)

    def repeated_lookup(*args, **kwargs):
        pytest.fail('Compatible admitted source must be reused')

    monkeypatch.setattr(tools, 'read_source', repeated_lookup)
    result = investigation.source_window(tools, 'app.py', 'request', side, 2)
    assert result['reused_observation_id'] == expected.id
    assert result['revision_sha'] == expected.revision_sha
    assert (result['start_line'], result['end_line']) == (expected.start_line, expected.end_line)
    assert result['status'] == 'truncated'
    assert 'transform' in result['unresolved_dependencies']


def test_four_directional_obligations_stable_and_not_discharged_by_model(tmp_path):
    bundle, tools, context = captured_case(tmp_path)
    resolved, admission = resolve(tools, context, 'request')
    assert admission.admitted
    duplicate = SimpleNamespace(observations=resolved.observations, packet=resolved.packet,
                                gaps=(*reversed(resolved.gaps), *resolved.gaps))
    row = prepare(bundle, tools, 'request', 'request()', resolved, admission)
    gaps = [o for o in row['obligations'] if o['role'].startswith('evidence:')]
    assert len(gaps) == len({o['id'] for o in gaps}) == 4
    assert {(o['side'], o['reason']) for o in gaps} == {
        (side, reason) for side in ('base', 'head')
        for reason in ('required source path unavailable or incomplete', 'incomplete source scope')
    }
    assert all(o['revision_sha'] == tools.snapshot.revision(o['side']) for o in gaps)
    assert all(o['root_cause_id'] == 'boundary-root' and o['operation'] == 'request' for o in gaps)
    assert all(o['resolution_attempts'][0]['status'] == 'partially_resolved' for o in gaps)
    reordered = prepare(bundle, tools, 'request', 'request()', duplicate, admission)
    assert {o['id'] for o in reordered['obligations']} == {o['id'] for o in row['obligations']}
    assert len(reordered['obligations']) == len(row['obligations'])
    assert investigation.conclude(row, observed_proof(), PROOF_STATUS, validated_support=True) == 'unresolved'
    assert row['investigation_termination'] == 'unsupported_invocation'
    assert row['candidate_withheld']['reason'] == 'required source path unavailable or incomplete'
    assert set(row['candidate_withheld']['obligation_ids']) == {o['id'] for o in gaps}
    assert not row['pending_verification_obligations']
    assert not resolved.complete


def observation(full, *, body, first, scope, symbol):
    return full.model_copy(update={
        'id': observation_id(full.snapshot_id, full.revision_side, full.path, body, 'truncated',
                             start_line=first, scope=scope, symbol=symbol),
        'text': body, 'start_line': first, 'end_line': first + len(body.splitlines()) - 1,
        'excerpt_sha256': hashlib.sha256(body.encode()).hexdigest(),
        'status': 'truncated', 'scope': scope, 'scope_symbol': symbol,
    })


@pytest.mark.parametrize('invalid', [None, 'wrong_hash', 'wrong_scope', 'wrong_revision', 'foreign_reference'])
def test_exact_full_source_can_replace_partial_operation_reference(tmp_path, invalid):
    bundle, tools = pinned_tools(tmp_path)
    full, _ = collect_observations(tools.provider, tools.snapshot, ('app.py',))
    head = next(o for o in full if o.revision_side == 'head')
    partial = observation(head, body=head.text.splitlines()[1], first=2,
                          scope='window' if invalid == 'wrong_scope' else 'python_function', symbol='request')
    if invalid == 'wrong_hash':
        partial = partial.model_copy(update={'file_sha256': '0' * 64})
    elif invalid == 'wrong_revision':
        partial = partial.model_copy(update={'revision_sha': tools.snapshot.base_sha})
    view = tools.evidence_view = EvidenceView(tools.provider, tools.snapshot, observations=(*full, partial))
    context = view.context(('app.py',), bundle_id=bundle.id, origin_id='H-001', observations=(*full, partial))
    if invalid == 'foreign_reference':
        ref = context.sources[-1].model_copy(update={'snapshot_id': '0' * 64})
        context = context.model_copy(update={'sources': (*context.sources[:-1], ref)})
    revised, attempts = investigation.reconcile_source_references(
        context, view, paths=('app.py',), path='app.py', symbol='request')
    if invalid:
        assert revised == context and not attempts
        return
    assert [o.observation_id for o in revised.sources] == [o.id for o in full]
    assert attempts[0]['from_observation'] == partial.id
    assert attempts[0]['to_observation'] == head.id
    assert view.observations[partial.id].status == 'truncated'
    assert resolve(tools, revised, 'request')[0].complete
    assert not resolve(tools, context, 'request')[0].complete


def test_complete_file_does_not_discharge_external_dependency(tmp_path):
    _, tools, context = captured_case(tmp_path)
    full, _ = collect_observations(tools.provider, tools.snapshot, ('app.py',), max_lines=250)
    assert all(o.status == 'success' for o in full)
    tools.evidence_view.register(full)
    revised, attempts = investigation.reconcile_source_references(context, tools.evidence_view,
        paths=('app.py',), path='app.py', symbol='request')
    assert revised == context and not attempts
    assert not resolve(tools, revised, 'request')[0].complete


def test_runtime_carries_reconciled_observation_to_serialized_proof(tmp_path):
    bundle, tools = pinned_tools(tmp_path)
    full, _ = collect_observations(tools.provider, tools.snapshot, ('app.py',))
    head = next(o for o in full if o.revision_side == 'head')
    partial = observation(head, body=head.text.splitlines()[1], first=2,
                          scope='python_function', symbol='request')
    tools.evidence_view = EvidenceView(tools.provider, tools.snapshot, observations=(*full, partial))
    tools.source_observations.update({o.id: o for o in (*full, partial)})
    proof_packets = []

    def respond(prompt):
        if 'source_spans' in prompt:
            proof_packets.append(json.loads(prompt.split('\nPACKAGE\n', 1)[1]))
            return json.dumps(proof_for(prompt))
        return json.dumps({'assessments': [assessment(regression=True)]})

    result = BundleAgent(llm=respond, discovery_protocol='semantic').run_result(bundle, tools)
    assert len(proof_packets) == 1
    assert {span['side'] for span in proof_packets[0]['source_spans']} == {'base', 'head'}
    assert proof_packets[0]['investigation']['evidence_admission']['strict_verification_complete']
    row = result.proof_runs[0]['investigation']
    assert row['source_resolution'][0]['to_observation'] == head.id
    assert row['source_resolution'][0]['from_observation'] == partial.id
    assert row['disposition'] == 'supported' and row['semantic_correctness'] == 'not_verified'
    assert len(result.candidates) == 1
    assert partial.id not in {ref.observation_id for ref in result.candidates[0].evidence_context.sources}


def test_candidate_scope_resolves_while_verification_keeps_original_gaps(tmp_path):
    bundle, tools = pinned_tools(tmp_path)
    (tmp_path / 'app.py').write_text('def score(x):\n    return x <= 5\n')
    git(tmp_path, 'commit', '-am', 'base predicate')
    base = git(tmp_path, 'rev-parse', 'HEAD')
    (tmp_path / 'app.py').write_text('def score(x):\n    return x < 5\n')
    git(tmp_path, 'commit', '-am', 'head predicate')
    tools.snapshot = tools.provider.resolve(base)
    full, _ = collect_observations(tools.provider, tools.snapshot, ('app.py',))
    # Exact full-file bytes are present while declared coverage is incomplete.
    captures = tuple(observation(o, body=o.text, first=1, scope='file', symbol='') for o in full)
    view = tools.evidence_view = EvidenceView(tools.provider, tools.snapshot, observations=captures)
    context = view.context(('app.py',), bundle_id=bundle.id, origin_id='H-001', observations=captures)
    resolved, admission = resolve(tools, context, 'score')
    assert admission.admitted and not resolved.complete
    row = prepare(bundle, tools, 'score', 'score(x=5)', resolved, admission)
    assert investigation.conclude(row, observed_proof(), PROOF_STATUS, validated_support=True) == 'supported'
    assert row['investigation_termination'] == 'candidate_scope_resolved'
    assert len(row['pending_verification_obligations']) == 4
    assert row['semantic_correctness'] == 'not_verified'
    assert not resolve(tools, context, 'score')[0].complete
    row = prepare(bundle, tools, 'score', 'score(x=5)', resolved, admission)
    assert investigation.conclude(row, observed_proof(head='True'), PROOF_STATUS, validated_support=True) == 'unresolved'
    assert row['investigation_termination'] == 'mechanical_conflict'
    assert not row['pending_verification_obligations']
