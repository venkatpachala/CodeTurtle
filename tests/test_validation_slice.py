"""Use real source requests across a guarded initialization and imported validators."""
import pytest

from core.review.evidence_transport import EvidenceView
from tests.test_context_questions import setup_case
from tests.test_repository_exploration import ask, request


@pytest.mark.parametrize("depth", [1, 2, 3, 5])
@pytest.mark.parametrize("side", ["base", "head"])
def test_validation_slice(tmp_path, depth, side):
    before = ("from stage1 import check\ndef prepare(enabled):\n"
              "    token = 7 if enabled else 8\n    return check(item=token)\n")
    files = {f"stage{i}.py": f"from stage{i+1} import check as forward\n"
             "def check(item):\n    return forward(item)\n" for i in range(1, depth)}
    files[f"stage{depth}.py"] = ("def check(item):\n    if item is None or item == 0:\n"
                                 "        raise ValueError('missing')\n    return item\n")
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, before.replace("else 8", "else None"), files)
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request("find_value_consumers", "app.py", "prepare", side, line=3))
    assert result["observation"]["path"] == f"stage{depth}.py"
    path = result["relationship"]["path"]
    assert [edge["kind"] for edge in path] == ["changed_assignment", *(["argument_binding"] * depth), "validation_guard"]
    assert all(edge["source"]["revision_sha"] == snapshot.revision(side) for edge in path)
    assert path[-1]["exception"]["line"] == 3
    assert result["authority"] == "context_only"
    assert result["relationship"]["runtime_dispatch"] == "unestablished"


def test_reverse_from_validation_guard(tmp_path):
    source = "def require(item):\n    'Check missing values.'\n    alias = item\n    if alias is None:\n        raise ValueError()\n"
    provider, snapshot, _, tools, _ = setup_case(tmp_path, source, source.replace("ValueError", "TypeError"), {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request("trace_value_origin", "app.py", "require.alias", line=4))
    assert [edge["kind"] for edge in result["relationship"]["path"]] == ["local_definition", "parameter_binding"]


def test_competing_default_kills_the_original_binding(tmp_path):
    before = ("from check import require\ndef prepare(enabled):\n"
              "    token = 7 if enabled else 8\n    token = 2\n    return require(token)\n")
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, before.replace("else 8", "else None"),
        {"check.py": "def require(item):\n    if item is None:\n        raise ValueError()\n"})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request("find_value_consumers", "app.py", "prepare", line=3))
    assert result["status"] == "unavailable"


def test_canonical_recovery_delivers_guard_and_scoped_note(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from config import settings
    from core.agent.bundle_agent import BundleAgent
    from core.runtime.review_runtime import ReviewRuntime
    from tests.test_input_snapshot import git
    from tests.test_semantic_review import assessment

    before = ("from check import require\ndef prepare(enabled):\n"
              "    token = 7 if enabled else 8\n    return require(token)\n")
    provider, snapshot, _, _, _ = setup_case(tmp_path, before, before.replace("else 8", "else None"),
        {"check.py": "def require(item):\n    if item is None:\n        raise ValueError()\n",
         "CHANGES.rst": "Unrelated text.\n"})
    note = "prepare now rejects disabled inputs."
    (tmp_path / "CHANGES.rst").write_text(note + "\n")
    git(tmp_path, "commit", "-am", "explain disabled behavior")
    snapshot = provider.resolve(snapshot.base_sha)
    monkeypatch.setattr(settings, "retrieval_profile", "lexical")
    monkeypatch.setattr(settings, "analysis_workers", 1)
    proofs = []

    def complete(prompt):
        packet = json.loads(prompt.split("\nPACKAGE\n", 1)[1])
        if "units" in packet:
            rows = []
            for unit in packet["units"]:
                row = assessment(unit["unit_id"], regression=True)
                row["hypothesis"]["symbol"] = "prepare"
                rows.append(row)
            return json.dumps({"assessments": rows})
        proofs.append(packet)
        return json.dumps(dict(conclusion="unresolved", reason="Scope uncertain",
                               missing_evidence=["Applicable requirement"], base=None, head=None))

    result = ReviewRuntime(agent=BundleAgent(llm=complete, discovery_protocol="semantic"),
        rule_engine=lambda *args, **kwargs: []).run(SimpleNamespace(
            review_snapshot=snapshot, input_provider=provider, pr_base_sha=snapshot.base_sha,
            pr_head_sha=snapshot.head_sha, full_diff=provider.diff(snapshot), files_changed=["app.py", "CHANGES.rst"]))
    assert proofs
    captured = {row["request"]["tool"]: row["result"] for row in proofs[0]["source_results"]}
    assert note in captured["find_contracts"]["observation"]["text"]
    assert captured["find_contracts"]["applicability"] == "unestablished"
    assert "raise ValueError" in captured["find_value_consumers"]["observation"]["text"]
    assert not result.product_findings


@pytest.mark.parametrize("delivered", [True, False])
def test_automatic_contract_reuse_only_when_omitted(tmp_path, delivered):
    from core.review.source_tools import SourceRequest, explore

    provider, snapshot, _, tools, _ = setup_case(tmp_path, extras={"README.md": "A stable feature.\n"})
    tools.evidence_view = EvidenceView(provider, snapshot)
    query = SourceRequest.model_validate(request("find_contracts", "", "stable feature"))
    args = dict(calls=[], review_budget=None, origin="claim", question="Which scope?", capacity=True)
    first = explore(tools, query, model_directed=False, **args)
    assert first["result"]["status"] == "captured"
    first["delivered"] = delivered
    count = tools.impact.budget.queries
    second = explore(tools, query, **args)
    if delivered:
        assert second["result"]["error"] == "duplicate_request"
    else:
        assert second["reused"] and second["result"] == first["result"]
    assert tools.impact.budget.queries == count


def test_bounded_contract_projection_preserves_exact_source_and_omission(tmp_path):
    import json
    from core.review.context_selection import pack_request_context
    from core.review.source_tools import SourceRequest, explore

    provider, snapshot, _, tools, _ = setup_case(tmp_path, extras={"README.md": "A stable feature.\n"})
    tools.evidence_view = EvidenceView(provider, snapshot)
    query = SourceRequest.model_validate(request("find_contracts", "", "stable feature"))
    record = explore(tools, query, calls=[], review_budget=None, origin="claim", question="Which scope?",
                     capacity=True, model_directed=False)
    entry = {k: record[k] for k in ("id", "question", "request", "result")}
    package = pack_request_context({"source_results": [entry]}, instruction="inspect", tools=tools,
                                   stage="semantic_proof", limit=1150, compact_json=True)
    lead, = package["document_leads"]
    assert lead == record["result"]["observation"]
    assert lead["revision_sha"] == snapshot.head_sha
    assert lead["text"] == record["result"]["observation"]["text"] == "A stable feature."
    receipt = tools.context_packing[-1]
    assert receipt["prompt_characters"] == len("inspect\nPACKAGE\n" + json.dumps(package, separators=(",", ":")))
    assert receipt["omissions"][0]["reason"] == "navigation_metadata_omitted_source_retained"
    assert receipt["packed_navigation"] == []
    entry["result"]["observation"]["text"] = "forged"
    rejected = pack_request_context({"source_results": [entry]}, instruction="inspect", tools=tools,
                                    stage="semantic_proof", limit=1150, compact_json=True)
    assert "document_leads" not in rejected
