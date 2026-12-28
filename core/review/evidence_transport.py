"""Bounded resolution against pinned inputs. References confer no semantic truth."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json

from core.domain.finding_verification import (
    EvidenceContext, EvidenceGap, FactReference, OriginReference, RequirementReference, SourceReference,
)
from core.domain.observations import SourceObservation, observation_id
from core.input.snapshot import InputError, SourceNotFound


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


@dataclass(frozen=True)
class EvidenceResolution:
    observations: tuple[SourceObservation, ...]
    # Serialized immutable values avoid writable aliases to authenticated records.
    packet_json: str
    gaps: tuple[EvidenceGap, ...]

    @property
    def complete(self):
        return not any(gap.required for gap in self.gaps)

    def packet(self):
        return json.loads(self.packet_json)


@dataclass(frozen=True)
class InvestigationAdmission:
    """Permission to investigate, never evidence-completeness or a verdict."""
    admitted: bool
    reason: str
    packet_json: str

    def packet(self):
        return json.loads(self.packet_json)


def operation_capture(view, obs, *, paths, path, symbol, anchor=None):
    """Describe the exact authenticated operation window, separately from closure."""
    if obs.path != path or not view.authenticate(obs, paths):
        return None
    dependencies = ()
    if obs.status == 'absent':
        coverage = 'authenticated_absence'
    elif view.complete_capture(obs, paths):
        coverage = 'complete_file'
    elif obs.scope == 'python_function' and obs.scope_symbol == symbol:
        if anchor is not None and not obs.start_line <= anchor <= obs.end_line:
            return None
        from core.input.excerpts import capture_excerpt

        try:
            raw = view.provider.read(view.snapshot, path, obs.revision_side).content.decode('utf-8')
            canonical = capture_excerpt(raw, path, symbol=symbol, anchor=obs.start_line,
                max_lines=max(1, len(obs.text.splitlines())), max_chars=max(1, len(obs.text)))
        except (InputError, UnicodeError, ValueError, RecursionError):
            return None
        if (not canonical.complete or canonical.scope != 'python_function'
                or canonical.symbol != symbol or canonical.start_line != obs.start_line
                or canonical.text != obs.text):
            return None
        dependencies = canonical.unresolved_dependencies
        coverage = 'complete_function'
    else:
        return None
    return {'side': obs.revision_side, 'revision_sha': obs.revision_sha,
            'observation_id': obs.id, 'start_line': obs.start_line, 'end_line': obs.end_line,
            'coverage': coverage, 'capture_status': obs.status, 'dependencies': list(dependencies),
            'dependency_completeness': 'unresolved' if dependencies else 'not_established'}


def admit_investigation(context, resolved, view, *, paths, path, symbol, max_chars=16000,
                        prefer_operation=False):
    """Authenticate complete operation text independently of dependency closure.

    Only complete files or canonical whole Python function captures qualify.
    Cropped statement windows remain insufficient in this first supported domain.
    Strict resolution and its gaps are unchanged for every verification consumer.
    """
    packet = {'admitted': False, 'snapshot_id': view.snapshot.id, 'path': path,
              'symbol': symbol, 'source_authenticity': 'unestablished', 'operations': [],
              'strict_verification_complete': resolved.complete,
              'behavioral_authority': 'unestablished',
              'semantic_entailment': 'not_established',
              'unresolved_proof_obligations': [g.model_dump(mode='json') for g in resolved.gaps]}

    def finish(admitted, reason):
        packet.update(admitted=admitted, reason=reason)
        encoded = json.dumps(packet, ensure_ascii=False)
        if len(encoded) > max_chars:
            return InvestigationAdmission(False, 'investigation evidence budget exceeded',
                json.dumps({'admitted': False, 'snapshot_id': view.snapshot.id,
                            'reason': 'investigation evidence budget exceeded',
                            'omitted_packet_sha256': hashlib.sha256(encoded.encode()).hexdigest()}))
        return InvestigationAdmission(admitted, reason, encoded)

    try:
        # model_copy and checkpoint objects must pass nested identity validators too.
        context = EvidenceContext.model_validate(context.model_dump(mode='json'))
    except (ValueError, TypeError, AttributeError):
        return finish(False, 'invalid investigation evidence identity')
    if context.snapshot_id != view.snapshot.id or path not in paths or path not in context.required_paths:
        return finish(False, 'foreign or unavailable investigation operation')
    for ref in context.sources:
        obs = view.observations.get(ref.observation_id)
        if obs is None or not view.authenticate(obs, paths):
            packet['source_authenticity'] = 'invalid'
            return finish(False, 'invalid investigation source reference')
    # Only coverage gaps may be explored. Forged authority/facts/origins,
    # omitted applicable criteria and packet overflow never become soft gaps.
    coverage_gaps = {'required source path unavailable or incomplete', 'incomplete source scope'}
    if any(g.required and g.cause not in coverage_gaps for g in resolved.gaps):
        return finish(False, 'required investigation evidence unavailable')
    for side in ('base', 'head'):
        covered = None
        ordered = sorted(resolved.observations, key=lambda obs: obs.scope != 'python_function') if prefer_operation else resolved.observations
        for obs in ordered:
            if obs.revision_side != side:
                continue
            covered = operation_capture(view, obs, paths=paths, path=path, symbol=symbol)
            if covered is not None:
                break
        if covered is None:
            return finish(False, 'complete authenticated operation unavailable on ' + side)
        packet['operations'].append(covered)
    packet['source_authenticity'] = 'authenticated'
    packet['behavioral_authority'] = ('authenticated_requirement_text' if resolved.packet().get('original_requirements')
                                     else 'not_provided')
    return finish(True, 'bounded investigation only; verification obligations retained')


class EvidenceView:
    """Ephemeral view over existing canonical records and explicitly loaded intent."""
    def __init__(self, provider, snapshot, *, intent=None, observations=()):
        self.provider, self.snapshot, self.intent = provider, snapshot, intent
        self.observations = {}
        self._authenticated_sources = {}
        self.origins = set()
        self.register(observations)

    def register(self, observations):
        for raw in observations:
            item = SourceObservation.model_validate(raw)
            prior = self.observations.get(item.id)
            if prior is not None and prior != item:
                raise ValueError('conflicting observation identity')
            self.observations[item.id] = item

    def restore_record(self, record, *, bundle_id, paths):
        """Cold reconstruction uses persisted producer records, never their verdict as fact."""
        if not isinstance(record, dict) or not isinstance(record.get('hypotheses', []), list) or not isinstance(record.get('stage_status', {}), dict):
            raise ValueError('malformed checkpoint producer record')
        if any(not isinstance(h, dict) or not all(key in h for key in ('id','file','evidence_context')) for h in record.get('hypotheses', ())):
            raise ValueError('malformed checkpoint hypothesis')
        observations = tuple(SourceObservation.model_validate(o) for o in record.get('source_observations', ()))
        if any(not self.authenticate(o, paths) for o in observations):
            raise ValueError('checkpoint source evidence failed reauthentication')
        producer_kind = 'contrast' if record.get('stage_status', {}).get('discovery') == 'PURE_CONTRACT_INTERPRETATION' else 'hypothesis'
        origins = tuple(OriginReference(snapshot_id=self.snapshot.id, bundle_id=bundle_id,
            origin_id=h['id'], kind=producer_kind) for h in record.get('hypotheses', ()))
        self.register(observations)
        self.origins.update(origins)
        self.origins.update(OriginReference.model_validate(o) for o in record.get('candidate_origins', ()))
        for h in record.get('hypotheses', ()):
            context = EvidenceContext.model_validate(h['evidence_context'])
            if not resolve_evidence_context(context, self, paths=paths, candidate_path=h['file']).complete:
                raise ValueError('checkpoint hypothesis evidence unavailable')

    def authenticate(self, obs, paths):
        # Immutable Git identity permits reuse only within this exact view/provider.
        # Never cache failures or trust registration alone. All observation fields
        # participate, so altered ranges/hashes/revisions cannot reuse admission.
        try:
            SourceObservation.model_validate(obs.model_dump(mode='json',warnings=False))
        except (ValueError,TypeError,AttributeError):return False
        if obs.path not in paths:return False
        key=self._source_key(obs)
        if key in self._authenticated_sources:return True
        valid=self._authenticate_source(obs,paths)
        if valid:self._authenticated_sources.setdefault(key,False)
        else:self._authenticated_sources.pop(key,None)
        return valid

    def _source_key(self,obs):
        return (id(self.provider),self.snapshot.model_dump_json(),digest(obs.model_dump(mode='json',warnings=False)))

    def complete_capture(self,obs,paths):
        """Reuse a verified full-file window without changing its evidence role."""
        return self.authenticate(obs,paths) and self._authenticated_sources.get(self._source_key(obs),False)

    def _authenticate_source(self, obs, paths):
        snap = self.snapshot
        if obs.snapshot_id != snap.id or obs.path not in paths or obs.revision_sha != snap.revision(obs.revision_side):
            return False
        if obs.id != observation_id(snap.id, obs.revision_side, obs.path, obs.text, obs.status,
                                    start_line=obs.start_line, scope=obs.scope, symbol=obs.scope_symbol):
            return False
        try:
            source = self.provider.read(snap, obs.path, obs.revision_side)
            text = source.content.decode('utf-8')
        except SourceNotFound:
            return obs.status == 'absent'
        except (InputError, UnicodeError):
            return False
        if obs.status not in {'success', 'truncated'} or source.content_sha256 != obs.file_sha256:
            return False
        lines = text.splitlines()
        if not (1 <= obs.start_line <= obs.end_line + 1 <= len(lines) + 1):
            return False
        if '\n'.join(lines[obs.start_line-1:obs.end_line]) != obs.text:
            return False
        if obs.start_line==1 and obs.end_line==len(lines):
            self._authenticated_sources[self._source_key(obs)]=True
        if obs.scope == 'file' and obs.status == 'success':
            return obs.start_line == 1 and obs.end_line == len(lines)
        if obs.scope == 'python_function' and obs.status == 'success':
            from core.input.excerpts import capture_excerpt
            expected = capture_excerpt(text, obs.path, symbol=obs.scope_symbol, anchor=obs.start_line,
                                       max_lines=max(1,len(obs.text.splitlines())), max_chars=max(1,len(obs.text)))
            return (expected.complete and not expected.unresolved_dependencies and
                    expected.text == obs.text and expected.start_line == obs.start_line)
        return obs.status == 'truncated'

    def context(self, paths, *, bundle_id, origin_id, kind='hypothesis', observations=(), facts=(), requirement_paths=None):
        snap = self.snapshot
        requirements = ()
        if self.intent is not None:
            requirements = tuple(RequirementReference(snapshot_id=snap.id, requirement_id=item.id,
                source_id=self.intent.source.id, source_hash=self.intent.source.content_hash)
                for item in self.intent.items if set(item.paths).intersection(requirement_paths or paths))
        fact_refs = []
        for group in facts:
            if group.get('snapshot_id') != snap.id or group.get('path') not in paths:
                continue
            for fact in group.get('examples', ()):
                fact_refs.append(FactReference(snapshot_id=snap.id, path=group['path'],
                    base_sha256=group['base_sha256'], head_sha256=group['head_sha256'],
                    fact_id=fact['id'], fact_sha256=digest(fact)))
        origin = OriginReference(snapshot_id=snap.id, bundle_id=bundle_id, origin_id=origin_id, kind=kind)
        self.origins.add(origin)
        return EvidenceContext(snapshot_id=snap.id, required_paths=tuple(dict.fromkeys(paths)), requirements=requirements,
            sources=tuple(dict.fromkeys(SourceReference.from_observation(o) for o in observations)),
            facts=tuple(dict.fromkeys(fact_refs)), origins=(origin,))


def authenticate_fact_reference(ref, observations):
    """Replay from complete canonical file captures for persistence consumers."""
    from core.intelligence.behavior import compare_pure
    pair = {}
    for side, expected in (('base',ref.base_sha256),('head',ref.head_sha256)):
        obs = next((o for o in observations if o.snapshot_id == ref.snapshot_id and o.path == ref.path and
            o.revision_side == side and o.file_sha256 == expected and o.scope == 'file' and o.status == 'success'),None)
        if obs is None:
            return False
        pair[side] = obs.text
    for fact in compare_pure(pair['base'],pair['head'],max_facts=2):
        fact['id'] = 'BX-' + hashlib.sha256(json.dumps(fact,sort_keys=True).encode()).hexdigest()[:16]
        if fact['id'] == ref.fact_id and digest(fact) == ref.fact_sha256:
            return True
    return False


def merge_contexts(*contexts):
    contexts = tuple(c for c in contexts if c is not None)
    if not contexts:
        return None
    if len({c.snapshot_id for c in contexts}) != 1:
        raise ValueError('cannot merge foreign evidence contexts')
    return EvidenceContext(snapshot_id=contexts[0].snapshot_id, **{
        name: tuple(dict.fromkeys(ref for c in contexts for ref in getattr(c, name)))
        for name in ('required_paths', 'requirements', 'sources', 'facts', 'origins')})


def resolve_evidence_context(context, view, *, paths, max_chars=16000, candidate_path=None):
    """No search or inference. Recompute facts using the existing bounded evaluator."""
    gaps, observations, requirements, facts = [], [], [], []
    packet = {'original_requirements': requirements, 'source_observation_refs': [],
              'bounded_calculations': facts, 'origins': [], 'gaps': []}
    def gap(status, cause, reference='', required=True):
        gaps.append(EvidenceGap(status=status, cause=cause, reference=reference, required=required))
    if context is not None:
        try:
            context = EvidenceContext.model_validate(context)
        except ValueError:
            context = None
            gap('unavailable', 'malformed evidence context')
    if context is None:
        gap('unavailable', 'missing evidence context')
    elif context.snapshot_id != view.snapshot.id:
        gap('unavailable', 'foreign snapshot')
    else:
        packet['snapshot_id'] = context.snapshot_id
        from core.intelligence.behavior import analyze_behavior_context
        packet['calculation_status'] = analyze_behavior_context(view.provider,view.snapshot,tuple(p for p in context.required_paths if p in paths))
        packet['origins'] = [dict(o.model_dump(mode='json'), role='allegation_origin') for o in context.origins if o in view.origins]
        if not context.origins or any(o not in view.origins for o in context.origins):
            gap('unavailable', 'unknown producer origin')
        applicable = tuple(i for i in view.intent.items if set(i.paths).intersection((candidate_path,) if candidate_path else paths)) if view.intent else ()
        selected = {r.requirement_id for r in context.requirements}
        for item in applicable:
            if item.id not in selected:
                gap('incomplete', 'applicable original requirement omitted', item.id)
        for path in context.required_paths:
            if path not in paths:
                gap('unavailable', 'required source outside allowed context', path)
                continue
            for side in ('base', 'head'):
                matches = [o for o in view.observations.values() if o.path == path and o.revision_side == side and view.authenticate(o, paths)]
                if not any(o.status in {'success', 'absent'} for o in matches):
                    gap('incomplete', 'required source path unavailable or incomplete', side + ':' + path)
                for obs in matches:
                    if obs not in observations:
                        observations.append(obs)
                        packet['source_observation_refs'].append({'id':obs.id, 'role':'independently_captured', 'side':side, 'path':path, 'scope':obs.scope})
        if not context.requirements and not applicable:
            gap('not_provided', 'no original requirement selected', required=False)
        for ref in context.requirements:
            intent = view.intent
            item = next((i for i in intent.items if i.id == ref.requirement_id), None) if intent else None
            source = intent.source if intent else None
            if (item is None or source.id != ref.source_id or source.content_hash != ref.source_hash or
                source.authority_level != 'authoritative' or item.id not in source.trusted_for or
                not set(item.paths).intersection((candidate_path,) if candidate_path else paths)):
                gap('unavailable', 'requirement authority or applicability mismatch', ref.requirement_id)
                continue
            requirements.append({'requirement': item.model_dump(mode='json'),
                'source_id': source.id, 'source_hash': source.content_hash, 'authority': source.authority_level})
        for ref in context.sources:
            obs = view.observations.get(ref.observation_id)
            if obs is None or not view.authenticate(obs, paths):
                gap('unavailable', 'missing or unauthenticated source', ref.observation_id, ref.required)
            else:
                observations.append(obs)
                packet['source_observation_refs'].append({'id': obs.id, 'role': 'cited_by_proposal',
                    'side': obs.revision_side, 'path': obs.path, 'scope': obs.scope})
                if obs.status in {'truncated', 'error'}:
                    gap('incomplete', 'incomplete source scope', obs.id, ref.required)
        for ref in context.facts:
            if ref.path not in paths:
                gap('unavailable', 'fact path outside allowed context', ref.fact_id)
                continue
            from core.intelligence.behavior import build_behavior_context
            groups = build_behavior_context(view.provider, view.snapshot, [ref.path])
            match = next((f for g in groups if g['base_sha256'] == ref.base_sha256 and
                g['head_sha256'] == ref.head_sha256 for f in g['examples']
                if f['id'] == ref.fact_id and digest(f) == ref.fact_sha256), None)
            if match is None or not authenticate_fact_reference(ref, tuple(view.observations.values())):
                gap('unsupported', 'bounded fact unavailable, incomplete input captures or identity mismatch', ref.fact_id)
            else:
                facts.append({'reference': ref.model_dump(mode='json'),
                    'limitations': ['Sampled bounded AST calculation; no expected-side authority or defect verdict.']})
    packet['gaps'] = [g.model_dump(mode='json') for g in gaps]
    encoded = json.dumps(packet, ensure_ascii=False)
    if len(encoded) > max_chars:
        omitted_import_leads = 0
        for status in packet.get('calculation_status', ()):
            omitted_import_leads += len(status.pop('import_leads', ()))
            status.pop('import_leads_limit', None)
        if omitted_import_leads:
            from core.review.diagnostics import emit
            emit('context.import_navigation', status='omitted', reason='evidence_packet_budget',
                 count=omitted_import_leads)
            encoded = json.dumps(packet, ensure_ascii=False)
    if len(encoded) > max_chars:
        gap('incomplete', 'evidence context budget exceeded')
        # Atomic criteria and opposing evidence are never partially retained as complete.
        packet = {'snapshot_id': view.snapshot.id, 'gaps': [g.model_dump(mode='json') for g in gaps],
                  'omitted_packet_sha256': hashlib.sha256(encoded.encode()).hexdigest()}
        encoded = json.dumps(packet, ensure_ascii=False)
        observations = []
    return EvidenceResolution(tuple({o.id:o for o in observations}.values()), encoded, tuple(gaps))


def authenticate_recorded_sources(result, *, snapshot=None, provider=None, verification_ids=None):
    """Reauthenticate stored source against pinned Git, without executing targets.

    Structural record replay proves neither source origin nor remote PR identity.
    Publication separately validates acquisition and live publication SHA.
    """
    from core.input.snapshot import ReviewSnapshot, GitSnapshotProvider
    raw=result.provenance.get('input_snapshot') or result.provenance.get('verification_snapshot')
    snapshot=snapshot or (ReviewSnapshot.model_validate(raw) if isinstance(raw,dict) else None)
    if snapshot is None:raise ValueError('stored source snapshot unavailable; revalidation required')
    if (snapshot.head_sha!=result.target.head_sha or snapshot.revision('base')!=(result.target.comparison_base_sha or result.target.base_sha)):
        raise ValueError('stored source revision differs from reviewed target')
    provider=provider or GitSnapshotProvider(snapshot.repository_identity)
    view=EvidenceView(provider,snapshot)
    catalog={o.id:o for o in result.source_observations}
    for record in result.finding_verifications:
        if verification_ids is not None and record.id not in verification_ids:continue
        if verification_ids is None and (record.status!='completed' or record.verdict=='unresolved'):continue
        for ref in record.observation_refs:
            obs=catalog.get(ref)
            if obs is None or not view.authenticate(obs,(obs.path,)):
                raise ValueError('published or reported observation differs from pinned Git source')
    if verification_ids is None:
        for advisory in result.advisories:
            advisory.validate_pinned_sources(catalog, view)
