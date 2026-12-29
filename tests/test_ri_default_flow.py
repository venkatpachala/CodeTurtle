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
    packet, = packets
    navigation, = [row for row in packet["source_results"] if row["request"]["tool"] == "find_value_consumers"]
    assert navigation["result"]["observation"]["text"].strip() == CONSUMER.strip()
    assert navigation["result"]["observation"]["revision_sha"] == snapshot.head_sha
    assert any(call["id"] == navigation["id"] and call["delivered"] for call in run["tool_calls"])
    assert not result.product_findings
    assert not result.finding_verifications
    assert "UNRESOLVED_HYPOTHESIS" in render_review_report(result)


def test_unchanged_syntax_is_reused_without_reusing_directional_binding(tmp_path):
    provider, snapshot, bundle, tools, _ = setup_case(tmp_path, BEFORE, AFTER, {"arithmetic.py": CONSUMER})
    tools.evidence_view = EvidenceView(provider, snapshot)
    base = provider.read(snapshot, "arithmetic.py", "base")
    for side in ("base", "head"):
        result = ask(tools, request("find_value_consumers", "app.py", "timeout", side, line=2))
        assert result["status"] == "captured"
        if side == "base":
            consumer_tree = tools.impact.python_syntax[base.content_sha256]
        else:
            assert tools.impact.python_syntax[base.content_sha256] is consumer_tree
    assert len(tools.impact.python_syntax) == 3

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
