"""Explicit offline input migration for synthetic publication fixtures, not model output."""
from dataclasses import replace
import hashlib
import json

from core.input.preparation import prepare_pr_snapshot
from core.domain.finding_verification import EvidenceContext, OriginReference, SourceReference, VerificationAttempt
from core.domain.observations import observation_id
from core.review.checkpoints import capture_reviewer_identity, reviewer_provenance
from tests.test_input_snapshot import git


def bind_remote_fixture(review, root):
    root.mkdir(exist_ok=True)
    git(root, 'init')
    git(root, 'config', 'user.name', 'Offline publication fixture')
    git(root, 'config', 'user.email', 'fixture@example.invalid')
    path = root / 'app.py'
    path.write_text('limit = settings.limit\n')
    git(root, 'add', 'app.py'); git(root, 'commit', '-m', 'base')
    base = git(root, 'rev-parse', 'HEAD')
    path.write_text('limit = 10\n')
    git(root, 'commit', '-am', 'head')
    head = git(root, 'rev-parse', 'HEAD')
    remote = {'entries': [{'path': 'app.py', 'previous_path': 'app.py', 'status': 'modified'}],
              'expected_count': 1, 'status': 'complete', 'reasons': []}
    provider, snapshot, report = prepare_pr_snapshot(root, base, head, '', remote_inventory=remote,
        remote_target={'repo': review.target.repo, 'number': review.target.number, 'base_sha': base, 'head_sha': head})
    diff = provider.diff(snapshot)
    report['remote_target'] = {'repo': review.target.repo, 'number': review.target.number,
                               'base_sha': base, 'head_sha': head}
    observations, refs = [], {}
    for old in review.source_observations:
        new = old.model_copy(update={'snapshot_id': snapshot.id,
            'revision_sha': snapshot.revision(old.revision_side),
            'file_sha256': provider.read(snapshot, old.path, old.revision_side).content_sha256,
            'id': observation_id(snapshot.id, old.revision_side, old.path, old.text, old.status,
                                 start_line=old.start_line, scope=old.scope, symbol=old.scope_symbol)})
        observations.append(new); refs[old.id] = new
    records = []
    for old in review.finding_verifications:
        decision = old.decision.model_copy(update={
            field: tuple(c.model_copy(update={'observation_id': refs[c.observation_id].id}) for c in getattr(old.decision, field))
            for field in ('supporting_citations', 'counter_citations')})
        attempts = tuple(VerificationAttempt.capture('scripted fixture', json.dumps(decision.model_dump(mode='json')),
                         a.attempt, a.stage, a.assessment) for a in old.attempts)
        context = EvidenceContext(snapshot_id=snapshot.id,
            sources=tuple(SourceReference.from_observation(refs[r]) for r in old.observation_refs),
            origins=tuple(OriginReference(**{**o.model_dump(), 'snapshot_id': snapshot.id}) for o in old.evidence_context.origins))
        records.append(old.model_copy(update={'snapshot_id': snapshot.id, 'decision': decision, 'attempts': attempts,
            'observation_refs': tuple(refs[r].id for r in old.observation_refs), 'evidence_context': context}))
    identity = capture_reviewer_identity()
    migrated = replace(review, target=review.target.model_copy(update={'base_sha': base, 'head_sha': head,
        'comparison_base_sha': snapshot.comparison_base_sha or '', 'diff_sha256': hashlib.sha256(diff.encode()).hexdigest()}),
        provenance={**review.provenance, 'input_snapshot': snapshot.model_dump(), 'snapshot_id': snapshot.id,
            'source_preparation': report, 'reviewer_identity': reviewer_provenance(identity, identity)},
        source_observations=observations, finding_verifications=records)
    return migrated, diff
