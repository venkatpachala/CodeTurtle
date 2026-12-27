"""Narrow comparisons for a single supplied call."""
import ast
from dataclasses import dataclass
import json
import re

from core.input.snapshot import InputError

_ASSUMED_PREFIX = "Under the recorded receiver and dispatch assumptions"


@dataclass(frozen=True)
class InvocationProposal:
    call: ast.Call
    state: dict | None
    missing_key: str | None = None


def proposal(trigger, symbol, *, structural_only=False):
    if len(trigger) > 1_000:
        return None
    text, state, missing = trigger.strip(), None, None
    prefix, marker, tail = text.partition("; call ")
    if marker:
        text = tail.removesuffix(".").strip()
        if prefix.startswith("Assume receiver "):
            try:
                state = json.loads(prefix.removeprefix("Assume receiver "))
            except (ValueError, RecursionError):
                return None
            if type(state) is not dict:
                return None
        else:
            matched = re.fullmatch(r"Missing ([A-Za-z_]\w*)", prefix)
            if not matched and not structural_only:
                return None
            if matched:
                missing = matched[1]
    try:
        call = ast.parse(text, mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        return None
    if not isinstance(call, ast.Call) or sum(1 for _ in ast.walk(call)) > 100:
        return None
    fn = call.func
    if isinstance(fn, ast.Name):
        if fn.id != (symbol.rsplit(".", 1)[-1] if structural_only else symbol):
            return None
    elif (not isinstance(fn, ast.Attribute) or not isinstance(fn.value, ast.Name)
          or "." not in symbol or fn.attr != symbol.rsplit(".", 1)[1]):
        return None
    return InvocationProposal(call, state, missing)


def conditional_trigger(trigger, fact):
    states = {side: fact["paths"][side]["receiver_state"] for side in ("base", "head")}
    return f"{_ASSUMED_PREFIX} ({json.dumps(states, sort_keys=True)}), {trigger}"


def requires_receiver_confirmation(trigger):
    return trigger.startswith(_ASSUMED_PREFIX + " (")


def declaration_anchor(view, fact, index):
    """Select a changed runtime declaration coordinate using exact pinned bytes."""
    from difflib import SequenceMatcher
    from core.intelligence.call_binding import source_bound_callable, BindingUnsupported
    if index is None:
        return None
    declarations = {}
    try:
        for side in ('base', 'head'):
            obs = view.observations[fact['bindings'][side]['observation_id']]
            target, _ = source_bound_callable(obs, view, fact['symbol'])
            first = target.node.lineno
            last = max(first + 1, target.node.body[0].lineno)
            lines = obs.text.splitlines()[first-obs.start_line:last-obs.start_line]
            declarations[side] = (obs, first, lines)
        _, _, previous = declarations['base']
        obs, first, current = declarations['head']
        for tag, _, _, start, end in SequenceMatcher(a=previous, b=current, autojunk=False).get_opcodes():
            if tag in {'insert', 'replace'}:
                for offset in range(start, end):
                    line, code = first+offset, current[offset]
                    if index.line_for_exact_snippet(obs.path, line, code, added_only=True) == line:
                        return line, code
    except (KeyError, ValueError, SyntaxError, BindingUnsupported):
        return None
    return None


def missing_mapping(node, binding, key):
    """Derive a hypothetical empty dictionary for the first receiver membership gate."""
    body = node.body[1:] if ast.get_docstring(node) is not None else node.body
    if len(body) < 2 or not binding.receiver:
        return None
    assignment, branch = body[:2]
    if (not isinstance(assignment, ast.Assign) or len(assignment.targets) != 1
            or not isinstance(assignment.targets[0], ast.Name) or not isinstance(assignment.value, ast.Attribute)
            or not isinstance(assignment.value.value, ast.Name)
            or assignment.value.value.id != binding.receiver or not isinstance(branch, ast.If)):
        return None
    test = branch.test
    if (not isinstance(test, ast.Compare) or len(test.ops) != 1
            or not isinstance(test.ops[0], (ast.In, ast.NotIn)) or not isinstance(test.left, ast.Name)
            or not isinstance(test.comparators[0], ast.Name) or test.comparators[0].id != assignment.targets[0].id
            or binding.values.get(test.left.id) != key):
        return None
    return {assignment.value.attr: {}}


def _unsupported(reason, **fields):
    return {"status": "unsupported", "reason": reason, **fields}


def compare_claim(view, operations, path, symbol, trigger):
    """Replay an admitted operation pair without inferring requirement authority."""
    from core.intelligence.call_binding import BindingUnsupported, bind_invocation, compare_call_binding, source_bound_callable
    from core.intelligence.conditional_path import analyze_path
    from core.intelligence.python_symbols import first_line

    constructor = None
    if trigger.startswith('Construct '):
        from core.intelligence.receiver_provenance import method_comparison
        observations = [view.observations.get(operations.get(side, {}).get('observation_id'))
                        for side in ('base', 'head')]
        if all(obs is not None and view.authenticate(obs, (path,)) for obs in observations):
            constructor = method_comparison(observations, path, symbol, trigger)
        if not constructor or constructor['status'] != 'evaluated':
            return _unsupported('receiver_provenance_unestablished')
        supplied = proposal(trigger.partition('; call ')[2], symbol)
    else:
        supplied = proposal(trigger, symbol)
    shape = supplied or proposal(trigger, symbol, structural_only=True)
    if shape is None:
        return _unsupported("trigger_not_structured_direct_call")
    observations = {side: view.observations.get(operations.get(side, {}).get("observation_id"))
                    for side in ("base", "head")}
    if any(obs is None or obs.path != path or obs.revision_side != side for side, obs in observations.items()):
        return _unsupported("operation_identity_unavailable")
    rebinding = compare_call_binding(observations["base"], observations["head"], symbol, shape.call,
                                     view=view, assume_bound=supplied is None)
    from core.intelligence.api_compatibility import compatibility_facts

    compatibility = compatibility_facts(
        observations['base'], observations['head'], symbol, shape.call, view=view, binding=rebinding,
    )
    compatibility.pop('binding')
    if supplied is None:
        return _unsupported("trigger_lacks_supported_literal_state", rebinding=rebinding,
                            compatibility=compatibility)
    paths, structural = {}, {}
    try:
        for side in ("base", "head"):
            obs = observations[side]
            if not view.authenticate(obs, (path,)):
                return _unsupported("operation_identity_unavailable")
            target, _ = source_bound_callable(obs, view, symbol)
            first, last = first_line(target.node), target.node.end_lineno
            if not obs.start_line <= first <= last <= obs.end_line:
                return _unsupported("implementation_outside_authenticated_range")
            binding = bind_invocation(target, supplied.call)
            structural[side] = {"mode": target.mode, "origins": {name: value.packet()
                                for name, value in binding.origins.items()},
                                "range": [first, last], "revision_sha": obs.revision_sha,
                                "observation_id": obs.id}
            state = constructor[side]['receiver_state'] if constructor else supplied.state
            if supplied.missing_key is not None:
                state = missing_mapping(target.node, binding, supplied.missing_key)
                if state is None:
                    return _unsupported("missing_key_receiver_gate_unestablished", bindings=structural, rebinding=rebinding)
            if state is not None and not binding.receiver:
                return _unsupported("receiver_state_without_bound_receiver", bindings=structural)
            result = analyze_path(target.node, binding.values, receiver_name=binding.receiver, receiver_state=state)
            paths[side] = {**result, "receiver_state": state or {}}
        result = {"bindings": structural, "paths": paths, "symbol": symbol,
                  "rebinding": rebinding, "compatibility": compatibility,
                  "scope": "conditional_source_only", "runtime_execution": False,
                  "authority": "not_established", "public_reachability": "not_established"}
        if constructor:
            result['receiver_provenance'] = constructor
        if any(p["status"] != "evaluated" for p in paths.values()):
            return _unsupported("selected_path_unsupported", **result)
        return {"status": "evaluated", **result, **{side: paths[side]["outcome"] for side in paths}}
    except BindingUnsupported as exc:
        return _unsupported(exc.reason, bindings=structural, paths=paths, rebinding=rebinding)
    except (InputError, UnicodeError, SyntaxError, ValueError, RecursionError):
        return _unsupported("authenticated_operation_analysis_unavailable", bindings=structural, paths=paths)
