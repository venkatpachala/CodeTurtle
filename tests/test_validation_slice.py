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
    source = "def require(item):\n    alias = item\n    if alias is None:\n        raise ValueError()\n"
    provider, snapshot, _, tools, _ = setup_case(tmp_path, source, source.replace("ValueError", "TypeError"), {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request("trace_value_origin", "app.py", "require.alias", line=3))
    assert [edge["kind"] for edge in result["relationship"]["path"]] == ["local_definition", "parameter_binding"]


def test_competing_default_kills_the_original_binding(tmp_path):
    before = ("from check import require\ndef prepare(enabled):\n"
              "    token = 7 if enabled else 8\n    token = 2\n    return require(token)\n")
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, before.replace("else 8", "else None"),
        {"check.py": "def require(item):\n    if item is None:\n        raise ValueError()\n"})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request("find_value_consumers", "app.py", "prepare", line=3))
    assert result["status"] == "unavailable"
