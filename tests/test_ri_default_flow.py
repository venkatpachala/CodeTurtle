"""A default-value change reaches a pinned cross-file consumer."""
import json
from types import SimpleNamespace

import pytest

from core.agent.bundle_agent import BundleAgent
from core.output.publication import render_review_report
from core.repository_knowledge.snapshot_graph import SnapshotLeadRetrieval
from core.review.evidence_transport import EvidenceView
from core.runtime.review_runtime import ReviewRuntime
from core.verification.diff_index import build_diff_index
from tests.test_context_questions import setup_case
from tests.test_input_snapshot import git
from tests.test_repository_exploration import ask, request
from tests.test_semantic_review import assessment


BEFORE = (
    "from arithmetic import apply as scale\n"
    "def timeout(value=2):\n"
    '    """Compatibility contract: timeout() returns four."""\n'
    "    return scale(value)\n"
)
AFTER = BEFORE.replace("value=2", "value=None")
CONSUMER = "def apply(operand):\n    return operand * 2\n"
CALLER = "from app import timeout as configured\ndef read():\n    return configured()\n"


@pytest.mark.parametrize("side", ["base", "head"])
def test_default_flows_to_an_authenticated_parameter(tmp_path, side):
    _, snapshot, _, tools, _ = setup_case(tmp_path, BEFORE, AFTER, {
        "arithmetic.py": CONSUMER, "client.py": CALLER,
    })
    tools.evidence_view = EvidenceView(tools.provider, snapshot)
    (tmp_path / "arithmetic.py").write_text("uncommitted working copy\n")
    result = ask(tools, request("find_value_consumers", "app.py", "timeout", side, line=2))
    assert result["status"] == "captured", result
    assert result["observation"]["path"] == "arithmetic.py"
    assert result["observation"]["text"].strip() == CONSUMER.strip()
    assert result["observation"]["revision_sha"] == snapshot.revision(side)
    assert result["relationship"]["parameter"] == "operand"
    assert result["relationship"]["trigger_requirement"] == "argument_omitted"
    assert result["relationship"]["runtime_dispatch"] == "unestablished"
    callers = ask(tools, request("find_callers", "app.py", "timeout", side, line=2))
    assert callers["observation"]["path"] == "client.py"
    assert "configured()" in callers["observation"]["text"]


@pytest.mark.parametrize("control", [
    "conditional", "ignored", "shadowed", "rebound", "duplicate_module", "alias_write", "invalid_relative",
])
def test_default_flow_abstains_on_unsupported_binding(tmp_path, control):
    before, after, consumer = BEFORE, AFTER, CONSUMER
    extras = {}
    if control == "conditional":
        before = before.replace("    return scale(value)", "    if value:\n        return scale(value)")
        after = before.replace("value=2", "value=None")
    elif control == "ignored":
        consumer = "def apply(operand):\n    return 9\n"
    elif control == "shadowed":
        before = before.replace("def timeout(value=2)", "def timeout(value=2, scale=None)")
        after = before.replace("value=2", "value=None")
    elif control == "rebound":
        before = before.replace("def timeout", "scale = lambda value: value\ndef timeout")
        after = before.replace("value=2", "value=None")
    elif control == "alias_write":
        before = "import arithmetic as m\nm.apply = lambda value: value\n" + before
        after = before.replace("value=2", "value=None")
    elif control == "invalid_relative":
        before = before.replace("from arithmetic", "from .arithmetic")
        after = before.replace("value=2", "value=None")
    else:
        (tmp_path / "src").mkdir()
        extras["src/arithmetic.py"] = CONSUMER
    _, snapshot, _, tools, _ = setup_case(tmp_path, before, after, {"arithmetic.py": consumer, **extras})
    tools.evidence_view = EvidenceView(tools.provider, snapshot)
    line = next(i for i, text in enumerate(after.splitlines(), 1) if "def timeout" in text)
    result = ask(tools, request("find_value_consumers", "app.py", "timeout", line=line))
    assert result["status"] == "unavailable", result


@pytest.mark.parametrize("intentional", [False, True])
def test_canonical_proof_receives_cross_file_consumer(tmp_path, monkeypatch, intentional):
    after = AFTER
    if intentional:
        after = after.replace('    """Compatibility contract: timeout() returns four."""',
                              '    """Intentional incompatible change."""')
    provider, snapshot, _, _, _ = setup_case(tmp_path, BEFORE, after, {
        "arithmetic.py": CONSUMER, "client.py": CALLER,
    })
    from config import settings

    monkeypatch.setattr(settings, "retrieval_profile", "lexical")
    monkeypatch.setattr(settings, "analysis_workers", 1)
    packets = []

    def complete(prompt):
        packet = json.loads(prompt.split("\nPACKAGE\n", 1)[1])
        if "units" in packet:
            rows = []
            for unit in packet["units"]:
                row = assessment(unit["unit_id"], regression=True)
                row["hypothesis"]["symbol"] = "timeout"
                rows.append(row)
            return json.dumps({"assessments": rows})
        packets.append(packet)
        return json.dumps(dict(conclusion="unresolved", reason="No qualified cross-file verifier",
                               missing_evidence=["Independent cross-file verification"], base=None, head=None))

    result = ReviewRuntime(agent=BundleAgent(llm=complete, discovery_protocol="semantic"),
        rule_engine=lambda *args, **kwargs: []).run(SimpleNamespace(
            review_snapshot=snapshot, input_provider=provider,
            pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha,
            full_diff=provider.diff(snapshot), files_changed=["app.py"]))
    run, = result.agent_runs
    assert packets, run.get("exception")
    packet, = packets
    navigation, = [row for row in packet["source_results"] if row["request"]["tool"] == "find_value_consumers"]
    assert navigation["result"]["observation"]["text"].strip() == CONSUMER.strip()
    assert navigation["result"]["observation"]["revision_sha"] == snapshot.head_sha
    assert any(call["id"] == navigation["id"] and call["delivered"] for call in run["tool_calls"])
    assert not result.product_findings
    assert not result.finding_verifications
    report = render_review_report(result)
    assert "UNRESOLVED_HYPOTHESIS" in report
    assert any("Unresolved obligation" in row and "app.py" in row for row in report.splitlines())


def test_unchanged_syntax_is_reused_without_reusing_directional_binding(tmp_path):
    provider, snapshot, bundle, tools, _ = setup_case(tmp_path, BEFORE, AFTER, {"arithmetic.py": CONSUMER})
    tools.evidence_view = EvidenceView(provider, snapshot)
    base = provider.read(snapshot, "arithmetic.py", "base")
    for side in ("base", "head"):
        result = ask(tools, request("find_value_consumers", "app.py", "timeout", side, line=2))
        assert result["status"] == "captured"
        if side == "base":
            consumer_tree = tools.impact.python_index.syntax[base.content_sha256]
        else:
            assert tools.impact.python_index.syntax[base.content_sha256] is consumer_tree
    assert len(tools.impact.python_index.syntax) == 3

    # The same origin bytes now reference a different consumer body.
    (tmp_path / "arithmetic.py").write_text("def apply(operand):\n    return 9\n")
    git(tmp_path, "commit", "-am", "synthetic consumer change")
    newer = provider.resolve(snapshot.base_sha)
    from core.input.tools import SnapshotBundleTools

    separate = SnapshotBundleTools(bundle, index=build_diff_index(provider.diff(newer)),
        provider=provider, snapshot=newer, impact=SnapshotLeadRetrieval(provider, newer))
    separate.evidence_view = EvidenceView(provider, newer)
    result = ask(separate, request("find_value_consumers", "app.py", "timeout", line=2))
    assert result["status"] == "unavailable"


@pytest.mark.parametrize('intentional', [False, True])
@pytest.mark.parametrize('guarded', [False, True])
def test_default_consumer_candidate_is_independently_replayed(tmp_path, monkeypatch, intentional, guarded):
    from config import settings
    from core.runtime.models import ReviewResult

    monkeypatch.setattr(settings, 'retrieval_profile', 'lexical')
    monkeypatch.setattr(settings, 'analysis_workers', 1)
    before = BEFORE.replace('returns four.', 'returns 4.')
    consumer = CONSUMER.replace('operand * 2', 'operand + 2')
    if guarded:
        before = before.replace('scale(value)', 'scale(operand=value)')
        consumer = consumer.replace('    return', '    if operand is None:\n        return 5\n    return')
    after = before.replace('value=2', 'value=None' if guarded else 'value=3')
    if intentional:
        after = after.replace('Compatibility contract: timeout() returns 4.', 'Intentional compatibility change: returns 5.')
    provider, snapshot, _, _, _ = setup_case(tmp_path, before, after, {
        'arithmetic.py': consumer,
        'client.py': CALLER,
    })
    packets = []

    def complete(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' in packet:
            rows = []
            for unit in packet['units']:
                row = assessment(unit['unit_id'], regression=True)
                row['hypothesis'] = dict(symbol='timeout', trigger='timeout()',
                    expected=dict(kind='return_value', property='return', value='4'),
                    suspected=dict(kind='return_value', property='return', value='5'))
                rows.append(row)
            return json.dumps(dict(assessments=rows))
        packets.append(packet)
        values = {}
        for side, value in [('base', '4'), ('head', '5')]:
            choices = [s for s in packet['source_spans'] if s['side'] == side
                        and s['start_line'] <= 2 <= s['end_line']]
            assert choices, packet['source_spans']
            span = min(choices, key=lambda s: s['end_line'] - s['start_line'])
            values[side] = dict(kind='return_value', property='return', value=value, span_id=span['span_id'])
        return json.dumps(dict(conclusion='violation_supported', reason='The default reaches arithmetic.apply',
                               missing_evidence=[], **values))

    result = ReviewRuntime(agent=BundleAgent(llm=complete, discovery_protocol='semantic'),
        rule_engine=lambda *args, **kwargs: []).run(SimpleNamespace(
            review_snapshot=snapshot, input_provider=provider, pr_base_sha=snapshot.base_sha,
            pr_head_sha=snapshot.head_sha, full_diff=provider.diff(snapshot), files_changed=['app.py']))
    assert packets, [run.get("exception") for run in result.agent_runs]
    assert any(r['result'].get('observation', {}).get('text', '').strip() == consumer.strip()
               for packet in packets for r in packet.get('source_results', ()))
    delivered = {ref for run in result.agent_runs for row in run['context_questions']
                 if row['delivered_to'] for ref in row['observation_refs']}
    assert any(obs.id in delivered and obs.path == 'client.py' and 'configured()' in obs.text
               for obs in result.source_observations)
    assert len(result.finding_verifications) == 1, [
        (run.get('status'), run.get('exception'), run.get('protocol_errors'),
         [(proof['status'], proof.get('reason'),
           [(o['role'], o['status'], o['reason']) for o in proof.get('investigation', {}).get('obligations', [])])
          for proof in run.get('proof_runs', [])]) for run in result.agent_runs]
    verification, = result.finding_verifications
    assert bool(result.product_findings) is not intentional, (verification.reason, verification.claim)
    if intentional:
        assert verification.verdict == 'unresolved'
    else:
        assert verification.source_rule_id == 'python-default-consumer-contract-v1'
        assert len(verification.decision.supporting_citations) == 6
        report = render_review_report(result)
        assert 'Compatibility contract' in report
        assert 'arithmetic.py' in report
    ReviewResult.from_dict(result.to_dict())


@pytest.mark.parametrize(('module', 'consumer'), [
    ('builtins', 'def apply(operand):\n    return operand + 2\n'),
    ('arithmetic', "# coding: latin-1\ndef apply(operand):\n    return operand[len('é'):]\n"),
])
def test_independent_default_rule_abstains_on_runtime_resolution_mismatch(tmp_path, module, consumer):
    from core.intent.observations import collect_observations
    from core.verification.default_consumer_contract import compare_default_consumer

    before = BEFORE.replace('from arithmetic', f'from {module}')
    path = f'{module}.py'
    provider, snapshot, *_ = setup_case(tmp_path, before, before.replace('value=2', 'value=3'), {
        path: consumer,
    })
    observations, gaps = collect_observations(provider, snapshot, ('app.py', path))
    assert not gaps
    assert compare_default_consumer(observations, 'app.py', 'timeout', path, 'apply') is None


@pytest.mark.parametrize('control', [
    'replay', 'missing_authority', 'changed_authority', 'wrong_result', 'equivalent',
    'competing_default', 'dynamic_alternative', 'invalid_import', 'exception',
])
def test_absence_guard_replay_requires_the_exact_path_and_authority(tmp_path, control):
    from core.intent.observations import collect_observations
    from core.verification.default_consumer_contract import verify_default_consumer

    before = BEFORE.replace('returns four.', 'returns 4.')
    consumer = (
        'def apply(operand):\n'
        '    if operand is not None:\n'
        '        return operand * 2\n'
        '    else:\n'
        '        return 5\n'
    )
    if control == 'missing_authority':
        before = before.replace('Compatibility contract: timeout() returns 4.', 'Implementation detail.')
    elif control == 'competing_default':
        consumer = consumer.replace('apply(operand)', 'apply(operand=9)')
    elif control == 'dynamic_alternative':
        consumer = consumer.replace('return 5', 'return compute()')
    elif control == 'equivalent':
        consumer = consumer.replace('return 5', 'return 4')
    elif control == 'invalid_import':
        before = before.replace('apply as scale', 'apply as scale, missing')
    elif control == 'exception':
        consumer = consumer.replace('return 5', "raise ValueError('missing')")
    after = before.replace('value=2', 'value=None')
    if control == 'changed_authority':
        after = after.replace('returns 4.', 'returns 5.')
    provider, snapshot, *_ = setup_case(tmp_path, before, after, {'arithmetic.py': consumer})
    observations, gaps = collect_observations(provider, snapshot, ('app.py', 'arithmetic.py'))
    assert not gaps
    candidate = SimpleNamespace(
        symbol='timeout', file='app.py', execution_path=('timeout', 'arithmetic.apply'),
        violating_condition='timeout()', invariant='Compatibility contract: timeout() returns 4.',
        start_line=2, existing_code=after.splitlines()[1], expected='4',
        actual='7' if control == 'wrong_result' else '5',
    )
    decision = verify_default_consumer(candidate, observations)
    if control == 'replay':
        assert decision.verdict == 'supported'
        assert sum('if operand is not None' in c.quote for c in decision.supporting_citations) == 2
        for observation in observations:
            assert verify_default_consumer(candidate, [o for o in observations if o != observation]) is None
    else:
        assert decision is None
