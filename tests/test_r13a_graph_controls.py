"""Constructor navigation cannot establish Python initializer dispatch."""
import ast
from dataclasses import replace

import pytest

from core.repository_knowledge.snapshot_graph import initializer_owner
from core.review.context_selection import retrieve_context_questions
from tests.test_context_questions import setup_case


@pytest.mark.parametrize("body", [
    "class Vessel:\n    def __init__(self): pass\n"
    "class Vessel:\n    def __init__(self): pass\n",
    "class Vessel:\n    def __init__(self): pass\n"
    "    def __init__(self, value): pass\n",
])
def test_duplicate_ast_definitions_cannot_bridge_initializer_to_class(body):
    assert initializer_owner(ast.parse(body), "Vessel.__init__") is None


def test_inherited_initializer_has_no_direct_class_bridge():
    tree = ast.parse("class Carrier:\n    def __init__(self, value): pass\n"
                     "class Vessel(Carrier):\n    pass\n")
    assert initializer_owner(tree, "Carrier.__init__") == "Carrier"
    assert initializer_owner(tree, "Vessel.__init__") is None


def test_missing_inherited_initializer_does_not_fulfill_caller_question(tmp_path):
    before = ("class Carrier:\n    def __init__(self, value):\n        self.value = value\n"
              "class Vessel(Carrier):\n    pass\n")
    after = before.replace("value):", "value, strict=False):")
    _, _, _, tools, questions = setup_case(tmp_path, before, after, {
        "consumer.py": "from app import Vessel\ndef build():\n    return Vessel(3)\n"})
    selected = [replace(q, symbol="Vessel.__init__") for q in questions
                if q.symbol == "Carrier.__init__" and q.relation == "callers"]
    assert selected
    rows = retrieve_context_questions(tools, selected)
    assert all(not row["observation_refs"] for row in rows)
    assert all(row["role_status"] != "retrieved" for row in rows)


@pytest.mark.parametrize("prefix, declaration, extra", [
    ("def decorate(cls):\n    return cls\n", "@decorate\nclass Vessel:", ""),
    ("class Fabricator(type):\n    pass\n", "class Vessel(metaclass=Fabricator):", ""),
    ("", "class Vessel:", "    def __new__(cls, *args, **kwargs):\n        return object()\n"),
    ("class Carrier:\n    pass\n", "class Vessel(Carrier):", ""),
])
def test_complex_class_invocation_remains_unestablished_navigation(
        tmp_path, prefix, declaration, extra):
    before = (prefix + declaration + "\n" + extra
              + "    def __init__(self, value):\n        self.value = value\n")
    after = before.replace("value):", "value, strict=False):")
    _, snapshot, _, tools, questions = setup_case(tmp_path, before, after, {
        "consumer.py": "from app import Vessel as Ship\ndef build():\n    return Ship(3)\n"})
    selected = [q for q in questions if q.symbol == "Vessel.__init__"
                and q.relation == "callers"]
    assert {q.side for q in selected} == {"base", "head"}
    rows = retrieve_context_questions(tools, selected)
    for row in rows:
        assert row["role_status"] == "retrieved"
        assert row["analytical_context"] == "unestablished"
        assert row["semantic_correctness"] == "not_verified"
        assert row["source_navigation"]
        assert all(lead["relation"] == "class_invocation"
                   and lead["runtime_dispatch"] == "unestablished"
                   for lead in row["source_navigation"])
        observation, = row["observations"]
        assert observation["revision_sha"] == snapshot.revision(row["question"]["side"])
        assert "return Ship(3)" in observation["text"]
