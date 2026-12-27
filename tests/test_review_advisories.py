"""Offline checks for qualified advisory evidence and publication separation."""
from copy import deepcopy
from dataclasses import replace
import hashlib
import json

import pytest

from core.domain.observations import SourceCitation, observation_id
from core.intelligence.conditional_invocation import compare_claim
from core.intent.observations import collect_observations
from core.output.publication import build_publication_plan, render_review_report
from core.review.contract import ReviewTarget
from core.review.evidence_transport import EvidenceView, authenticate_recorded_sources
from core.review.advisories import _advisory_id, build_advisories
from core.runtime.models import ReviewResult
from tests.test_constructed_method_verification import TRIGGER, source
from tests.test_input_snapshot import repository  # noqa: F401
from tests.test_source_finding_verifier import verification_case  # noqa: F401


def compare(provider, snapshot, symbol, trigger):
    observations, _ = collect_observations(provider, snapshot, ("app.py",))
    view = EvidenceView(provider, snapshot, observations=observations)
    operations = {obs.revision_side: {"observation_id": obs.id} for obs in observations}
    fact = compare_claim(view, operations, "app.py", symbol, trigger)
    row = {"hypothesis_id": "H-001", "conditional_invocation": fact, "trigger": trigger,
           "final_disposition": "unresolved", "reason": "contract unavailable"}
    return observations, view, row


def advisories(observations, view, *rows):
    return build_advisories([{"proof_runs": [{"investigation": row} for row in rows]}], observations, view)


def make_result(snapshot, observations, items):
    result = ReviewResult(decision=None, policy_reason="test",
                          source_observations=observations, advisories=items,
                          provenance={"input_snapshot": snapshot.model_dump(mode="json")},
                          target=ReviewTarget(repo="example/settings", number=17, base_sha=snapshot.base_sha,
                                              head_sha=snapshot.head_sha, diff_sha256=snapshot.diff_sha256,
                                              comparison_base_sha=snapshot.comparison_base_sha or ""))
    return replace(result, decision=result.policy_outcome.decision)


def test_advisory_round_trips_from_pinned_constructor_without_policy_effect(verification_case, monkeypatch, tmp_path):
    before, after = source(contract="Returns a setting."), source(True, contract="Returns a setting.")
    provider, snapshot = verification_case(before=before, after=after)
    observations, view, row = compare(provider, snapshot, "Settings.lookup", TRIGGER)
    items = advisories(observations, view, row)
    assert len(items) == 1
    item = items[0]
    assert item.category == "COMPATIBILITY_WARNING"
    assert (item.previous, item.current) == ("['system']", "None")
    assert not item.verified and not item.blocking and not item.publication_eligible

    result = make_result(snapshot, observations, items)
    recorded = ReviewResult.from_dict(result.to_dict())
    authenticate_recorded_sources(recorded)
    assert recorded.advisories == items
    assert not recorded.product_findings
    from benchmark.product_metrics import product_metrics
    old = recorded.to_dict()
    old.pop("advisories")
    metrics = product_metrics([recorded.to_dict(), old])
    assert metrics["inline_coverage"]["denominator"] == 0
    assert metrics["advisory_volume"] == {
        "reviews_with_advisory_reporting": 1,
        "counts": {"SOURCE_SUPPORTED_CONCERN": 0, "COMPATIBILITY_WARNING": 1},
    }
    assert recorded.policy_outcome == replace(recorded, advisories=[]).policy_outcome
    rendered = render_review_report(recorded, finding_id=item.id)
    assert "COMPATIBILITY_WARNING" in rendered
    assert f"BASE `app.py:5-11` @ `{snapshot.revision('base')}`" in rendered
    assert f"HEAD `app.py:5-11` @ `{snapshot.revision('head')}`" in rendered
    assert "consumer impact remain unresolved" in rendered

    from cli.main import app
    from typer.testing import CliRunner
    payload = tmp_path / "advisory.json"
    payload.write_text(json.dumps(recorded.to_dict()))
    runner = CliRunner()
    output = runner.invoke(app, ["explain", str(payload), item.id])
    assert output.exit_code == recorded.policy_outcome.exit_code
    assert item.id in output.output and "COMPATIBILITY_WARNING" in output.output
    output = runner.invoke(app, ["reproduce", str(payload), item.id])
    assert output.exit_code == 3 and "reproduction requires a finding ID" in output.output

    import core.input.preparation
    import core.review.checkpoints
    # Exercise the publication formatter without pretending the fixture is a pinned remote PR.
    monkeypatch.setattr(core.input.preparation, "validate_publication_input", lambda *_: None)
    monkeypatch.setattr(core.review.checkpoints, "validate_reviewer_provenance", lambda *_: None)
    plan = build_publication_plan(recorded, full_diff=provider.diff(snapshot))
    assert item.id not in plan.body and "COMPATIBILITY_WARNING" not in plan.body
    assert not plan.comments


def test_conditional_source_difference_and_negative_controls(verification_case):
    provider, snapshot = verification_case(before="def limit(x):\n    return x > 3\n",
                                           after="def limit(x):\n    return x >= 3\n")
    obs, view, row = compare(provider, snapshot, "limit", "limit(3)")
    concern, = advisories(obs, view, row)
    assert concern.category == "SOURCE_SUPPORTED_CONCERN"
    assert (concern.previous, concern.current) == ("False", "True")
    assert not advisories(obs, view, {**row, "publication": "promoted"}, row)
    assert not advisories(obs, view, {**row, "final_disposition": "refuted"})
    assert not advisories(obs, view, {**row, "history": [{"stage": "final_verification", "disposition": "supported"}]})
    _, _, same = compare(provider, snapshot, "limit", "limit(4)")
    assert not advisories(obs, view, same)
    _, _, unsupported = compare(provider, snapshot, "limit", "limit(external())")
    assert not advisories(obs, view, unsupported)
    forged = {**row, "conditional_invocation": {**row["conditional_invocation"],
              "bindings": {"base": row["conditional_invocation"]["bindings"]["head"],
                           "head": row["conditional_invocation"]["bindings"]["base"]}}}
    assert not advisories(obs, view, forged)


def test_authentic_methods_require_pinned_receiver_evidence(verification_case):
    provider, snapshot = verification_case(before=source(), after=source(True))
    observations, view, row = compare(provider, snapshot, "Settings.lookup", TRIGGER)
    items = advisories(observations, view, row)
    assert len(items) == 1
    payload = make_result(snapshot, observations, items).to_dict()
    forged = deepcopy(payload)
    forged["advisories"][0]["publication_eligible"] = True
    with pytest.raises(ValueError):
        ReviewResult.from_dict(forged)

    # The method is unchanged but the stored constructor differs from the pinned bytes.
    forged = deepcopy(payload)
    baseline = next(obs for obs in forged["source_observations"] if obs["revision_side"] == "base")
    edited = baseline["text"].replace("self.values = {}", "self.values = dict()")
    assert edited != baseline["text"]
    digest = hashlib.sha256(edited.encode()).hexdigest()
    baseline.update(text=edited, file_sha256=digest, excerpt_sha256=digest)
    baseline["id"] = observation_id(snapshot.id, "base", "app.py", edited, baseline["status"])
    item = forged["advisories"][0]
    item["base"]["observation_id"] = baseline["id"]
    item["id"] = _advisory_id(item["path"], item["symbol"], item["trigger"],
                              SourceCitation.model_validate(item["base"]), SourceCitation.model_validate(item["head"]))
    structurally_valid = ReviewResult.from_dict(forged)
    with pytest.raises(ValueError, match="differs from pinned Git source"):
        authenticate_recorded_sources(structurally_valid)
