"""Only an independently calculated same-input outcome closes introduction."""
from core.domain.finding_verification import DispositionAssessment
from core.review import investigation
from core.review.continuity import _method
from tests.test_hypothesis_investigation import ledger_with_invocation, observed_proof


def test_rest_mapping_rebinds_receiver():
    method = 'def assign(self, data):\n    match data:\n        case {**self}: self.ready = True'
    assert _method(method) is None


def test_preexisting_unsatisfied_return_refutes_only_introduction(tmp_path):
    row, _ = ledger_with_invocation(tmp_path, 'def score(x):\n    return x > 5\n',
                                   'def score(x):\n    return x > 6\n')
    proof = observed_proof('False', 'False', 'violation_refuted')
    assessment = DispositionAssessment(work_status='completed', protocol_status='valid')
    assert investigation.conclude(row, proof, assessment) == 'refuted'
    assert row['reason'] == 'authenticated_same_return_preexisting_for_trigger'
    assert row['refutation_scope'] == {'symbol': 'score', 'inputs': {'x': 5}}
    assert row['semantic_correctness'] == 'not_verified'


def test_matching_model_claim_does_not_close_missing_transport(tmp_path):
    row, _ = ledger_with_invocation(tmp_path, 'def score(x):\n    return x > 5\n',
                                   'def score(x):\n    return x > 6\n')
    row['obligations'].append(dict(role='evidence:missing', required=True, status='unavailable'))
    proof = observed_proof('False', 'False', 'violation_refuted')
    assessment = DispositionAssessment(work_status='completed', protocol_status='valid')
    assert investigation.conclude(row, proof, assessment) == 'unresolved'


def test_model_cannot_refute_real_transition_by_asserting_equal_results(tmp_path):
    row, _ = ledger_with_invocation(tmp_path, 'def score(x):\n    return x >= 5\n',
                                   'def score(x):\n    return x > 6\n')
    proof = observed_proof('False', 'False', 'violation_refuted')
    assessment = DispositionAssessment(work_status='completed', protocol_status='valid')
    assert investigation.conclude(row, proof, assessment) == 'unresolved'
    assert row['mechanical_conflict']


def test_false_and_zero_have_distinct_same_input_outcomes():
    from core.intelligence.behavior import compare_invocation
    before = 'def label(x): return x is False'
    after = 'def label(x): return x == 0'
    equivalent = compare_invocation(before, after, 'label', {'x': False})
    assert equivalent['base'] == equivalent['head'] == {'kind':'return_value','value':'True'}
    changed = compare_invocation(before, after, 'label', {'x': 0})
    assert changed['base']['value'] == 'False' and changed['head']['value'] == 'True'
