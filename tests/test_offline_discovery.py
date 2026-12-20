"""Offline discovery, graph identity, and budget checks. No provider calls."""
import json
import pytest
from core.agent.semantic import ChangeAssessment, canonical_requirement_reference, _assessment_schema
from core.input.snapshot import GitSnapshotProvider
from core.input.tools import SnapshotBundleTools
from core.intelligence.call_binding import binding_facts
from core.intelligence.changes import build_change_context
from core.intent.investigator import RequirementDecision, RequirementRun, validate_decision
from core.intent.observations import collect_observations
from core.intent.service import ScopedRequirement
from core.repository_knowledge.graph_artifacts import SnapshotGraphStore, digest, PINS, VERSION, UPSTREAM
from core.repository_knowledge.snapshot_graph import LeadResult, RetrievalBudget, SnapshotGraphProvider, SnapshotLeadRetrieval
from core.review.context_selection import plan_context_questions, retrieve_context_questions, pack_request_context
from core.review.evidence_transport import EvidenceView
from core.runtime.models import Bundle
from core.verification.diff_index import build_diff_index
from tests.test_input_snapshot import git
from tests.test_snapshot_graphify import RecordedExtractor


IDENTITY = {'version': VERSION, 'upstream': UPSTREAM, 'source_hash': digest(PINS), 'dependencies_hash': 'fixture-only'}


def _repo(tmp_path, files_before, files_after):
    root = tmp_path / 'repo'
    root.mkdir()
    git(root, 'init')
    git(root, 'config', 'user.name', 'offline fixture')
    git(root, 'config', 'user.email', 'fixture@invalid')
    for name, text in files_before.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git(root, 'add', '.')
    git(root, 'commit', '-m', 'base')
    base = git(root, 'rev-parse', 'HEAD')
    for name, text in files_after.items():
        (root / name).write_text(text)
    git(root, 'add', '.')
    git(root, 'commit', '-m', 'head')
    provider = GitSnapshotProvider(root)
    return provider, provider.resolve(base)


def _bundle(provider, snapshot, paths):
    diff = provider.diff(snapshot)
    changes = build_change_context(provider, snapshot, paths)
    units = [{'id': 'CU-001', 'path': paths[0], 'kind': 'source', 'symbols': [changes.changes[0].symbol],
              'start_line': changes.changes[0].head_line or 1, 'end_line': changes.changes[0].head_end_line or 1}]
    bundle = Bundle(id='B', paths=paths, units=units, change_context={
        'snapshot_id': snapshot.id, 'changes': [c.model_dump() for c in changes.changes]})
    tools = SnapshotBundleTools(bundle, index=build_diff_index(diff), provider=provider, snapshot=snapshot)
    tools.evidence_view = EvidenceView(provider, snapshot)
    return bundle, tools


def test_requirement_reference_binds_unique_id_and_rejects_two_ids():
    requirements = [{'id': 'R1'}, {'id': 'R2'}]
    assert canonical_requirement_reference('R1 (app.py)', [{'id': 'R1'}]) == 'R1'
    assert canonical_requirement_reference('R1 mentions R2', requirements) is None
    assert canonical_requirement_reference('R10', [{'id': 'R1'}]) is None
    schema = _assessment_schema(('CU-001',), [{'id': 'R1'}])
    encoded = json.dumps(schema.model_json_schema())
    assert 'explicit_requirement' in encoded and 'R1' in encoded


def _unit(uid, path, symbol):
    return {'id': uid, 'path': path, 'kind': 'source', 'symbols': [symbol], 'start_line': 1, 'end_line': 2,
            'excerpt': 'def ' + symbol + '():\n    return 1\n'}


def _regression(uid, symbol='size'):
    literal = lambda value: {'kind': 'literal', 'property': 'result', 'value': value}
    return {'unit_id': uid, 'behavioral_delta': 'return value changed', 'contract': 'size stays defined',
            'contract_basis': 'source_inference', 'contract_reference': 'source', 'outcome': 'potential_regression',
            'evidence_refs': [uid], 'missing_evidence': [],
            'hypothesis': {'symbol': symbol, 'trigger': 'size(None)', 'expected': literal('0'), 'suspected': literal('TypeError')}}


def test_clean_conclusion_with_missing_evidence_stays_unresolved():
    from core.agent.bundle_agent import BundleAgent
    from core.review.inspection import collect_inspection
    row = {'unit_id': 'CU-001', 'behavioral_delta': 'guard removed', 'contract': 'size stays safe',
           'contract_basis': 'source_inference', 'contract_reference': 'source', 'outcome': 'no_regression_identified',
           'evidence_refs': ['CU-001'], 'missing_evidence': ['caller body was not shown'], 'hypothesis': None}
    ChangeAssessment.model_validate(row)
    bundle = Bundle(id='B', paths=['app.py'], units=[_unit('CU-001', 'app.py', 'size')])
    result = BundleAgent(llm=lambda _: json.dumps({'assessments': [row]}), discovery_protocol='semantic').run_result(bundle)
    coverage = collect_inspection(bundle.units, [bundle], [{'bundle_id': bundle.id, **result.to_dict()}])
    record = result.contract_assessments[0]['assessment']
    assert result.status == 'PARTIAL' and not result.candidates
    assert coverage.inspected == 0 and coverage.assessments[0].reason == 'caller body was not shown'
    assert record['disposition'] == 'unresolved' and record['evidence_status'] == 'incomplete'
    assert record['reason_code'] == 'completed_conclusion_withheld'


def test_duplicate_root_cause_keeps_the_first_hypothesis():
    from core.agent.bundle_agent import BundleAgent
    units = [_unit('CU-001', 'app.py', 'size'), _unit('CU-002', 'app.py', 'size')]
    calls = []
    def respond(prompt):
        calls.append(prompt)
        if len(calls) == 1:
            return json.dumps({'assessments': [_regression('CU-001'), _regression('CU-002')]})
        return 'not-json'
    result = BundleAgent(llm=respond, discovery_protocol='semantic').run_result(Bundle(id='B', paths=['app.py'], units=units))
    assert [h.id for h in result.hypotheses] == ['H-001']
    assert result.hypotheses[0].root_cause_id and result.hypotheses[0].file == 'app.py'
    assert any(item.get('reason') == 'duplicate_root_cause' and item.get('unit_id') == 'CU-002' for item in result.semantic_rejections)
    assert not any(getattr(c, 'verify_status', None) == 'verified' for c in result.candidates)


def test_equivalent_and_repair_changes_do_not_publish_findings(tmp_path):
    from core.agent.bundle_agent import BundleAgent
    parentheses = (
        {'app.py': 'def size(items):\n    return len(items)\n'},
        {'app.py': 'def size(items):\n    return (len(items))\n'})
    (tmp_path / 'parentheses').mkdir()
    provider, snapshot = _repo(tmp_path / 'parentheses', *parentheses)
    assert build_change_context(provider, snapshot, ['app.py']).changes == ()
    pairs = {
        'equivalent': (
            {'app.py': 'def size(items):\n    return len(items)\n'},
            {'app.py': 'def size(items):\n    count = len(items)\n    return count\n'}),
        'repair': (
            {'app.py': 'def size(items):\n    return len(items)\n'},
            {'app.py': 'def size(items):\n    if items is None:\n        return 0\n    return len(items)\n'}),
    }
    for _name, (before, after) in pairs.items():
        case = tmp_path / _name
        case.mkdir()
        provider, snapshot = _repo(case, before, after)
        bundle, _tools = _bundle(provider, snapshot, ['app.py'])
        change = bundle.change_context['changes'][0]
        assert change['symbol'] == 'size' and change['status'] == 'modified' and change['signature_changed'] is False
        row = {'unit_id': 'CU-001', 'behavioral_delta': 'body rewritten', 'contract': 'length is unchanged',
               'contract_basis': 'source_inference', 'contract_reference': 'source', 'outcome': 'fix_consistent',
               'evidence_refs': ['CU-001'], 'missing_evidence': [], 'hypothesis': None}
        result = BundleAgent(llm=lambda prompt, row=row: json.dumps({'assessments': [row]}), discovery_protocol='semantic').run_result(bundle)
        assert result.status == 'VALID_EMPTY' and not result.candidates


def test_boundary_validation_and_exception_shapes_stay_structural(tmp_path):
    before = {'rules.py': 'def can_register(age):\n    return age >= 18\n\ndef accept(items):\n    if not items:\n        return False\n    return True\n'}
    after = {'rules.py': 'def can_register(age):\n    return age > 18\n\ndef accept(items):\n    if not items:\n        raise ValueError("empty")\n    return True\n'}
    provider, snapshot = _repo(tmp_path, before, after)
    context = build_change_context(provider, snapshot, ['rules.py'])
    by_symbol = {c.symbol: c for c in context.changes}
    assert by_symbol['can_register'].status == 'modified' and by_symbol['accept'].status == 'modified'
    assert context.unresolved_context == ()
    bundle, tools = _bundle(provider, snapshot, ['rules.py'])
    questions = plan_context_questions(bundle.units, bundle.change_context, snapshot=snapshot, index=tools.index)
    assert questions and all(q.reason != 'verified_defect' for q in questions)
    assert not any(getattr(q, 'label', None) for q in questions)


def test_cross_file_caller_keeps_import_and_binding(tmp_path):
    before = {'api.py': 'def greet(name):\n    return "Hello " + name\n',
              'client.py': 'from api import greet\n\ndef render():\n    return greet("Ada")\n'}
    after = {'api.py': 'def greet(name, prefix):\n    return prefix + " " + name\n', 'client.py': before['client.py']}
    provider, snapshot = _repo(tmp_path, before, after)
    bundle, tools = _bundle(provider, snapshot, ['api.py'])
    questions = plan_context_questions(bundle.units, bundle.change_context, snapshot=snapshot, index=tools.index)
    rows = retrieve_context_questions(tools, questions)
    texts = [o['text'] for row in rows for o in row.get('observations', [])]
    assert any(text.startswith('from api import greet') and 'return greet("Ada")' in text for text in texts)
    from core.agent.semantic import _authenticate_changed_files
    _authenticate_changed_files(tools)
    facts = binding_facts(tuple(tools.source_observations.values()), snapshot.id, view=tools.evidence_view)
    assert any(f.get('side') == 'head' and f.get('binding') == 'incompatible' and 'prefix' in f.get('missing', []) for f in facts)


def test_body_only_change_captures_same_file_caller(tmp_path):
    before = {'app.py': 'def _size(items):\n    if items is None:\n        return 0\n    return len(items)\n\ndef size(items):\n    if items is None:\n        return 0\n    return _size(items)\n'}
    after = {'app.py': 'def _size(items):\n    return len(items)\n\ndef size(items):\n    if items is None:\n        return 0\n    return _size(items)\n'}
    provider, snapshot = _repo(tmp_path, before, after)
    bundle, tools = _bundle(provider, snapshot, ['app.py'])
    questions = plan_context_questions(bundle.units, bundle.change_context, snapshot=snapshot, index=tools.index)
    assert any(q.relation == 'callers' and q.reason == 'body_change_caller_contract' for q in questions)
    rows = retrieve_context_questions(tools, [q for q in questions if q.relation == 'callers' and q.side == 'head'])
    texts = [o['text'] for row in rows for o in row.get('observations', [])]
    assert any('return _size(items)' in text and 'if items is None' in text for text in texts)


def test_context_path_operation_can_cover_the_requirement(tmp_path):
    before = {'api.py': 'def greet(name):\n    return name\n', 'client.py': 'from api import greet\n\ndef render():\n    return greet("Ada")\n'}
    after = {'api.py': 'def greet(name, prefix):\n    return name\n', 'client.py': before['client.py']}
    provider, snapshot = _repo(tmp_path, before, after)
    observations, _ = collect_observations(provider, snapshot, ['api.py', 'client.py'])
    by_key = {(o.path, o.revision_side): o for o in observations}
    head = by_key[('client.py', 'head')]
    base = by_key[('client.py', 'base')]
    api = by_key[('api.py', 'head')]
    api_base = by_key[('api.py', 'base')]
    decision = RequirementDecision(requirement_id='R1', outcome='violated', rationale='render no longer binds',
        checked_scope='api.py and client.py', symbol='render', title='render call', trigger='render()',
        expected='returns', actual='TypeError', execution_path=['render'], anchor_observation_id=api.id, anchor_line=1,
        counterevidence=(), missing_evidence=(),
        citations=(
            {'observation_id': head.id, 'start_line': 4, 'end_line': 4, 'quote': '    return greet("Ada")'},
            {'observation_id': base.id, 'start_line': 4, 'end_line': 4, 'quote': '    return greet("Ada")'},
            {'observation_id': api.id, 'start_line': 1, 'end_line': 2, 'quote': api.text},
            {'observation_id': api_base.id, 'start_line': 1, 'end_line': 2, 'quote': api_base.text},
        ))
    requirement = ScopedRequirement(id='R1', description='render stays callable', acceptance_criterion='render stays callable',
                                    paths=('api.py',), context_paths=('client.py',))
    validate_decision(decision, RequirementRun(id='IR', requirement=requirement, observations=tuple(observations)))


def test_graph_artifact_follows_source_identity_across_review_config(tmp_path):
    root = tmp_path / 'repo'
    root.mkdir()
    git(root, 'init')
    git(root, 'config', 'user.name', 'graph fixture')
    git(root, 'config', 'user.email', 'fixture@invalid')
    (root / 'api.py').write_text('def greet(name):\n    return name\n')
    (root / 'client.py').write_text('from api import greet\n\ndef render():\n    return greet("Ada")\n')
    git(root, 'add', '.')
    git(root, 'commit', '-m', 'base')
    base = git(root, 'rev-parse', 'HEAD')
    (root / 'api.py').write_text('def greet(name, prefix):\n    return name\n')
    git(root, 'commit', '-am', 'head')
    provider = GitSnapshotProvider(root)
    built = provider.resolve(base, config={'arm': 'graph'})
    reviewed = provider.resolve(base, config={'provider': 'openai', 'model': 'gpt-6.2-sol'})
    assert built.id != reviewed.id and built.source_id == reviewed.source_id
    raw = {'nodes': [
        {'id': 'greet', 'label': 'greet()', 'source_file': 'api.py', 'source_location': 'L1', '_origin': 'ast'},
        {'id': 'render', 'label': 'render()', 'source_file': 'client.py', 'source_location': 'L3', '_origin': 'ast'}],
        'edges': [{'relation': 'calls', 'source': 'render', 'target': 'greet', 'source_file': 'client.py',
                   'source_location': 'L4', 'confidence': 'EXTRACTED', '_origin': 'ast', 'context': 'call'}],
        'failed_sources': []}
    store = SnapshotGraphStore(tmp_path / 'artifacts', identity=IDENTITY)
    for side in ('base', 'head'):
        store.build(provider, built, side, extractor=RecordedExtractor(raw))
    graph = SnapshotGraphProvider(store, provider, reviewed)
    lead = graph.query('greet', kind='callers', side='head')
    assert lead.status != 'unavailable' and lead.leads[0]['source_path'] == 'client.py'
    bundle, tools = _bundle(provider, reviewed, ['api.py'])
    tools.impact = SnapshotLeadRetrieval(provider, reviewed, graph=graph, changed_paths=['api.py'])
    questions = plan_context_questions(bundle.units, bundle.change_context, snapshot=reviewed, index=tools.index)
    rows = retrieve_context_questions(tools, questions)
    assert any(row.get('lookup', {}).get('graph_status') not in {None, 'unavailable'} for row in rows)
    package = {'units': [{'unit_id': 'CU-001', 'path': 'api.py'}], 'impact_context': rows, 'explicit_requirements': []}
    packed = pack_request_context(package, instruction='Assess', tools=tools, limit=22000)
    assert 'from api import greet' in json.dumps(packed)
    stale = provider.resolve(git(root, 'rev-parse', 'HEAD'))
    assert SnapshotLeadRetrieval(provider, stale, graph=SnapshotGraphProvider(store, provider, stale)).search('greet')['graph_status'] == 'unavailable'


def test_combined_lookup_ceiling_stays_at_four_queries(tmp_path):
    provider, snapshot = _repo(tmp_path, {'app.py': 'def size(items):\n    return len(items)\n'},
                               {'app.py': 'def size(items):\n    return len(items or ())\n'})
    assert RetrievalBudget.max_queries == 4
    class OneLead:
        def query(self, *args, **kwargs):
            return LeadResult('partial', 'lead', 'A', json.dumps([{'path': 'app.py', 'line': 1}]))
    retrieval = SnapshotLeadRetrieval(provider, snapshot, graph=OneLead(), changed_paths=['app.py'])
    first = retrieval.query('size', providers='both')
    second = retrieval.query('len', providers='both')
    third = retrieval.query('items', providers='both')
    assert retrieval.budget.queries == 4
    assert first['truncated'] is False and second['truncated'] is False
    assert third['truncated'] is True and third['lexical_status'] == 'budget_exhausted'


def test_cross_config_artifact_rejects_foreign_stale_and_other_extractor(tmp_path):
    from core.repository_knowledge.graph_artifacts import GraphUnavailable, encode
    (tmp_path / 'origin').mkdir()
    provider, built = _repo(tmp_path / 'origin',
        {'api.py': 'def greet(name):\n    return name\n', 'client.py': 'from api import greet\n\ndef render():\n    return greet("Ada")\n'},
        {'api.py': 'def greet(name, prefix):\n    return name\n', 'client.py': 'from api import greet\n\ndef render():\n    return greet("Ada")\n'})
    base = built.base_sha
    reviewed = provider.resolve(base, config={'provider': 'openai', 'model': 'gpt-6.2-sol'})
    assert built.id != reviewed.id and built.source_id == reviewed.source_id
    raw = {'nodes': [
        {'id': 'greet', 'label': 'greet()', 'source_file': 'api.py', 'source_location': 'L1', '_origin': 'ast'},
        {'id': 'render', 'label': 'render()', 'source_file': 'client.py', 'source_location': 'L3', '_origin': 'ast'}],
        'edges': [{'relation': 'calls', 'source': 'render', 'target': 'greet', 'source_file': 'client.py',
                   'source_location': 'L4', 'confidence': 'EXTRACTED', '_origin': 'ast'}],
        'failed_sources': []}
    store = SnapshotGraphStore(tmp_path / 'cache', identity=IDENTITY)
    for side in ('base', 'head'):
        store.build(provider, built, side, extractor=RecordedExtractor(raw))
    loaded = SnapshotGraphProvider(store, provider, reviewed).query('greet', kind='callers', side='head')
    assert loaded.status != 'unavailable' and loaded.leads[0]['source_path'] == 'client.py'
    head = provider.read(reviewed, 'client.py', 'head')
    assert head.content_sha256 and b'from api import greet' in head.content
    (tmp_path / 'foreign').mkdir()
    other, other_snap = _repo(tmp_path / 'foreign', {'other.py': 'def other():\n    return 1\n'}, {'other.py': 'def other():\n    return 2\n'})
    stolen = store.path(provider, built, 'head').read_bytes()
    dest = store.path(other, other_snap, 'head')
    dest.write_bytes(stolen)
    with pytest.raises(GraphUnavailable):
        store.load(other, other_snap, 'head')
    (tmp_path / 'origin' / 'repo' / 'api.py').write_text('def greet(name, prefix, title):\n    return name\n')
    git(tmp_path / 'origin' / 'repo', 'commit', '-am', 'later')
    later = provider.resolve(base, config={'provider': 'openai', 'model': 'gpt-6.2-sol'})
    assert later.source_id != reviewed.source_id
    with pytest.raises(GraphUnavailable):
        store.load(provider, later, 'head')
    alt = SnapshotGraphStore(tmp_path / 'cache', identity={**IDENTITY, 'dependencies_hash': 'other-extractor'})
    alt.path(provider, reviewed, 'head').write_bytes(stolen)
    with pytest.raises(GraphUnavailable):
        alt.load(provider, reviewed, 'head')
    forged = json.loads(stolen)
    forged['identity']['revision'] = 'stale'
    forged_path = store.path(provider, reviewed, 'head')
    forged_path.write_bytes(encode(forged))
    with pytest.raises(GraphUnavailable):
        store.load(provider, reviewed, 'head')


def test_graphify_extraction_reaches_serialized_request(tmp_path):
    provider, snapshot = _repo(tmp_path, {
        'api.py': 'def greet(name):\n    return name\n',
        'client.py': 'from api import greet\n\ndef render():\n    return greet("Ada")\n'}, {
        'api.py': 'def greet(name, prefix):\n    return prefix + name\n',
        'client.py': 'from api import greet\n\ndef render():\n    return greet("Ada")\n'})
    store = SnapshotGraphStore(tmp_path / 'graphify-cache')
    for side in ('base', 'head'):
        store.build(provider, snapshot, side)
    graph = SnapshotGraphProvider(store, provider, snapshot)
    lead = graph.query('greet', kind='callers', side='head', path='api.py')
    assert lead.status != 'unavailable'
    assert any(row['source_path'] == 'client.py' and row['source_symbol'] == 'render' for row in lead.leads)
    bundle, tools = _bundle(provider, snapshot, ['api.py'])
    tools.impact = SnapshotLeadRetrieval(provider, snapshot, graph=graph, changed_paths=['api.py'])
    rows = retrieve_context_questions(tools, plan_context_questions(bundle.units, bundle.change_context, snapshot=snapshot, index=tools.index))
    texts = [o.get('text', '') for row in rows for o in row.get('observations', [])]
    packed = json.dumps(pack_request_context({'units': [{'unit_id': 'CU-001', 'path': 'api.py'}], 'impact_context': rows}, instruction='Assess', tools=tools, limit=22000))
    assert any(text.startswith('from api import greet') and 'return greet("Ada")' in text for text in texts)
    assert 'from api import greet' in packed and 'return greet(\\"Ada\\")' in packed
    assert any(row.get('lookup', {}).get('graph_status') not in {None, 'unavailable'} for row in rows)


def test_conditional_fallback_measures_shared_four_query_budget(tmp_path):
    before = {'api.py': 'def greet(name):\n    return render(name)\n\ndef render(name):\n    return name\n\ndef suffix(text):\n    return text\n',
              'client.py': 'from api import greet\n\ndef show():\n    return greet("Ada")\n'}
    after = {'api.py': 'def greet(name, prefix):\n    return render(name, prefix) + suffix(prefix)\n\ndef render(name, prefix):\n    return prefix + name\n\ndef suffix(text):\n    return text\n',
             'client.py': before['client.py']}
    provider, snapshot = _repo(tmp_path, before, after)
    bundle, tools = _bundle(provider, snapshot, ['api.py'])
    questions = plan_context_questions(bundle.units, bundle.change_context, snapshot=snapshot, index=tools.index)
    supported = [q for q in questions if q.relation != 'none']
    assert len(supported) > 4
    tools.impact = SnapshotLeadRetrieval(provider, snapshot, graph=None, changed_paths=['api.py'])
    rows = retrieve_context_questions(tools, questions)
    assert tools.impact.budget.queries == 4
    retrieved = [row for row in rows if row['role_status'] == 'retrieved']
    deferred = [row for row in rows if row['role_status'] == 'deferred']
    assert retrieved and deferred
    assert all(row.get('lookup', {}).get('lexical_status') != 'not_requested' or row['role_status'] == 'deferred' for row in rows if row['question']['relation'] != 'none')
    again = retrieve_context_questions(tools, questions)
    assert tools.impact.budget.queries == 4 and again == rows
    class Fitting:
        def query(self, symbol, *, kind='callers', side='head', path='', preferred_paths=(), deadline=None):
            return LeadResult('partial', 'lead', 'G', json.dumps([{'path': 'client.py', 'line': 4, 'relation': 'calls',
                'source_path': 'client.py', 'source_symbol': 'show', 'target_path': 'api.py', 'target_symbol': symbol}]))
    lexical_only = tools.impact.budget.queries
    tools.context_questions = {}
    tools.impact = SnapshotLeadRetrieval(provider, snapshot, graph=Fitting(), changed_paths=['api.py'])
    graph_rows = retrieve_context_questions(tools, questions)
    assert tools.impact.budget.queries <= lexical_only
    assert any(row.get('lookup', {}).get('lexical_status') == 'not_requested' and row['role_status'] == 'retrieved' for row in graph_rows)


def test_clean_assessment_does_not_close_an_incompatible_binding(tmp_path):
    from core.agent.bundle_agent import BundleAgent
    from core.review.inspection import collect_inspection
    before = {'api.py': 'def greet(name):\n    return name\n', 'client.py': 'from api import greet\n\ndef render():\n    return greet("Ada")\n'}
    after = {'api.py': 'def greet(name, prefix):\n    return name\n', 'client.py': before['client.py']}
    provider, snapshot = _repo(tmp_path, before, after)
    bundle, tools = _bundle(provider, snapshot, ['api.py'])
    row = {'unit_id': 'CU-001', 'behavioral_delta': 'parameter added', 'contract': 'callers still bind',
           'contract_basis': 'source_inference', 'contract_reference': 'source', 'outcome': 'fix_consistent',
           'evidence_refs': ['CU-001'], 'missing_evidence': [], 'hypothesis': None}
    result = BundleAgent(llm=lambda _: json.dumps({'assessments': [row]}), discovery_protocol='semantic').run_result(bundle, tools)
    coverage = collect_inspection(bundle.units, [bundle], [{'bundle_id': bundle.id, **result.to_dict()}])
    assert result.status == 'PARTIAL' and not result.candidates
    assert coverage.inspected == 0
    assert 'incompatible call binding remains unresolved' in coverage.assessments[0].reason
    assert result.contract_assessments[0]['assessment']['reason_code'] == 'structural_lead_unresolved'


def test_clean_conclusion_cannot_ignore_a_sampled_boundary(tmp_path):
    from core.agent.bundle_agent import BundleAgent
    from core.intelligence.behavior import build_behavior_context
    from core.review.inspection import collect_inspection
    before = {'rules.py': 'def can_register(age):\n    return age >= 18\n'}
    after = {'rules.py': 'def can_register(age):\n    return age > 18\n'}
    provider, snapshot = _repo(tmp_path, before, after)
    examples = build_behavior_context(provider, snapshot, ['rules.py'])
    assert any(fact['inputs'].get('age') == 18 for group in examples for fact in group['examples'])
    bundle, tools = _bundle(provider, snapshot, ['rules.py'])
    bundle.change_context['behavioral_examples'] = examples
    row = {'unit_id': 'CU-001', 'behavioral_delta': 'comparison changed', 'contract': 'boundary unchanged',
           'contract_basis': 'source_inference', 'contract_reference': 'source', 'outcome': 'no_regression_identified',
           'evidence_refs': ['CU-001'], 'missing_evidence': [], 'hypothesis': None}
    result = BundleAgent(llm=lambda _: json.dumps({'assessments': [row]}), discovery_protocol='semantic').run_result(bundle, tools)
    coverage = collect_inspection(bundle.units, [bundle], [{'bundle_id': bundle.id, **result.to_dict()}])
    assert result.status == 'PARTIAL' and not result.candidates
    assert coverage.inspected == 0
    assert 'sampled behavior difference remains unresolved' in coverage.assessments[0].reason
    assert result.contract_assessments[0]['assessment']['reason_code'] == 'structural_lead_unresolved'


def test_unsupported_expression_does_not_invent_a_behavior_conflict(tmp_path):
    from core.agent.bundle_agent import BundleAgent
    from core.intelligence.behavior import analyze_behavior_context, compare_pure
    before = {'app.py': 'def adjust(value):\n    return unknown(value)\n'}
    after = {'app.py': 'def adjust(value):\n    return other(value)\n'}
    assert compare_pure(before['app.py'], after['app.py']) == []
    provider, snapshot = _repo(tmp_path, before, after)
    assert analyze_behavior_context(provider, snapshot, ['app.py'])[0]['status'] == 'unsupported'
    bundle, tools = _bundle(provider, snapshot, ['app.py'])
    row = {'unit_id': 'CU-001', 'behavioral_delta': 'call renamed', 'contract': 'unsupported call stays unresolved',
           'contract_basis': 'source_inference', 'contract_reference': 'source', 'outcome': 'fix_consistent',
           'evidence_refs': ['CU-001'], 'missing_evidence': [], 'hypothesis': None}
    result = BundleAgent(llm=lambda _: json.dumps({'assessments': [row]}), discovery_protocol='semantic').run_result(bundle, tools)
    assert result.status == 'VALID_EMPTY' and not result.candidates


def test_independent_cases_cover_breakage_scope_repair_equivalence_and_boundaries(tmp_path):
    """Five constructed repositories. Oracle names stay in the test, not in source or prompts."""
    from core.intelligence.behavior import compare_pure
    from core.agent.semantic import _authenticate_changed_files
    labels = ('oracle-cross-file-break', 'oracle-private-scope', 'oracle-intentional-repair',
              'oracle-equivalent-behavior', 'oracle-boundary-change')

    cross = tmp_path / 'cross'
    cross.mkdir()
    before = {'api.py': 'def greet(name):\n    return name\n',
              'client.py': 'from api import greet\n\ndef render():\n    return greet("Ada")\n'}
    after = {'api.py': 'def greet(name, prefix):\n    return prefix + name\n', 'client.py': before['client.py']}
    provider, snapshot = _repo(cross, before, after)
    bundle, tools = _bundle(provider, snapshot, ['api.py'])
    questions = plan_context_questions(bundle.units, bundle.change_context, snapshot=snapshot, index=tools.index)
    rows = retrieve_context_questions(tools, questions)
    texts = [obs.get('text', '') for row in rows for obs in row.get('observations', [])]
    assert any(text.startswith('from api import greet') and 'return greet("Ada")' in text for text in texts)
    _authenticate_changed_files(tools)
    facts = binding_facts(tuple(tools.source_observations.values()), snapshot.id, view=tools.evidence_view)
    assert any(fact.get('binding') == 'incompatible' and 'prefix' in fact.get('missing', []) for fact in facts)
    packed = json.dumps(pack_request_context(
        {'units': [{'unit_id': 'CU-001', 'path': 'api.py'}], 'impact_context': rows},
        instruction='Assess', tools=tools, limit=22000))
    assert all(label not in packed for label in labels)

    private = tmp_path / 'private'
    private.mkdir()
    before = {'app.py': 'def _helper(items):\n    if items is None:\n        return 0\n    return len(items)\n\ndef publish(items):\n    return _helper(items)\n'}
    after = {'app.py': 'def _helper(items):\n    return len(items)\n\ndef publish(items):\n    return _helper(items)\n'}
    provider, snapshot = _repo(private, before, after)
    context = build_change_context(provider, snapshot, ['app.py'])
    assert [change.symbol for change in context.changes] == ['_helper']
    assert context.changes[0].signature_changed is False
    bundle, tools = _bundle(provider, snapshot, ['app.py'])
    questions = plan_context_questions(bundle.units, bundle.change_context, snapshot=snapshot, index=tools.index)
    assert questions and all(q.symbol == '_helper' and q.reason == 'body_change_caller_contract' for q in questions)
    rows = retrieve_context_questions(tools, [q for q in questions if q.side == 'head'])
    texts = [obs.get('text', '') for row in rows for obs in row.get('observations', [])]
    assert any('def publish(items):' in text and 'return _helper(items)' in text for text in texts)

    repair = tmp_path / 'repair'
    repair.mkdir()
    before = {'app.py': 'def size(items):\n    return len(items)\n'}
    after = {'app.py': 'def size(items):\n    if items is None:\n        return 0\n    return len(items)\n'}
    provider, snapshot = _repo(repair, before, after)
    context = build_change_context(provider, snapshot, ['app.py'])
    assert len(context.changes) == 1 and context.changes[0].signature_changed is False
    bundle, tools = _bundle(provider, snapshot, ['app.py'])
    _authenticate_changed_files(tools)
    facts = binding_facts(tuple(tools.source_observations.values()), snapshot.id, view=tools.evidence_view)
    assert not any(fact.get('binding') == 'incompatible' for fact in facts)

    equivalent = tmp_path / 'equivalent'
    equivalent.mkdir()
    before = {'app.py': 'def size(items):\n    return len(items)\n'}
    after = {'app.py': 'def size(items):\n    return (len(items))\n'}
    provider, snapshot = _repo(equivalent, before, after)
    assert build_change_context(provider, snapshot, ['app.py']).changes == ()
    rewritten = tmp_path / 'rewritten'
    rewritten.mkdir()
    before = {'app.py': 'def size(items):\n    return len(items)\n'}
    after = {'app.py': 'def size(items):\n    count = len(items)\n    return count\n'}
    provider, snapshot = _repo(rewritten, before, after)
    change = build_change_context(provider, snapshot, ['app.py']).changes[0]
    assert change.symbol == 'size' and change.signature_changed is False
    pure = compare_pure(before['app.py'], after['app.py'])
    assert not pure or all(fact['base']['value'] == fact['head']['value'] for fact in pure)

    boundary = tmp_path / 'boundary'
    boundary.mkdir()
    before = {'rules.py': 'def can_register(age):\n    return age >= 18\n'}
    after = {'rules.py': 'def can_register(age):\n    return age > 18\n'}
    provider, snapshot = _repo(boundary, before, after)
    change = build_change_context(provider, snapshot, ['rules.py']).changes[0]
    assert change.symbol == 'can_register' and change.status == 'modified' and change.signature_changed is False
    from core.intelligence.behavior import analyze_behavior_context, build_behavior_context
    pure = compare_pure(before['rules.py'], after['rules.py'])
    assert pure and pure[0]['inputs'] == {'age': 18}
    assert pure[0]['base']['value'] != pure[0]['head']['value']
    analyzed = analyze_behavior_context(provider, snapshot, ['rules.py'])
    assert analyzed[0]['status'] == 'sampled_difference'
    assert 'not a defect' in analyzed[0]['reason']
    assert 'equivalence' not in analyzed[0]['reason']
    visible = tmp_path / 'visible-boundary'
    visible.mkdir()
    before_visible = {'rules.py': 'def can_register(age, minimum):\n    return age >= minimum\n'}
    after_visible = {'rules.py': 'def can_register(age, minimum):\n    return age > minimum\n'}
    provider_visible, snapshot_visible = _repo(visible, before_visible, after_visible)
    visible_facts = compare_pure(before_visible['rules.py'], after_visible['rules.py'])
    assert any(fact['base']['value'] != fact['head']['value'] for fact in visible_facts)
    assert build_change_context(provider_visible, snapshot_visible, ['rules.py']).changes[0].signature_changed is False
    bundle, tools = _bundle(provider, snapshot, ['rules.py'])
    questions = plan_context_questions(bundle.units, bundle.change_context, snapshot=snapshot, index=tools.index)
    rows = retrieve_context_questions(tools, questions)
    packed = json.dumps(pack_request_context(
        {'units': [{'unit_id': 'CU-001', 'path': 'rules.py'}], 'impact_context': rows},
        instruction='Assess', tools=tools, limit=22000))
    assert all(label not in packed for label in labels)
    assert 'can_register' in packed
