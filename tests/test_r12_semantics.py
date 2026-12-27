import ast
import hashlib
from textwrap import dedent

import pytest

from core.input.snapshot import ReviewSnapshot, SourceRead
from core.intent.observations import collect_observations
from core.intelligence.behavior import analyze_behavior_context
from core.intelligence.conditional_path import analyze_path
from core.intelligence.guarded_import import compare_guarded_imports
from core.review.evidence_transport import EvidenceView, resolve_evidence_context


def _path(body, bindings=None, *, builtin_names=()):
    operation = ast.parse(dedent(body)).body[0]
    return analyze_path(operation, bindings or {}, builtin_names=builtin_names)


@pytest.mark.parametrize(("left", "right", "value"), [
    ('f"{item:>04X}"', 'f"{item:04X}"', "'002A'"),
    ('f"{item + 2:04d}"', 'f"{2 + item:04d}"', "'0044'"),
    ('item // 3 + item % 3', 'item // 3', '14'),
    ('"x" + f"{item:d}"', 'f"x{item:d}"', "'x42'"),
])
def test_bounded_operations_agree_for_an_exact_argument(left, right, value):
    old = _path(f"def render(item): return {left}", {"item": 42})
    new = _path(f"def render(item): return {right}", {"item": 42})
    assert old["outcome"] == new["outcome"] == {"kind": "return_value", "value": value}
    assert old["builtin_assumptions"] == new["builtin_assumptions"] == []


def test_bounded_aggregation_and_conversions_need_supplied_builtin_identities():
    old = """
    def encode(words):
        value = sum(part * (16 ** (len(words) - i - 1)) for i, part in enumerate(words[:2]))
        return f"<{hex(int(value))[2:].upper():>04}>"
    """
    new = """
    def encode(words):
        value = sum(part << (4 * i) for i, part in enumerate(reversed(words[:2])))
        return f"<{value:04X}>"
    """
    bindings = {"words": (7, 10)}
    assert _path(old, bindings)["status"] == "unsupported"
    builtins = ["int", "hex", "len", "sum", "enumerate", "reversed"]
    old_result = _path(old, bindings, builtin_names=builtins)
    new_result = _path(new, bindings, builtin_names=builtins)
    assert old_result["outcome"] == new_result["outcome"] == {"kind": "return_value", "value": "'<007A>'"}
    assert old_result["builtin_assumptions"] == ["enumerate", "hex", "int", "len", "sum"]
    assert new_result["builtin_assumptions"] == ["enumerate", "reversed", "sum"]


def test_short_circuit_leaves_boundary_inapplicable_and_exceptions_directional():
    body = """
    def redistribute(size):
        if size < 0 or size > 5:
            return None
        return 120 // size
    """
    assert _path(body, {"size": -1})["skipped_ranges"][0]["reason"] == "short_circuit"
    assert _path(body, {"size": 0})["outcome"] == {"kind": "raises", "value": "ZeroDivisionError"}
    assert _path(body, {"size": 5})["outcome"] == {"kind": "return_value", "value": "24"}
    assert _path(body, {"size": 6})["outcome"] == {"kind": "return_value", "value": "None"}


@pytest.mark.parametrize(("body", "reason"), [
    ('return f"{x:9000000d}"', "unsupported_format_spec"),
    ('return f"{x:{x}}"', "dynamic_format_spec"),
    ('return f"{x!r}"', "unsupported_format_spec"),
    ('return x ** 5000', "exponent_outside_domain"),
    ('return x << 5000', "shift_outside_domain"),
    ('return sum(item for _, item in enumerate(x) if item)', "unsupported_comprehension"),
    ('return caller(x)', "reachable_call_requires_external_semantics"),
])
def test_resource_or_behavior_outside_domain_abstains(body, reason):
    result = _path(f"def operation(x): {body}", {"x": 2}, builtin_names=["sum", "enumerate"])
    assert result["status"] == "unsupported"
    assert result["reason"] == reason


def test_unselected_assignment_still_shadows_assumed_builtin():
    operation = """
    def operation(value):
        if False:
            int = object()
        return int(value)
    """
    result = _path(operation, {"value": "1"}, builtin_names=["int"])
    assert result["status"] == "unsupported"
    assert result["builtin_assumptions"] == []


def _pinned(before, after):
    snapshot = ReviewSnapshot(repository_identity="example", base_sha="1" * 40, head_sha="2" * 40,
                              diff_sha256="3" * 64, config_sha256="4" * 64)
    path = "application.py"
    def source(side, text):
        content = dedent(text).lstrip("\n").encode()
        return SourceRead(snapshot_id=snapshot.id, revision_sha=snapshot.revision(side), side=side, path=path,
                          content=content, content_sha256=hashlib.sha256(content).hexdigest())
    return snapshot, path, source("base", before), source("head", after)


_BEFORE = """
from typing import TYPE_CHECKING as STATIC
if STATIC:
    from .transport import Descriptor as Record
"""
_AFTER = """
from typing import TYPE_CHECKING as STATIC
from .transport import Descriptor as Record
"""


def test_guarded_import_lead_anchored_to_both_revisions():
    snapshot, path, base, head = _pinned(_BEFORE, _AFTER)
    [fact] = compare_guarded_imports(snapshot, path, base, head)
    assert fact["role"] == "navigation_lead_only"
    assert fact["name"] == "Record"
    assert fact["base"]["binding"] == "type_checking_only"
    assert fact["head"]["binding"] == "unconditional_module_import"
    assert fact["base"]["module"] == ".transport"
    assert fact["base"]["guard"] == {"line": 2, "column": 3, "end_line": 2, "end_column": 9}
    for side, source in (("base", base), ("head", head)):
        anchor = fact[side]
        assert anchor["revision"] == snapshot.revision(side)
        assert anchor["file_sha256"] == source.content_sha256
        line = source.content.splitlines()[anchor["line"] - 1]
        assert line[anchor["column"]:anchor["end_column"]] == b"Descriptor as Record"

    class Provider:
        def read(self, _snapshot, _path, side):
            return {"base": base, "head": head}[side]

    [row] = analyze_behavior_context(Provider(), snapshot, [path])
    assert row["import_leads"] == [fact]
    assert "may fail" in row["import_leads_limit"]


def test_import_navigation_lead_drops_before_required_evidence():
    snapshot, path, base, head = _pinned(_BEFORE, _AFTER)

    class Provider:
        def read(self, _snapshot, _path, side):
            return {"base": base, "head": head}[side]

    provider = Provider()
    observations, _ = collect_observations(provider, snapshot, (path,))
    view = EvidenceView(provider, snapshot, observations=observations)
    context = view.context((path,), bundle_id="bundle", origin_id="lead", observations=observations)
    full = resolve_evidence_context(context, view, paths=(path,))
    assert full.complete
    assert full.packet()["calculation_status"][0]["import_leads"]
    trimmed = resolve_evidence_context(context, view, paths=(path,), max_chars=len(full.packet_json) - 1)
    assert trimmed.complete
    assert "import_leads" not in trimmed.packet()["calculation_status"][0]
    assert trimmed.packet()["source_observation_refs"] == full.packet()["source_observation_refs"]
    assert trimmed.observations == full.observations
    assert trimmed.gaps == full.gaps


@pytest.mark.parametrize("extra", [
    "\nSTATIC = True\n", "\nfrom alternative import *\n", "\nRecord = make_record()\n",
])
def test_ambiguous_import_binding_abstains(extra):
    snapshot, path, base, head = _pinned(dedent(_BEFORE) + extra, _AFTER)
    assert compare_guarded_imports(snapshot, path, base, head) == []


def test_foreign_or_tampered_source_cannot_supply_import_lead():
    snapshot, path, base, head = _pinned(_BEFORE, _AFTER)
    for updates in ({"revision_sha": base.revision_sha}, {"path": "other.py"}, {"content": b"other"}):
        assert compare_guarded_imports(snapshot, path, base, head.model_copy(update=updates)) == []
