"""Claim-scoped progress and conservative final verification over pinned source."""
import json

import pytest

from core.agent.bundle_agent import BundleAgent
from core.domain.finding_verification import DispositionAssessment
from core.intelligence.conditional_invocation import compare_claim, requires_receiver_confirmation
from core.intent.observations import collect_observations
from core.review.evidence_transport import EvidenceView, operation_capture
from core.review import investigation
from tests.test_context_questions import setup_case
from tests.test_semantic_review import assessment
from tests.test_source_finding_verifier import verification_case
from tests.test_input_snapshot import repository


def lookup(inserted=False):
    extra = "selector=None, " if inserted else ""
    return (
        "class Options:\n"
        f"    def lookup(self, name, transform=None, required=False, target=None, {extra}fallback=None):\n"
        "        values = self.values\n"
        "        if name in values:\n"
        "            return transform(values[name])\n"
        "        if not required:\n"
        "            return fallback\n"
        "        raise MissingValue(name)\n"
    )


def comparison(verification_case, trigger):
    provider, snapshot = verification_case(before=lookup(), after=lookup(True))
    observations, _ = collect_observations(provider, snapshot, ["app.py"])
    view = EvidenceView(provider, snapshot, observations=observations)
    operations = {obs.revision_side: operation_capture(view, obs, paths=("app.py",),
                  path="app.py", symbol="Options.lookup") for obs in observations}
    return compare_claim(view, operations, "app.py", "Options.lookup", trigger), view


def test_conditional_missing_key_closes_only_the_selected_path(verification_case):
    fact, view = comparison(verification_case,
                          "Missing theme; call config.lookup('theme', None, False, None, ['system']).")
    assert fact["status"] == "evaluated"
    assert fact["base"]["value"] == "['system']"
    assert fact["head"]["value"] == "None"
    assert fact["rebinding"]["omitted_parameters"] == ["fallback"]
    assert fact["authority"] == fact["public_reachability"] == "not_established"
    assert not fact["runtime_execution"]
    json.dumps(fact)
    assert any(p["reason"] == "unselected_branch" for p in fact["paths"]["head"]["skipped_ranges"])
    assert all(obs.status == "success" for obs in view.observations.values())


@pytest.mark.parametrize("trigger", [
    "Assume receiver {\"values\": {\"theme\": 1}}; call config.lookup('theme', None, False, None, 30)",
    "Missing theme; call config.lookup('theme', None, True, None, 30)",
    "With theme='1'; call lookup('theme', int, True, None, 30).",
])
def test_relevant_dynamic_paths_and_opaque_values_abstain(verification_case, trigger):
    fact, _ = comparison(verification_case, trigger)
    assert fact["status"] == "unsupported"
    assert "base" not in fact


def test_keyword_fallback_has_identical_conditional_outcome(verification_case):
    fact, _ = comparison(verification_case,
                        "Missing theme; call config.lookup('theme', fallback=['system']).")
    assert fact["base"] == fact["head"]
    assert not fact["rebinding"]["positional_rebindings"]


def test_canonical_method_candidate_keeps_assumptions(tmp_path):
    padding = "\n" + "# Unrelated source beyond the operation.\n" * 500
    _, snapshot, bundle, tools, _ = setup_case(tmp_path, lookup() + padding, lookup(True) + padding, {})
    tools.evidence_view = EvidenceView(tools.provider, snapshot)

    def respond(prompt):
        packet = json.loads(prompt.split("\nPACKAGE\n", 1)[1])
        if "units" in packet:
            rows = []
            for unit in packet["units"]:
                row = assessment(unit["unit_id"], regression=True)
                row["hypothesis"] = {
                    "symbol": "Options.lookup",
                    "trigger": "Missing theme; call config.lookup('theme', None, False, None, ['system']).",
                    "expected": {"kind": "return_value", "property": "result", "value": "['system']"},
                    "suspected": {"kind": "return_value", "property": "result", "value": "None"},
                }
                rows.append(row)
            return json.dumps({"assessments": rows})
        outcomes = {}
        for side, value in (("base", "['system']"), ("head", "None")):
            span = next(s for s in packet["source_spans"] if s["side"] == side
                        and s["start_line"] <= 7 <= s["end_line"])
            outcomes[side] = dict(kind="return_value", property="result", value=value, span_id=span["span_id"])
        return json.dumps(dict(conclusion="violation_supported", reason="conditional positional change",
                               missing_evidence=[], **outcomes))

    result = BundleAgent(llm=respond, discovery_protocol="semantic").run_result(bundle, tools)
    assert len(result.candidates) == 1
    candidate = result.candidates[0]
    assert requires_receiver_confirmation(candidate.violating_condition)
    row = result.proof_runs[0]["investigation"]
    assert row["candidate_scope"] == "conditional_source_only"
    assert row["disposition"] == "supported"
    coverage = [o for o in row["obligations"] if o["expected_scope"] == "dependency_coverage"]
    assert len(coverage) == 4
    assert all(o["validation_stage"] == "verification" and o["status"] == "deferred" for o in coverage)
    assert len({o["resolution_attempts"][-1]["coverage_id"] for o in coverage}) == 2
    from core.verification.source_verifier import SourceFindingVerifier
    from core.review.budget import ReviewBudget
    verifier = SourceFindingVerifier(complete=None, budget=ReviewBudget(),
                                     provider=tools.provider, snapshot=snapshot)
    assert verifier.verify(candidate, bundle, []) == "UNCERTAIN"


def test_partial_refutation_needs_independent_outcomes():
    from core.agent.semantic import RegressionLead, RegressionProof
    from tests.test_hypothesis_investigation import observed_proof
    lead = RegressionLead(symbol="Options.lookup", trigger="config.lookup('theme')",
        expected=dict(kind="return_value", property="return_value", value="2"),
        suspected=dict(kind="return_value", property="return_value", value="None"))
    proof = observed_proof("1", "None", "violation_refuted")
    row = dict(claim_scope="direct_operation", contract_basis="source_inference",
               conditional_invocation=dict(status="evaluated",
                   base=dict(kind="return_value", value="1"), head=dict(kind="return_value", value="None")))
    assert investigation.corrected_expected_outcome(row, proof, lead).value == "1"
    assert proof.conclusion == "violation_refuted"
    row["contract_basis"] = "explicit_requirement"
    assert investigation.corrected_expected_outcome(row, proof, lead) is None
