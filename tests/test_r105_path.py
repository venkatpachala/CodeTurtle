"""The path analysis evaluates AST and exact literals without running source."""
import ast

import pytest

from core.intelligence.conditional_path import analyze_path


LOOKUP = """def setting(owner, name, required=False, fallback=None):
    values = owner.options
    if name in values:
        return values[name]
    if not required:
        return fallback
    raise MissingValue(name)
"""


def analyze(source=LOOKUP, *, state=None, **values):
    operation = ast.parse(source).body[0]
    bindings = {"name": "theme", "required": False, "fallback": ["system"]}
    bindings.update(values)
    return analyze_path(operation, bindings, receiver_name="owner", receiver_state=state)


@pytest.mark.parametrize(
    ("options", "expected", "line", "ignored"),
    [
        ({}, "['system']", 6, [(4, 4), (7, 7)]),
        ({"theme": "dark"}, "'dark'", 4, [(5, 7)]),
    ],
)
def test_exact_mapping_selects_the_relevant_return(options, expected, line, ignored):
    result = analyze(state={"options": options})
    assert result["status"] == "evaluated"
    assert result["outcome"] == {"kind": "return_value", "value": expected}
    assert result["receiver_assumptions"] == [{"attribute": "options", "value": repr(options)}]
    assert any(event["kind"] == "return" and event["line"] == line for event in result["trace"])
    assert [(row["line"], row["end_line"]) for row in result["skipped_ranges"]] == ignored


def test_missing_receiver_state_and_relevant_exception_are_unsupported():
    assert analyze()["reason"] == "receiver_attribute_unavailable"
    result = analyze(state={"options": {}}, required=True)
    assert result["status"] == "unsupported"
    assert result["reason"] == "reachable_raise_requires_exception_semantics"
    assert result["outcome"] is None
    assert result["receiver_assumptions"]


def test_only_reachable_callback_requires_resolution():
    operation = LOOKUP.replace("return values[name]", "return transform(values[name])")
    assert analyze(operation, state={"options": {}})["status"] == "evaluated"
    result = analyze(operation, state={"options": {"theme": "dark"}})
    assert result["reason"] == "reachable_call_requires_external_semantics"
    assert result["outcome"] is None


def test_locals_and_short_circuit_record_actual_inputs_and_skipped_effect():
    result = analyze("""def setting(owner, name, required=False, fallback=None):
    values = owner.options
    found = name in values and callback(name)
    selected = values[name] if found else fallback
    return selected
""", state={"options": {}})
    assert result["outcome"]["value"] == "['system']"
    assert any(event["kind"] == "name_read" and event["name"] == "selected"
               and event["definition_line"] == 4 for event in result["trace"])
    assert [row["reason"] for row in result["skipped_ranges"]] == ["short_circuit", "unselected_expression"]


def test_short_circuit_retains_operand_value():
    result = analyze("""def setting(owner, name, required=False, fallback=None):
    return fallback or unreachable()
""")
    assert result["outcome"]["value"] == "['system']"


def test_definite_builtin_lookup_failure_is_a_source_consequence():
    result = analyze("""def setting(owner, name, required=False, fallback=None):
    return owner.options[name]
""", state={"options": {}})
    assert result["outcome"] == {"kind": "raises", "value": "KeyError"}
    assert result["trace"][-1]["line"] == 2


def test_custom_mapping_is_never_consulted():
    class Custom(dict):
        def __contains__(self, item):
            pytest.fail("custom membership ran")

    result = analyze(state={"options": Custom()})
    assert result["reason"] == "unsupported_literal_state"
    assert result["outcome"] is None


@pytest.mark.parametrize("directive", ["yield 42", "global fallback", "nonlocal fallback"])
def test_function_wide_directives_abstain_even_after_return(directive):
    result = analyze(f"""def setting(owner, name, required=False, fallback=None):
    return fallback
    {directive}
""")
    assert result["reason"] == "unsupported_function_scope"


def test_a_local_alias_cannot_fabricate_receiver_identity():
    result = analyze("""def setting(owner, name, required=False, fallback=None):
    owner = {}
    return owner.options
""", state={"options": {}})
    assert result["reason"] == "unsupported_assignment_target"
    assert not result["receiver_assumptions"]


def test_cyclic_receiver_values_are_bounded():
    state = {}
    state["options"] = state
    result = analyze(state=state)
    assert result["reason"] == "literal_state_limit"


def test_supplied_binding_cannot_replace_external_name():
    operation = ast.parse("def setting():\n    return global_value\n").body[0]
    result = analyze_path(operation, {"global_value": "invented"})
    assert result["reason"] == "binding_outside_parameters"
    assert result["outcome"] is None


def test_expanded_aliases_cannot_exhaust_outcome_rendering():
    source = "def setting():\n    result = []\n"
    source += "    result = [result, result]\n" * 15
    source += "    return result\n"
    result = analyze_path(ast.parse(source).body[0], {})
    assert result["reason"] == "literal_state_limit"
    assert result["outcome"] is None


def test_tuple_membership_abstains_without_inventing_type_error():
    node = ast.parse("def choose(key, values):\n    return key in values\n").body[0]
    result = analyze_path(node, {"key": (1,), "values": {}})
    assert result["status"] == "unsupported"
    assert result["reason"] == "membership_key_outside_scalar_domain"
    assert result["outcome"] is None
