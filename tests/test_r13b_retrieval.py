"""R13B source-only regressions at retrieval and semantic delivery boundaries."""

import json

import pytest

from core.agent.bundle_agent import BundleAgent
from core.review.context_selection import retrieve_context_questions, mark_request_delivery
from core.review.evidence_transport import EvidenceView
from tests.test_context_questions import setup_case
from tests.test_semantic_review import assessment


@pytest.mark.parametrize('client, relation', [
    ('from app import Renderer as R\ndef caller():\n    return R().render()\n', 'inline_constructor'),
    ('from app import Renderer as R\nclass Handler:\n    def __init__(self):\n'
     '        self.worker = R()\n    def caller(self):\n        return self.worker.render()\n',
     'constructor_attribute_receiver'),
    ('from app import Renderer\ndef caller(worker: Renderer):\n    return worker.render()\n',
     'annotated_receiver'),
    ('from app import Renderer\ndef make():\n    return Renderer()\n'
     'def caller():\n    worker = make()\n    return worker.render()\n', 'local_factory_receiver'),
    ('def caller(resource):\n    worker = resource.worker\n    return worker.render()\n',
     'attribute_alias_receiver'),
])
def test_receiver_source_is_delivered_as_uncertain_navigation(tmp_path, client, relation):
    before = 'class Renderer:\n    def render(self):\n        return "old"\n'
    _, snapshot, _, tools, questions = setup_case(
        tmp_path, before, before.replace('"old"', '"new"'), {'client.py': client})
    rows = retrieve_context_questions(tools, questions)
    assert len(rows) == 2
    for row in rows:
        assert row['role_status'] == 'ambiguous'
        assert row['source_navigation'][0]['relation'] == relation
        assert row['source_navigation'][0]['runtime_dispatch'] == 'unestablished'
        assert row['observations'][0]['revision_sha'] == snapshot.revision(row['question']['side'])


def test_ambiguous_receiver_loses_to_later_bound_candidate_in_same_file(tmp_path):
    before = 'class Renderer:\n    def render(self):\n        return "old"\n'
    client = ('from app import Renderer\ndef early(resource):\n    worker = resource.worker\n'
              '    return worker.render()\n\ndef preferred():\n    worker = Renderer()\n'
              '    return worker.render()\n')
    _, _, _, tools, questions = setup_case(tmp_path, before, before.replace('"old"', '"new"'),
                                           {'client.py': client})
    for row in retrieve_context_questions(tools, questions):
        assert row['role_status'] == 'retrieved'
        assert 'def preferred()' in row['observations'][0]['text']
        assert row['candidate_selection'][0]['receiver_uncertain'] is False


def test_role_delivery_cannot_satisfy_another_claim(tmp_path):
    import hashlib
    from core.review.investigation import delivered_roles

    _, _, _, tools, questions = setup_case(tmp_path)
    row = retrieve_context_questions(tools, questions[:1])[0]
    prompt = 'proof\nPACKAGE\n' + json.dumps(dict(hypothesis_id='H-1', contract_context=[row]))
    mark_request_delivery(tools, prompt, 'semantic_proof')
    digest = hashlib.sha256(prompt.encode()).hexdigest()
    for claim, receipt, expected in [('H-1', digest, 'satisfied'), ('H-2', digest, 'unresolved'),
                                     ('H-1', '0'*64, 'unresolved')]:
        obligation = dict(role='relationship:' + questions[0].id, status='unresolved')
        delivered_roles(dict(hypothesis_id=claim, obligations=[obligation]), tools, prompt_sha256=receipt)
        assert obligation['status'] == expected


@pytest.mark.parametrize('expanded_budget', [False, True])
def test_changed_value_consumer_is_delivered_in_semantic_proof(tmp_path, expanded_budget):
    before = ('class Formatter:\n    def __init__(self):\n        self.mode = "plain"\n'
              '\n    def serialize(self):\n        if self.mode == "plain":\n'
              '            return "source"\n        return "encoded"\n')
    provider, snapshot, bundle, tools, _ = setup_case(tmp_path, before,
                                                before.replace('mode = "plain"', 'mode = "compact"'), {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    if expanded_budget:
        tools.impact.budget.ceilings = (64, 256, 500000, 4)
    else:
        from config import settings
        from core.repository_knowledge.retrieval_profile import development_budget
        tools.impact.budget = development_budget(settings)
    packets = []

    def complete(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' in packet:
            rows = []
            for unit in packet['units']:
                row = assessment(unit['unit_id'], regression=True)
                row['hypothesis']['symbol'] = 'Formatter.__init__'
                rows.append(row)
            return json.dumps(dict(assessments=rows))
        packets.append(packet)
        return json.dumps(dict(conclusion='unresolved', reason='Fixture abstains',
                               missing_evidence=['Contract'], base=None, head=None))

    result = BundleAgent(llm=complete, discovery_protocol='semantic').run_result(bundle, tools)
    assert len(packets) == 1
    nav, = [row for row in packets[0]['source_results']
            if row['request']['tool'] == 'find_value_consumers']
    obs = nav['result']['observation']
    assert 'def serialize' in obs['text'] and obs['revision_sha'] == snapshot.head_sha
    assert nav['result']['relationship']['runtime_dispatch'] == 'unestablished'
    run, = result.proof_runs
    assert run['investigation']['context_recovery']['stop_reason'] == 'one_contextual_consumer_captured'
    assert any(call.get('delivered') for call in result.tool_calls if call.get('id') == nav['id'])
    assert not result.candidates


@pytest.mark.parametrize('alias', ['from .engine import handle as exported',
                                  'from .engine import handle as exported\nexported = other'])
def test_package_reexport_requires_an_unambiguous_pinned_destination(tmp_path, alias):
    from core.review.source_tools import SourceRequest, explore

    (tmp_path / 'widget').mkdir()
    provider, snapshot, _, tools, _ = setup_case(tmp_path, extras={
        'client.py': 'from widget import exported\ndef action():\n    return exported()\n',
        'widget/__init__.py': alias + '\n',
        'widget/engine.py': 'def handle():\n    return "anchored"\n',
    })
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = explore(tools, SourceRequest(tool='resolve_import', side='base', path='client.py',
                                          query='exported', line=1, direction='imports'),
                     calls=[], review_budget=None, origin='H-1', question='Original declaration',
                     capacity=True)['result']
    if 'exported =' in alias:
        assert result['status'] == 'unavailable'
        return
    assert result['status'] == 'captured'
    assert result['observation']['path'] == 'widget/engine.py'
    assert result['observation']['revision_sha'] == snapshot.base_sha
    assert result['reexport']['path'] == 'widget/__init__.py'


@pytest.mark.parametrize('client, path, relation', [
    ('from app import Renderer\nclass Child(Renderer):\n'
     '    def display(self):\n        return super().render()\n', 'client.py', 'superclass_member'),
    ('from app import Renderer\nfrom pytest import fixture\n@fixture\ndef renderer():\n'
     '    return Renderer()\ndef test_render(renderer):\n    assert renderer.render()\n',
     'tests/test_widget.py', 'fixture_receiver'),
])
def test_super_and_fixture_relations_leave_dispatch_unresolved(tmp_path, client, path, relation):
    before = 'class Renderer:\n    def render(self):\n        return "old"\n'
    (tmp_path / path).parent.mkdir(exist_ok=True)
    _, _, _, tools, questions = setup_case(tmp_path, before, before.replace('"old"', '"new"'), {path: client})
    for row in retrieve_context_questions(tools, questions):
        assert row['role_status'] == 'ambiguous'
        assert row['source_navigation'][0]['relation'] == relation
        assert row['source_navigation'][0]['runtime_dispatch'] == 'unestablished'


def test_fixture_provided_attribute_alias_preserves_receiver_uncertainty(tmp_path):
    from core.review.context_selection import retrieve_context_questions

    before = 'class Service:\n    def check(self): return 1\n'
    _, _, _, tools, questions = setup_case(tmp_path, before, before.replace('return 1', 'return 2'), {
        'test_resource.py': (
            'import pytest\n@pytest.fixture\ndef resource():\n    return factory()\n'
            'def test_fixture(resource):\n    proxy = resource.captured\n    assert proxy.check()\n'
        ),
    })
    rows = retrieve_context_questions(tools, questions)
    links = [link for row in rows for link in row['source_navigation']]
    assert any(link['relation'] == 'fixture_attribute_alias_receiver' for link in links)
    assert all(link['runtime_dispatch'] == 'unestablished' for link in links)
    assert all(row['role_status'] == 'ambiguous' for row in rows if row['observation_refs'])
