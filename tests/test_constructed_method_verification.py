"""Constructed receiver paths require source-authenticated explicit authority."""
import pytest

from core.intelligence.receiver_provenance import method_comparison
from core.intent.observations import collect_observations
from core.review.budget import ReviewBudget
from core.runtime.models import Candidate
from core.verification.source_verifier import SourceFindingVerifier
from tests.test_input_snapshot import repository
from tests.test_source_finding_verifier import verification_case

TRIGGER = "Construct Settings(); call config.lookup('theme', None, False, None, ['system'])"
CONTRACT = f'Compatibility contract: {TRIGGER} returns [\'system\'].'


def source(insert=False, *, contract=CONTRACT, initializer='self.values = {}', extra='', method_note=''):
    added = 'selector=None, ' if insert else ''
    return (f'class Settings:\n    """{contract}"""\n'
            '    def __init__(self):\n'
            f'        {initializer}\n'
            f'    def lookup(self, key, transform=None, required=False, target=None, {added}fallback=None):\n'
            f'{method_note}'
            '        values = self.values\n'
            '        if key in values:\n'
            '            return values[key]\n'
            '        if not required:\n'
            '            return fallback\n'
            '        raise MissingValue(key)\n' + extra)


def candidate():
    return Candidate(bundle_id='B1', file='app.py', symbol='Settings.lookup', start_line=5,
        title='Inserted positional parameter changes missing-setting fallback',
        claim='The unchanged accepted call binds the supplied fallback to selector and returns None.',
        existing_code='            return fallback', invariant=CONTRACT, violating_condition=TRIGGER,
        expected="['system']", actual='None', execution_path=['Settings.lookup'])


def test_fresh_constructor_method_verifies_and_replays(verification_case):
    provider, snapshot = verification_case(before=source(), after=source(True))
    verifier = SourceFindingVerifier(provider=provider, snapshot=snapshot, complete=None, budget=ReviewBudget())
    assert verifier.verify(candidate(), None, []) == 'VERIFIED'
    record = verifier.records[-1]
    assert record.source_rule_id == 'python-constructed-method-contract-v1'
    assert record.attempts == ()
    record.validate_current(verifier.observations)
    forged = record.model_copy(update={'claim': record.claim.model_copy(update={'expected': '999'})})
    with pytest.raises(ValueError):
        forged.validate_current(verifier.observations)


@pytest.mark.parametrize('change', [
    {'contract': ''},
    {'contract': 'An intentional incompatible update.'},
    {'method_note': '        """Intentional incompatible change."""\n'},
    {'initializer': 'self.values = load_values()'},
    {'initializer': 'self.lookup = None'},
    {'extra': '    def invalid(self):\n        if False:\n            break\n'},
    {'extra': '    def invalid(self, item, item):\n        return item\n'},
    {'extra': '    def metadata(self, *args: unavailable()):\n        return None\n'},
    {'extra': '    @property\n    def values(self):\n        return {}\n'},
    {'extra': '    def change(self):\n        self.values = {}\n'},
])
def test_unknown_state_and_missing_authority_remain_unresolved(verification_case, change):
    provider, snapshot = verification_case(before=source(), after=source(True, **change))
    verifier = SourceFindingVerifier(provider=provider, snapshot=snapshot, complete=None, budget=ReviewBudget())
    assert verifier.verify(candidate(), None, []) == 'UNCERTAIN'
    assert all(r.verdict == 'unresolved' for r in verifier.records)


def test_keyword_compatible_update_is_not_a_regression(verification_case):
    provider, snapshot = verification_case(before=source(), after=source(True))
    observations, _ = collect_observations(provider, snapshot, ('app.py',))
    facts = method_comparison(observations, 'app.py', 'Settings.lookup',
                              "Construct Settings(); call config.lookup('theme', fallback=['system'])")
    assert facts['status'] == 'evaluated'
    assert facts['base']['outcome'] == facts['head']['outcome']


def test_unsupported_receiver_trigger_has_no_constructor_proof(verification_case):
    provider, snapshot = verification_case(before=source(), after=source(True))
    observations, _ = collect_observations(provider, snapshot, ('app.py',))
    facts = method_comparison(observations, 'app.py', 'Settings.lookup',
                              "Missing theme; call config.lookup('theme', fallback=['system'])")
    assert facts['status'] == 'unsupported'


@pytest.mark.parametrize('shadowed', [False, True])
def test_authenticated_cross_file_constructor_alias_is_a_lead(verification_case, shadowed):
    from core.intelligence.receiver_provenance import receiver_leads
    from core.review.evidence_transport import EvidenceView
    provider, snapshot = verification_case(before=source(), after=source(True))
    observations, _ = collect_observations(provider, snapshot, ('app.py',))
    # Alias source is read from the same pinned Git snapshot through the fixture.
    from tests.test_input_snapshot import git
    params = 'Config' if shadowed else ''
    (provider.root / 'fixture.py').write_text(
        f'from app import Settings as Config\ndef fixture({params}):\n    config = Config()\n    return config\n')
    git(provider.root, 'add', 'fixture.py')
    git(provider.root, 'commit', '-m', 'fixture constructor alias')
    snapshot = provider.resolve(snapshot.base_sha)
    observations, _ = collect_observations(provider, snapshot, ('app.py', 'fixture.py'))
    view = EvidenceView(provider, snapshot, observations=observations)
    leads = receiver_leads(observations, view=view)
    lead = next(row for row in leads if row['assignment_path'] == 'fixture.py')
    assert lead['definition_path'] == 'app.py'
    assert lead['candidate_class'] == 'Settings'
    assert lead['receiver_expression'] == 'config'
    assert lead['status'] == ('ambiguous' if shadowed else 'source_supported_possibility')
    assert lead['possible_receiver_state'] is None
    assert lead['remaining_uncertainty']


def test_public_export_is_risk_without_invented_external_usage(verification_case):
    from core.intelligence.api_compatibility import compatibility_facts
    from core.review.evidence_transport import EvidenceView
    provider, snapshot = verification_case(before="__all__ = ['Settings']\n" + source(),
                                           after="__all__ = ['Settings']\n" + source(True))
    observations, _ = collect_observations(provider, snapshot, ('app.py',))
    sides = {o.revision_side: o for o in observations}
    view = EvidenceView(provider, snapshot, observations=observations)
    fact = compatibility_facts(sides['base'], sides['head'], 'Settings.lookup',
                               "config.lookup('theme', None, False, None, ['system'])", view=view)
    assert fact['public_api'] == 'explicit_export'
    assert fact['signature_change'] and fact['positional_rebinding']
    assert fact['external_consumer_risk']
    assert not fact['external_consumer_demonstrated']
    assert not fact['confirmed_violation']
    assert fact['authority'] == 'unestablished'


@pytest.mark.parametrize(('authority', 'intentional'), [(True, False), (False, False), (True, True)])
def test_method_path_through_canonical_runtime(verification_case, monkeypatch, authority, intentional):
    import json
    from types import SimpleNamespace

    from config import settings
    from core.agent.bundle_agent import BundleAgent
    from core.runtime.review_runtime import ReviewRuntime
    from tests.test_semantic_review import assessment

    monkeypatch.setattr(settings, 'retrieval_profile', 'lexical')
    contract = CONTRACT if authority else 'Returns a setting.'
    method_note = '        """Intentional incompatible change."""\n' if intentional else ''
    provider, snapshot = verification_case(before=source(contract=contract),
                                           after=source(True, contract=contract, method_note=method_note))
    packets = []

    def respond(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n')[1])
        packets.append(packet)
        if 'units' in packet:
            rows = []
            for unit in packet['units']:
                row = assessment(unit['unit_id'], regression=True)
                row['hypothesis'] = dict(symbol='Settings.lookup', trigger=TRIGGER,
                    expected=dict(kind='return_value', property='return', value="['system']"),
                    suspected=dict(kind='return_value', property='return', value='None'))
                rows.append(row)
            return json.dumps({'assessments': rows})
        values = {}
        for side, value in [('base', "['system']"), ('head', 'None')]:
            span = next(s for s in packet['source_spans'] if s['side'] == side
                        and s['text'].strip() == 'return fallback')
            values[side] = dict(kind='return_value', property='return', value=value,
                                span_id=span['span_id'])
        return json.dumps(dict(conclusion='violation_supported', reason='positional fallback rebinds',
                               missing_evidence=[], **values))

    agent = BundleAgent(llm=respond, discovery_protocol='semantic')
    runtime = ReviewRuntime(agent=agent, rule_engine=lambda *a, **k: [])
    result = runtime.run(SimpleNamespace(review_snapshot=snapshot, input_provider=provider,
        pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha,
        full_diff=provider.diff(snapshot), files_changed=['app.py']))
    assert len(packets) == 2
    assert result.agent_runs[0]['candidate_count'] == 1
    assert bool(result.product_findings) is (authority and not intentional)
    assert bool(result.advisories) is (not authority and not intentional)
    if authority and not intentional:
        assert result.product_findings[0].line == 5
        assert result.finding_verifications[-1].source_rule_id == 'python-constructed-method-contract-v1'
        assert not result.finding_assessments[0]['blocking']
    else:
        assert result.finding_verifications[-1].verdict == 'unresolved'


@pytest.mark.parametrize(('base_exports', 'head_exports', 'intentional'), [
    (True, False, True),
    (False, True, False),
])
def test_public_shape_and_intentional_break_stay_directional(verification_case, base_exports, head_exports, intentional):
    from core.intelligence.api_compatibility import compatibility_facts
    from core.review.evidence_transport import EvidenceView

    export = "__all__ = ['Settings']\n"
    before, after = source(), source(True)
    if intentional:
        after = after.replace("        values = self.values", '        """Intentional incompatible change."""\n        values = self.values')
        assert 'Intentional incompatible change.' in after
    provider, snapshot = verification_case(before=(export if base_exports else '') + before,
                                           after=(export if head_exports else '') + after)
    observations, _ = collect_observations(provider, snapshot, ('app.py',))
    sides = {o.revision_side: o for o in observations}
    fact = compatibility_facts(sides['base'], sides['head'], 'Settings.lookup',
                               "config.lookup('theme', None, False, None, ['system'])",
                               view=EvidenceView(provider, snapshot, observations=observations))
    assert fact['declared_exports'] == {'base': base_exports, 'head': head_exports}
    assert fact['external_consumer_risk'] is base_exports
    assert bool(fact['counterevidence']) is intentional
    if intentional:
        assert fact['counterevidence'][0]['side'] == 'head'
    assert not fact['confirmed_violation']
