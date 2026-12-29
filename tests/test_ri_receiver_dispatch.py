"""Directional source navigation, never dispatch or behavioral proof."""
import pytest

from core.review.context_selection import retrieve_context_questions
from tests.test_context_questions import setup_case


SERVICE = 'class Service:\n    def fetch(self): return 1\n'
FIXTURE = """from app import Service as API
import pytest

class Box:
    def __init__(self, client):
        self.api = client

@pytest.fixture
def resource():
    obj = Box(client=API())
    return obj

def test_fetch(resource):
    return resource.api.fetch()
"""


@pytest.mark.parametrize('initializer', [
    'obj = Box(client=API())', 'obj = Box(API())', 'obj = Holder()\n    obj.api = API()',
])
def test_injected_attribute_is_a_directional_binding_lead(tmp_path, initializer):
    src = FIXTURE.replace('obj = Box(client=API())', initializer)
    _, snapshot, _, tools, questions = setup_case(
        tmp_path, SERVICE, SERVICE.replace('self)', 'self, key)'), {'test_client.py': src})
    rows = retrieve_context_questions(tools, questions)
    assert {row['question']['side'] for row in rows} == {'base', 'head'}
    for row in rows:
        assert row['role_status'] == 'ambiguous'
        nav = row['source_navigation'][0]
        assert nav['runtime_dispatch'] == 'unestablished'
        side = row['question']['side']
        assert nav['receiver_path']['revision_sha'] == snapshot.revision(side)
        assert nav['receiver_path']['binding_if_dispatched'] == (
            'compatible' if side == 'base' else 'incompatible')
        assert 'API()' in row['observations'][0]['text']


@pytest.mark.parametrize('change', [
    'resource.api = other', 'resource = replacement',
    'if flag:\n        resource.api = other', 'del resource.api',
])
def test_mutated_receiver_has_no_provenance(tmp_path, change):
    src = FIXTURE.replace('return resource', change + '\n    return resource')
    _, _, _, tools, questions = setup_case(tmp_path, SERVICE, SERVICE.replace('1', '2'),
                                          {'test_client.py': src})
    for row in retrieve_context_questions(tools, questions):
        assert not row['source_navigation']


def test_updated_call_accepts_required_argument(tmp_path):
    src = FIXTURE.replace('api.fetch()', 'api.fetch("item")')
    _, _, _, tools, questions = setup_case(
        tmp_path, SERVICE, SERVICE.replace('self)', 'self, key)'), {'test_client.py': src})
    head = next(row for row in retrieve_context_questions(tools, questions)
                if row['question']['side'] == 'head')
    assert head['source_navigation'][0]['receiver_path']['binding_if_dispatched'] == 'compatible'
    assert head['role_status'] == 'ambiguous'


def test_alias_cannot_use_a_subsequent_field_write(tmp_path):
    src = ('from app import Service\ndef use():\n    obj = Box()\n    old = obj.api\n'
           '    obj.api = Service()\n    return old.fetch()\n')
    _, _, _, tools, questions = setup_case(tmp_path, SERVICE, SERVICE.replace('1', '2'),
                                          {'client.py': src})
    for row in retrieve_context_questions(tools, questions):
        assert all('receiver_path' not in lead for lead in row['source_navigation'])


def test_mutation_through_constructor_alias_invalidates_attribute(tmp_path):
    src = FIXTURE.replace('self.api = client', 'self.api = client\n        alias = self\n        alias.api = Other()')
    _, _, _, tools, questions = setup_case(tmp_path, SERVICE, SERVICE.replace('1', '2'), {'test_client.py': src})
    for row in retrieve_context_questions(tools, questions):
        assert all('receiver_path' not in lead for lead in row['source_navigation'])
