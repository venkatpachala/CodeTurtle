"""Request-bound source selections; IDs authenticate bytes, never entailment.

Canonical decisions still contain SourceCitation. The wire DTO is private and
reconstructible from the claim, immutable observations and attempt number.
"""
from __future__ import annotations

import json
from pathlib import PurePosixPath
from typing import Literal

from pydantic import Field, create_model

from core.domain.finding_verification import FindingDecision
from core.domain.observations import SourceCitation, SourceObservation, observation_id
from core.domain.review_contracts import DomainRecord, NonBlank
from core.input.excerpts import operation_ranges
from core.review.evidence_transport import digest

LEGACY_PROTOCOL = 'finding-source-v7-bound-selections'
PROTOCOL = 'finding-source-v8-owned-identity'


class CitationSelection(DomainRecord):
    citation_id: NonBlank
    relevance: str = Field(min_length=1, max_length=500)


class CitationDecision(DomainRecord):
    catalog_id: NonBlank
    verdict: Literal['supported', 'refuted', 'unresolved']
    checked_trigger: NonBlank
    rationale: NonBlank
    path_analysis: NonBlank
    supporting_refs: tuple[CitationSelection, ...] = Field(max_length=8)
    counter_refs: tuple[CitationSelection, ...] = Field(max_length=8)
    missing_evidence: tuple[NonBlank, ...] = Field(max_length=12)
    refutation_basis: Literal['none', 'head_guard', 'unreachable_trigger', 'equivalent_behavior', 'preexisting_failure'] = 'none'


class LegacyCitationSelection(CitationSelection):
    side: Literal['base','head']


class LegacyCitationDecision(CitationDecision):
    supporting_refs: tuple[LegacyCitationSelection,...] = Field(max_length=8)
    counter_refs: tuple[LegacyCitationSelection,...] = Field(max_length=8)


def build_catalog(claim, observations, snapshot_id, attempt, *, request_context=None, hints=(), protocol=PROTOCOL):
    if attempt not in (1, 2):
        raise ValueError('unsupported citation attempt')
    observations = tuple(observations)
    if len({o.id for o in observations}) != len(observations):
        raise ValueError('ambiguous source observation identities')
    entries = []
    for obs in sorted(observations, key=lambda o: (o.path != claim.file, o.revision_side != 'head', o.path, o.id)):
        obs = SourceObservation.model_validate(obs.model_dump())
        if obs.snapshot_id != snapshot_id:
            raise ValueError('foreign catalog snapshot')
        path = PurePosixPath(obs.path)
        if path.is_absolute() or '..' in path.parts or str(path) != obs.path or '\\' in obs.path:
            raise ValueError('noncanonical catalog path')
        if obs.id != observation_id(obs.snapshot_id, obs.revision_side, obs.path, obs.text, obs.status,
                start_line=obs.start_line, scope=obs.scope, symbol=obs.scope_symbol):
            raise ValueError('forged source observation identity')
        if obs.status != 'success':
            continue
        ranges = operation_ranges(obs.text, start_line=obs.start_line) if obs.path.endswith('.py') else (
            (n, n) for n in range(obs.start_line, obs.end_line + 1))
        from core.verification.reachability import function_at
        function = function_at(obs.text, claim.symbol) if obs.path == claim.file and obs.path.endswith('.py') else None
        if obs.path == claim.file and obs.path.endswith('.py') and claim.symbol and function is None:
            # Missing/ambiguous owners are not permission to expose the module.
            continue
        if function is not None:
            bounds = (function.lineno + obs.start_line - 1, function.end_lineno + obs.start_line - 1)
            ranges = [r for r in ranges if bounds[0] <= r[0] <= r[1] <= bounds[1]]
        ranges = sorted(ranges, key=lambda r: (r[1]-r[0], r[0]))
        lines = obs.text.splitlines()
        for first, last in ranges[:16]:
            text = '\n'.join(lines[first-obs.start_line:last-obs.start_line+1])
            if not text.strip() or len(text) > 8000:
                continue
            identity = {'snapshot_id': snapshot_id, 'revision_sha': obs.revision_sha, 'side': obs.revision_side,
                        'path': obs.path, 'observation_id': obs.id, 'file_sha256': obs.file_sha256,
                        'excerpt_sha256': obs.excerpt_sha256, 'start_line': first, 'end_line': last}
            entries.append(identity | {'citation_id': 'CS-' + digest(identity), 'text': text})
            if len(entries) == 32:
                break
        if len(entries) == 32:
            break
    context = request_context.model_dump(mode='json') if request_context is not None else None
    request_scope = digest({'evidence_context': context, 'hints': tuple(hints)})
    identity = {'protocol': protocol, 'request_scope': request_scope, 'candidate_fingerprint': claim.fingerprint,
                'snapshot_id': snapshot_id, 'attempt': attempt, 'entries': entries}
    return identity | {'catalog_id': 'CAT-' + digest(identity)}


def selection_schema(prompt):
    """Constrain native SDK output to this request's literal catalog members."""
    package = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
    catalog = package['citation_catalog']
    ids = tuple(e['citation_id'] for e in catalog['entries'])
    if not ids:
        return CitationDecision
    ref = create_model('AvailableCitation', __base__=CitationSelection, citation_id=(Literal[ids], ...))
    return create_model('AvailableCitationDecision', __base__=CitationDecision,
        catalog_id=(Literal[catalog['catalog_id']], ...),
        supporting_refs=(tuple[ref, ...], Field(max_length=8)), counter_refs=(tuple[ref, ...], Field(max_length=8)))


def materialize(document, claim, observations, snapshot_id, attempt, authenticate=None, *, request_context=None, hints=(), protocol=PROTOCOL):
    """Resolve only explicit selections; no free-quote search or side repair."""
    if protocol not in (PROTOCOL,LEGACY_PROTOCOL):raise ValueError('unsupported citation protocol')
    answer = (LegacyCitationDecision if protocol==LEGACY_PROTOCOL else CitationDecision).model_validate(document)
    catalog = build_catalog(claim, observations, snapshot_id, attempt, request_context=request_context, hints=hints, protocol=protocol)
    if answer.catalog_id != catalog['catalog_id']:
        raise ValueError('wrong or stale citation catalog')
    entries = {e['citation_id']: e for e in catalog['entries']}
    observed = {o.id: o for o in observations}
    def resolve(ref):
        entry = entries.get(ref.citation_id)
        if entry is None or (protocol==LEGACY_PROTOCOL and entry['side'] != ref.side):
            raise ValueError('unknown or wrong-side citation selection')
        obs = observed[entry['observation_id']]
        if authenticate is not None and not authenticate(obs):
            raise ValueError('selected source failed reauthentication')
        citation = SourceCitation(observation_id=obs.id, start_line=entry['start_line'],
                                  end_line=entry['end_line'], quote=entry['text'])
        citation.validate_against(observed)
        return citation
    raw = answer.model_dump(exclude={'catalog_id', 'supporting_refs', 'counter_refs'})
    raw['supporting_citations'] = tuple(resolve(r) for r in answer.supporting_refs)
    raw['counter_citations'] = tuple(resolve(r) for r in answer.counter_refs)
    return FindingDecision.model_validate(raw)
