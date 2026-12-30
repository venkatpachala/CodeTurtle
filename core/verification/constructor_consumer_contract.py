"""Independent proof of one literal constructor change and unchanged consumer.

This rule consumes observations authenticated by the caller. It does not load
target modules, infer arbitrary receivers, or turn a source lookup into proof.
"""
from __future__ import annotations

import ast

from core.domain.finding_verification import FindingDecision
from core.domain.observations import SourceCitation, SourceObservation
from core.intelligence.api_compatibility import declares_intentional_break
from core.intelligence.receiver_provenance import method_comparison


RULE_ID = 'python-constructor-consumer-contract-v1'


def _code(observation, node):
    return '\n'.join(observation.text.splitlines()[node.lineno - 1:node.end_lineno])


def _declarations(observation, owner, consumer):
    tree = ast.parse(observation.text)
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == owner]
    if len(classes) != 1:
        raise ValueError('unique class required')
    cls = classes[0]
    initializers = [node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == '__init__']
    consumers = [node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == consumer]
    if len(initializers) != 1 or len(consumers) != 1:
        raise ValueError('unique initializer and consumer required')
    return cls, initializers[0], consumers[0]


def _changed_assignment(before, after):
    """Require precisely one changed literal assignment in an otherwise equal init."""
    if (ast.dump(before.args) != ast.dump(after.args)
            or len(before.body) != len(after.body)):
        raise ValueError('constructor shape changed')
    changed = [(old, new) for old, new in zip(before.body, after.body)
               if ast.dump(old) != ast.dump(new)]
    if len(changed) != 1:
        raise ValueError('one changed assignment required')
    old, new = changed[0]
    if (not isinstance(old, ast.Assign) or not isinstance(new, ast.Assign)
            or len(old.targets) != 1 or len(new.targets) != 1
            or ast.dump(old.targets[0]) != ast.dump(new.targets[0])):
        raise ValueError('same assignment target required')
    target = new.targets[0]
    if not isinstance(target, ast.Attribute) or not isinstance(target.value, ast.Name):
        raise ValueError('receiver attribute required')
    # Multiple writes to the same receiver field obscure which assignment is
    # responsible, even if the fresh-object replay obtains a final value.
    for initializer in (before, after):
        writes = [node for node in ast.walk(initializer) if isinstance(node, ast.Attribute)
                  and node.attr == target.attr and isinstance(node.ctx, (ast.Store, ast.Del))]
        if len(writes) != 1:
            raise ValueError('unique attribute origin required')
    return old, new, target.attr


def verify_constructor_consumer(candidate, observations):
    """Return a supported decision only for the independently replayed exact claim.

    The changed initializer and its unchanged consumer are distinct operations.
    Fresh receiver reconstruction and the consumer path reuse the existing
    conservative interpreter. Original requirement and counterevidence handling
    by SourceFindingVerifier remains mandatory around this source rule.
    """
    owner, separator, member = candidate.symbol.partition('.')
    path = tuple(candidate.execution_path)
    if (not separator or member != '__init__' or not owner.isidentifier()
            or len(path) not in {2, 3} or path[0] != candidate.symbol
            or not path[-1].startswith(owner + '.')):
        return None
    consumer = path[-1][len(owner) + 1:]
    if not consumer.isidentifier() or consumer.startswith('__'):
        return None
    try:
        # No conditional/proposed receiver state may substitute for construction.
        prefix = f'Construct {owner}(); call '
        if not candidate.violating_condition.startswith(prefix):
            return None
        expression = candidate.violating_condition[len(prefix):].removesuffix('.')
        call = ast.parse(expression, mode='eval').body
        if (not isinstance(call, ast.Call) or call.args or call.keywords
                or not isinstance(call.func, ast.Attribute) or call.func.attr != consumer
                or not isinstance(call.func.value, ast.Name)):
            return None
        pair = {}
        for side in ('base', 'head'):
            sources = {observation.id: observation for observation in observations
                       if observation.path == candidate.file and observation.revision_side == side
                       and observation.status == 'success' and observation.scope == 'file'
                       and observation.start_line == 1}
            if len(sources) != 1:
                return None
            pair[side] = SourceObservation.model_validate(next(iter(sources.values())))
        if pair['base'].snapshot_id != pair['head'].snapshot_id:
            return None
        declarations = {side: _declarations(observation, owner, consumer)
                        for side, observation in pair.items()}
        old_class, old_init, old_consumer = declarations['base']
        new_class, new_init, new_consumer = declarations['head']
        if (_code(pair['base'], old_consumer) != _code(pair['head'], new_consumer)
                or declares_intentional_break(new_init)
                or declares_intentional_break(new_consumer)):
            return None
        old_assignment, new_assignment, attribute = _changed_assignment(old_init, new_init)
        if (candidate.start_line != new_assignment.lineno
                or candidate.existing_code != _code(pair['head'], new_assignment)):
            return None
        if len(path) == 2:
            arguments = new_consumer.args.posonlyargs + new_consumer.args.args
            if not arguments:
                return None
            receiver = arguments[0].arg
            if not any(isinstance(node, ast.Attribute) and node.attr == attribute
                       and isinstance(node.value, ast.Name) and node.value.id == receiver
                       and isinstance(node.ctx, ast.Load) for node in ast.walk(new_consumer)):
                return None
        requirement = f'Compatibility contract: {candidate.violating_condition} returns {candidate.expected}.'
        if (candidate.invariant != requirement or ast.get_docstring(old_class) != requirement
                or ast.get_docstring(new_class) != requirement):
            return None
        facts = method_comparison(tuple(pair.values()), candidate.file, path[-1], candidate.violating_condition,
                                  allow_registration=len(path) == 3)
        if facts['status'] != 'evaluated':
            return None
        base, head = facts['base'], facts['head']
        if (base['outcome'] != {'kind': 'return_value', 'value': candidate.expected}
                or head['outcome'] != {'kind': 'return_value', 'value': candidate.actual}
                or base['outcome'] == head['outcome']):
            return None
        register = {}
        if len(path) == 3:
            for side, cls in (('base', old_class), ('head', new_class)):
                fact = facts[side]['registration']
                if (not fact or fact['field'] != attribute
                        or path[1] != f"{owner}.{fact['symbol']}"):
                    return None
                register[side], = [node for node in cls.body
                                   if isinstance(node, ast.FunctionDef) and node.name == fact['symbol']]
            if _code(pair['base'], register['base']) != _code(pair['head'], register['head']):
                return None
        elif any(facts[side]['registration'] is not None for side in ('base', 'head')):
            return None
        citations = []
        for side, assignment, operation in (('base', old_assignment, old_consumer),
                                             ('head', new_assignment, new_consumer)):
            observation = pair[side]
            for node in (assignment, *([register[side]] if register else []), operation):
                citations.append(SourceCitation(observation_id=observation.id, start_line=node.lineno,
                    end_line=node.end_lineno, quote=_code(observation, node)))
        return FindingDecision(verdict='supported', checked_trigger=candidate.violating_condition,
            rationale='An unchanged authenticated compatibility contract and unchanged consumer independently establish the consequence of one changed constructor assignment.',
            path_analysis=('Fresh receiver, explicit same-instance registration into an empty built-in dictionary, and bounded selected-path replay.' if register else
                           'Fresh receiver, one differing literal attribute origin, and bounded selected-path replay.'),
            supporting_citations=tuple(citations), counter_citations=(), missing_evidence=())
    except (ValueError, TypeError, SyntaxError, AttributeError, RecursionError):
        return None
