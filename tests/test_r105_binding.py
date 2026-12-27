"""R10.5 conditional signature facts over syntax and exact revision witnesses."""

import ast
import hashlib

import pytest

from core.domain.observations import observation_id
from core.intelligence.call_binding import (
    BindingUnsupported, bind_invocation, compare_call_binding, select_callable,
)
from core.intent.observations import collect_observations
from core.review.evidence_transport import EvidenceView
from tests.test_input_snapshot import repository
from tests.test_source_finding_verifier import verification_case


def method(parameters, preamble='', decorator=''):
    return f'{preamble}class Settings:\n{decorator}    def lookup({parameters}):\n        return fallback\n'


def call(expr):
    return ast.parse(expr, mode='eval').body


def captures(verification_case, previous, current):
    provider, snapshot = verification_case(before=method(previous), after=method(current))
    observations, _ = collect_observations(provider, snapshot, ['app.py'])
    sides = {o.revision_side: o for o in observations}
    return snapshot, EvidenceView(provider, snapshot), sides['base'], sides['head']


def test_bound_instance_rebinds_fifth_positional_fallback(verification_case):
    snapshot, view, base, head = captures(
        verification_case, 'self, key, transform=None, required=False, target=None, fallback=None',
        'self, key, transform=None, required=False, target=None, selector=None, fallback=None')
    expression = "config.lookup('timeout', None, False, None, [30])"
    fact = compare_call_binding(base, head, 'Settings.lookup', expression, view=view)
    assert fact['status'] == 'conditional'
    assert fact['positional_rebindings'] == [{'position': 5, 'base': 'fallback', 'head': 'selector'}]
    assert fact['omitted_parameters'] == ['fallback']
    assert fact['base']['source']['revision_sha'] == snapshot.base_sha
    assert fact['head']['source']['revision_sha'] == snapshot.head_sha
    assert fact['head']['source']['start_line'] == 2
    assert fact['head']['origins']['fallback'] == {'kind': 'default'}
    assert fact['consequence'] == 'changed_parameter_binding'

    swapped = compare_call_binding(head, base, 'Settings.lookup', expression, view=view)
    assert swapped['reason'] == 'invalid_directional_source'
    for key, value in [('revision_sha', snapshot.base_sha), ('file_sha256', 'f'*64)]:
        forged = head.model_copy(update={key: value})
        assert compare_call_binding(base, forged, 'Settings.lookup', expression,
                                    view=view)['reason'] == 'unauthenticated_source'
    text = '\n'.join(head.text.splitlines()[:2])
    clipped = head.model_copy(update={'end_line': 2, 'text': text, 'status': 'truncated',
        'scope': 'window', 'scope_symbol': '', 'excerpt_sha256': hashlib.sha256(text.encode()).hexdigest(),
        'id': observation_id(snapshot.id, 'head', head.path, text, 'truncated', start_line=1, scope='window')})
    assert view.authenticate(clipped, (clipped.path,))
    assert compare_call_binding(base, clipped, 'Settings.lookup', expression,
                                view=view)['reason'] == 'incomplete_operation_source'


def test_keyword_fallback_survives_added_keyword_only_argument(verification_case):
    _, view, base, head = captures(verification_case, 'self, key, /, fallback=None',
                                   'self, key, /, fallback=None, *, selector=None')
    fact = compare_call_binding(base, head, 'Settings.lookup',
                    "settings.lookup('timeout', fallback={'unit': (30, 's')})", view=view)
    assert fact['consequence'] == 'supplied_parameter_binding_unchanged'
    assert not fact['positional_rebindings']
    assert not fact['omitted_parameters']
    assert fact['base']['origins']['fallback']['kind'] == 'keyword'
    assert fact['head']['origins']['selector']['kind'] == 'default'


@pytest.mark.parametrize(('decorator','mode','receiver','parameters'), [
    ('', 'instance', 'self', 'self, key, /, *, fallback=None'),
    ('    @staticmethod\n', 'static', None, 'key, /, *, fallback=None'),
    ('    @classmethod\n', 'class', 'cls', 'cls, key, /, *, fallback=None'),
])
def test_bind_ordinary_method_modes(decorator, mode, receiver, parameters):
    target = select_callable(method(parameters, decorator=decorator), 'Settings.lookup')
    assert target.mode == mode
    binding = bind_invocation(target, call("config.lookup('timeout', fallback={'seconds': [30]})"))
    assert binding.receiver == receiver
    assert binding.values == {'key': 'timeout', 'fallback': {'seconds': [30]}}
    assert binding.origins['key'].position == 1


def test_runtime_implementation_follows_typing_overloads():
    text = '''from typing import overload
class Settings:
    @overload
    def lookup(self, key: str) -> str: ...
    @overload
    def lookup(self, key: int) -> int: ...
    def lookup(self, key, fallback=None):
        return fallback
'''
    target = select_callable(text, 'Settings.lookup')
    assert target.node.lineno == 7
    binding = bind_invocation(target, call('config.lookup(1)'))
    assert binding.values == {'key': 1, 'fallback': None}
    assert binding.origins['fallback'].kind == 'default'


@pytest.mark.parametrize(('preamble','decorator','tail','reason'), [
    ('', '    @wrap\n', '', 'unsupported_runtime_decorator'),
    ('staticmethod = wrap\n', '    @staticmethod\n', '', 'shadowed_method_decorator'),
    ('', '', '\nSettings.lookup = replacement\n', 'explicit_operation_rebinding'),
    ('', '', '\nsetattr(Settings, "lookup", replacement)\n', 'explicit_operation_rebinding'),
    ('', '', '\nSettings.__getattribute__ = replacement\n', 'dynamic_class_dispatch'),
    ('', '', '\n    lookup = property(read_value)\n', 'explicit_operation_rebinding'),
    ('', '', '\n    def __getattribute__(self, name):\n        return getattr(None, name)\n', 'dynamic_class_dispatch'),
])
def test_dynamic_definition_is_unsupported(preamble, decorator, tail, reason):
    with pytest.raises(BindingUnsupported) as err:
        select_callable(method('self, key, fallback=None', preamble, decorator) + tail, 'Settings.lookup')
    assert err.value.reason == reason


@pytest.mark.parametrize(('expression','reason','status'), [
    ('config.lookup(*values)', 'ambiguous_argument_unpacking', 'unsupported'),
    ('config.lookup(**items)', 'ambiguous_argument_unpacking', 'unsupported'),
    ('config.lookup(dynamic())', 'unsupported_argument_value', 'unsupported'),
    ('config.lookup(key=1)', 'positional_only_keyword', 'incompatible'),
    ('config.lookup(1, fallback=2, fallback=3)', 'duplicate_keyword_argument', 'incompatible'),
    ('Settings.lookup(1)', 'unestablished_bound_receiver', 'unsupported'),
    ('factory().lookup(1)', 'unestablished_bound_receiver', 'unsupported'),
])
def test_invocation_does_not_guess_at_argument_or_receiver_semantics(expression, reason, status):
    target = select_callable(method('self, key, /, *, fallback=None'), 'Settings.lookup')
    with pytest.raises(BindingUnsupported) as err:
        bind_invocation(target, call(expression))
    assert (err.value.reason, err.value.status) == (reason, status)


def test_does_not_evaluate_default_or_annotation_expressions():
    target = select_callable(method('self, key: annotation(), fallback=build()'), 'Settings.lookup')
    explicit = bind_invocation(target, call('config.lookup(1, fallback=3)'))
    assert explicit.values['fallback'] == 3
    with pytest.raises(BindingUnsupported) as err:
        bind_invocation(target, call('config.lookup(1)'))
    assert err.value.reason == 'unsupported_default_value'


def test_opaque_argument_and_bare_method_only_support_explicit_conditional_shape(verification_case):
    _, view, base, head = captures(verification_case, 'self, key, convert, fallback=None',
                                   'self, key, convert, selector=None, fallback=None')
    expression = "lookup('item', converter, [3])"
    assert compare_call_binding(base, head, 'Settings.lookup', expression,
                                view=view)['reason'] == 'unestablished_bound_receiver'
    fact = compare_call_binding(base, head, 'Settings.lookup', expression, view=view, assume_bound=True)
    assert fact['opaque_arguments'] == [{'kind': 'positional', 'position': 2}]
    assert fact['positional_rebindings'] == [{'position': 3, 'base': 'fallback', 'head': 'selector'}]


def test_positional_only_spelling_can_be_captured_in_extra_keywords():
    target = select_callable('def read(key=0, /, **options):\n    return options\n', 'read')
    bound = bind_invocation(target, call("read(key=1, fallback=3)"))
    assert bound.values == {'key': 0, 'options': {'key': 1, 'fallback': 3}}


@pytest.mark.parametrize(('prior','current','expr','consequence','rebinding'), [
    ('self, key, limit=0, fallback=None', 'self, key, fallback=None, limit=0',
     "cache.lookup('settings', 3, 7)", 'changed_parameter_binding',
     [{'position': 2, 'base': 'limit', 'head': 'fallback'},
      {'position': 3, 'base': 'fallback', 'head': 'limit'}]),
    ('self, key, fallback=None', 'self, key',
     "cache.lookup('settings', 7)", 'head_call_shape_incompatible', []),
])
def test_directional_reorder_or_removal(verification_case, prior, current, expr, consequence, rebinding):
    _, view, base, head = captures(verification_case, prior, current)
    fact = compare_call_binding(base, head, 'Settings.lookup', expr, view=view)
    assert fact['consequence'] == consequence
    assert fact['positional_rebindings'] == rebinding
    assert 'reachability_and_contract_unproved' in fact['assumptions']
    assert 'verified' not in fact


def test_positional_keyword_rebindings_preserve_variadic_destination(verification_case):
    _, view, base, head = captures(verification_case, 'self, key, **options',
                                  'self, key, *, fallback=None, **options')
    fact = compare_call_binding(base, head, 'Settings.lookup', "cache.lookup('item', fallback=[7])", view=view)
    assert fact['keyword_rebindings'] == [{'keyword': 'fallback', 'base': 'options', 'head': 'fallback'}]
    assert fact['consequence'] == 'changed_parameter_binding'
