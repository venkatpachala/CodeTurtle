"""Developer summaries disclose incomplete work without publishing model claims."""
from core.output.publication import render_review_report
from core.runtime.models import ReviewHealth
from tests.test_production_contract import result


def partial(*reasons):
    return result(findings=[], health=ReviewHealth(status="partial"),
                  unresolved=[dict(file="app.py", stage=stage, reason=reason)
                              for stage, reason in enumerate(reasons)])


def test_prompt_exhaustion_summary_snapshot():
    review = partial("review_prompt_limit", "review_prompt_limit", "source_clipped",
                     "required_context_clipped", "no_bounded_downstream_consumer")
    text = render_review_report(review)
    assert text.split("## Unresolved investigations\n\n")[1].split("\n\nNo substantiated")[0] == (
        "Unresolved obligations in `app.py`. These checks did not establish a defect.\n\n"
        "- The next request exceeded the review's prompt allowance.\n\n"
        "- Some required source was incomplete. Check the enclosing guards and return or error paths.\n\n"
        "- The review could not trace a value to its use. Compare the receiving operation on BASE and HEAD with the same input."
    )
    assert len(review.unresolved) == 5
    assert "NEEDS_REVIEW" in text


def test_unresolved_source_is_scoped_and_no_model_claim_leaks():
    review = partial("untrusted warning")
    evidence = dict(observation_refs=["OBS-fixture"], side="head", authenticity="authenticated")
    investigation = dict(reason="untrusted warning", disposition="deferred", evidence=[evidence],
                         snapshot_id="c" * 64, original_claim="A major regression!")
    review.agent_runs = [dict(proof_runs=[dict(investigation=investigation)])]
    text = render_review_report(review)
    assert "Captured source for unresolved work — HEAD `app.py:1-1`" in text
    assert text.count("UNRESOLVED_HYPOTHESIS") == 1
    assert "untrusted warning" not in text and "A major regression!" not in text
    assert "## Findings" not in text
    for key, wrong in [("side", "base"), ("observation_refs", ["unknown"])]:
        investigation["evidence"] = [{**evidence, key: wrong}]
        assert "Captured source" not in render_review_report(review)
    investigation.update(evidence=[evidence], snapshot_id="d" * 64)
    assert "Captured source" not in render_review_report(review)


def test_diagnostics_cannot_introduce_markdown_or_hide_the_stop():
    review = partial(*["unrecognized"] * 12, "review_prompt_limit")
    review.unresolved[0]["file"] = "file.py`\n## Verified"
    text = render_review_report(review)
    assert "## Verified" not in text
    assert "prompt allowance" in text
    assert "unrecognized" not in text


def test_single_side_finding_keeps_claim_and_attribution_distinct():
    text = render_review_report(result())
    assert "**Reported call path** — `load_limit`" in text
    assert "**Expected** 20 · **Observed** 10" in text
    assert "**BASE return**" not in text
    assert "**Attribution** — UNKNOWN" in text


def test_partial_sources_from_unrelated_investigations_are_never_paired():
    review = partial("semantic_interpretation_required")
    head, = review.source_observations
    base = head.model_copy(update=dict(id="OBS-other", revision_side="base",
                                      revision_sha="b" * 40, status="truncated", scope="window"))
    review.source_observations.append(base)
    review.agent_runs = [dict(proof_runs=[
        dict(investigation=dict(snapshot_id=obs.snapshot_id, disposition="unresolved",
                                evidence=[dict(authenticity="authenticated", side=obs.revision_side,
                                               observation_refs=[obs.id])]))
        for obs in (head, base)
    ])]
    rows = [line for line in render_review_report(review).splitlines() if line.startswith("Captured source")]
    assert rows == [
        "Captured source for unresolved work — HEAD `app.py:1-1`",
        "Captured source for unresolved work — BASE `app.py:1-1` (partial)",
    ]


def test_source_omission_is_distinct_from_mandatory_overflow():
    review = partial('unresolved')
    review.agent_runs = [dict(proof_runs=[dict(investigation=dict(disposition='unresolved',
        iteration=dict(termination='requested_source_omitted')))])]
    assert 'A requested answer was left out' in render_review_report(review)
    review.agent_runs = [dict(context_packing=[dict(omissions=[dict(reason='mandatory_packet_overflow')])])]
    assert 'complete required evidence exceeded' in render_review_report(review)


def test_model_text_cannot_impersonate_resource_denial():
    review = partial('review_prompt_limit', 'review_call_limit')
    review.unresolved[0].update(stage='contract_assessment')
    review.unresolved[1].update(stage='required_context', operation='contract_evidence')
    text = render_review_report(review)
    assert 'prompt allowance' not in text and 'resource limit' not in text
