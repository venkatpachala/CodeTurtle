"""Directional Graphify contextual leads, authenticated source, and shared fallback budgets."""
from __future__ import annotations

import ast
from collections import Counter, defaultdict
import copy
from dataclasses import dataclass, field
import hashlib
import json
import re
import time
from threading import RLock, get_ident
from contextlib import contextmanager
from functools import wraps
from core.review.budget import synchronized

from core.input.impact import SnapshotImpactIndex
from .graph_diagnostics import diagnostic, failure_code, note
from core.input.snapshot import InputError
from core.repository_knowledge.graph_artifacts import GraphUnavailable, relative_path, check_deadline, inventory_paths

LIMITATIONS = (
    'Graphify relationships are contextual leads, not runtime or semantic proof.',
    'Missing edges never establish dependency absence, test irrelevance or refutation.',
    'Repeated call sites, aliased test callers and dynamic Python can be omitted.',
)
_DIRECTIONAL_RELATIONS = {'calls', 'imports', 'imports_from'}
_DEFINITION_RELATIONS = {'contains', 'method', 'defines'}
_QUARANTINE_REASONS = {'invalid_record', 'foreign_source', 'unanchored_source',
                       'unanchored_location', 'missing_identity', 'quarantined_or_unknown_endpoint'}


@dataclass(frozen=True)
class LeadResult:
    status: str
    reason: str = ''
    artifact_id: str = ''
    leads_json: str = '[]'
    limitations: tuple[str, ...] = LIMITATIONS
    artifact_ids: tuple[str, ...] = ()
    provider_outcomes: tuple[dict, ...] = ()
    truncated: bool = False

    @property
    def leads(self):
        return json.loads(self.leads_json)


def location(value):
    match = re.fullmatch(r'L([1-9][0-9]*)', str(value or ''))
    return int(match[1]) if match else None


def definitions(body):
    """Only identify source scopes. Do not resolve a single call/import target."""
    from core.intelligence.python_symbols import definitions_by_name
    runtime, _ = definitions_by_name(ast.parse(body))
    return [(name,node.lineno,node.end_lineno) for name,nodes in runtime.items() for node in nodes]


def initializer_owner(tree, symbol):
    """Only bridge an unambiguous, directly declared initializer to its class."""
    if not symbol.endswith('.__init__'):
        return None
    from core.intelligence.python_symbols import definitions_by_name
    runtime, _ = definitions_by_name(tree)
    name = symbol.rsplit('.', 1)[0]
    classes, methods = runtime.get(name, []), runtime.get(symbol, [])
    if (len(classes) == len(methods) == 1 and isinstance(classes[0], ast.ClassDef)
            and isinstance(methods[0], ast.FunctionDef) and methods[0] in classes[0].body):
        return name
    return None


def relationship_anchors_source(edge, relation, path, first, last):
    if relation == 'callees':
        return (edge.get('target_path') == path and edge.get('target_first') == first
                and edge.get('target_last') == last)
    return edge.get('path') == path and first <= edge.get('line', 0) <= last


def _directional_edge_issue(edge, nodes, conflicts):
    """Check an exact endpoint pair and source position, without resolving dispatch."""
    source, target = edge.get('source'), edge.get('target')
    if source in conflicts or target in conflicts:
        return 'conflicting_endpoint'
    if source not in nodes or target not in nodes:
        return 'unvalidated_endpoint'
    anchor = nodes[source][0]
    line = location(edge.get('source_location'))
    if edge.get('source_file') != anchor['path'] or line is None:
        return 'unanchored_call_site'
    if not anchor['first'] <= line <= anchor['last']:
        return 'outside_source_scope'
    return None


def _initializer_class_seed(path, symbol, sources, nodes, conflicts):
    """Use the actual class node for a uniquely declared initializer's incoming leads."""
    if path not in sources or not symbol.endswith('.__init__'):
        return None
    owner = initializer_owner(ast.parse(sources[path].content.decode('utf-8')), symbol)
    matches = [key for key, members in nodes.items() for member in members
               if member['path'] == path and member['name'] == owner]
    return matches[0] if len(matches) == 1 and matches[0] not in conflicts else None


class SnapshotGraphProvider:
    def __init__(self, store, provider, snapshot):
        self.store, self.provider, self.snapshot = store, provider, snapshot
        self._sides = {}
        self.availability = {}
        self.limitations = LIMITATIONS

    def prepare(self, deadline, *, refresh=False, workers=2, budget=None):
        """Authenticate both immutable sides independently, even on an edge miss."""
        from concurrent.futures import ThreadPoolExecutor
        from contextlib import nullcontext
        from .graph_artifacts import EphemeralGraphStore
        failures = (InputError, OSError, ImportError, ValueError, TypeError, KeyError, RecursionError)

        def prepare_side(side):
            with diagnostic(self.snapshot, side, deadline) as row:
                note(cache_mode='ephemeral' if isinstance(self.store, EphemeralGraphStore) else 'persistent')
                try:
                    with budget.active('graph_extraction') if budget is not None else nullcontext():
                        try:
                            self._index(side, deadline)
                        except failures as error:
                            if not refresh:
                                raise
                            note(initial_error=failure_code(error, row['substage']))
                            check_deadline(deadline)
                            artifact = self.store.build(self.provider, self.snapshot, side, deadline=deadline, reuse=True)
                            self.availability.pop(side, None)
                            self._index(side, deadline, artifact=artifact)
                            self.availability[side]['refreshed'] = True
                        check_deadline(deadline)
                except failures as error:
                    self._sides.pop(side, None)
                    code = failure_code(error, row['substage'])
                    self.availability[side] = dict(status='degraded', reason='artifact_or_source_unavailable',
                                                   category='GraphUnavailable', code=code,
                                                   revision_sha=self.snapshot.revision(side))
                self.availability[side]['diagnostic'] = row

        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(prepare_side, ('base', 'head')))

    def _index(self, side, deadline=None, *, artifact=None):
        check_deadline(deadline)
        if side in self._sides:
            return self._sides[side]
        if self.availability.get(side, {}).get("status") == "degraded":
            raise GraphUnavailable("side_unavailable")
        try:
            if artifact is None:
                artifact = self.store.load(self.provider, self.snapshot, side, deadline=deadline)
        except (GraphUnavailable, InputError, OSError, ImportError, ValueError, RecursionError) as exc:
            self.availability[side] = {"status": "degraded", "reason": "artifact_or_source_unavailable",
                                       "category": type(exc).__name__}
            if isinstance(exc, GraphUnavailable):
                raise
            raise GraphUnavailable("side_unavailable") from exc
        note(substage='index', artifact_id=artifact.id)
        check_deadline(deadline)
        raw = artifact.raw
        sources, nodes, conflicts = {}, defaultdict(list), set()
        bodies = dict(artifact.source_bodies)
        from core.input.snapshot import SourceRead
        sites_by_path = {}
        defs_by_location = {}
        leaf_names = {}
        source_line_counts = {}
        parse_failures = Counter()
        repeated_names = set()
        cbm = artifact.manifest['provider'].get('name') == 'codebase_memory'
        for entry in artifact.manifest['files']:
            check_deadline(deadline)
            source = SourceRead(snapshot_id=self.snapshot.id, revision_sha=self.snapshot.revision(side), side=side,
                                path=entry['path'],content=bodies[entry['path']],content_sha256=entry['sha256'])
            if (source.snapshot_id != self.snapshot.id or source.revision_sha != self.snapshot.revision(side)
                    or source.side != side or hashlib.sha256(source.content).hexdigest() != entry['sha256'] or source.content_sha256 != entry['sha256']):
                raise GraphUnavailable('source_drift')
            sources[entry['path']] = source
            try:
                body = source.content.decode('utf-8')
                source_line_counts[entry['path']] = max(1, len(body.splitlines()))
                source_defs = definitions(body)
            except (SyntaxError, UnicodeError, RecursionError) as error:
                parse_failures[type(error).__name__] += 1
                source_defs = []
            if cbm:
                repeated_names.update((entry['path'], name) for name, count in Counter(d[0] for d in source_defs).items()
                                      if count > 1)
            sites_by_path[entry['path']] = {d[1] for d in source_defs}
            leaf_names[entry['path']] = {d[0].rsplit('.', 1)[-1] for d in source_defs}
            by_line = defaultdict(list)
            for definition in source_defs:
                by_line[definition[1]].append(definition)
            defs_by_location[entry['path']] = by_line
        rejections = Counter()
        quarantine_kinds = Counter()
        for record in raw.get('quarantine', {}).get('records', ()):
            check_deadline(deadline)
            kind = record.get('kind') if isinstance(record, dict) else None
            reason = record.get('reason') if isinstance(record, dict) else None
            kind = kind if isinstance(kind, str) and kind in {'node', 'edge'} else 'record'
            reason = reason if isinstance(reason, str) and reason in _QUARANTINE_REASONS else 'unknown'
            quarantine_kinds[kind] += 1
            rejections[f'quarantined_{kind}:{reason}'] += 1
        for node in raw['nodes']:
            check_deadline(deadline)
            nid = node.get('id')
            if not isinstance(nid, str) or not nid:
                rejections['missing_identity'] += 1
                continue
            try:
                path = relative_path(node.get('source_file'))
            except GraphUnavailable:
                rejections['unanchored_source'] += 1
                continue
            first = location(node.get('source_location'))
            label = node.get('label', '')
            if path not in sources:
                rejections['foreign_source'] += 1
                continue
            if first is None or first > source_line_counts.get(path, 0):
                rejections['unanchored_location'] += 1
                continue
            if not isinstance(label, str):
                rejections['invalid_label'] += 1
                continue
            # Pinned Graphify renders methods as `.method()`. Source path,
            # exact definition line and unique AST scope still establish identity.
            leaf = label.removesuffix('()').removeprefix('.')
            candidates = [d for d in defs_by_location[path][first] if d[0].rsplit('.', 1)[-1] == leaf]
            if len(candidates) == 1:
                name, first, last = candidates[0]
            elif first == 1 and label in {path, path.rsplit('/', 1)[-1]}:
                name, first, last = '<module>', 1, source_line_counts[path]
            else:
                reason = ('ambiguous_definition_anchor' if len(candidates) > 1
                          else 'definition_anchor_mismatch' if leaf in leaf_names[path]
                          else 'unsupported_node_kind')
                rejections[reason] += 1
                continue
            nodes[nid].append({'id': nid, 'path': path, 'name': name, 'first': first, 'last': last})
        invalid = sum(rejections.values())
        duplicate_ids = {nid for nid, members in nodes.items() if len(members) != 1}
        tainted_ids = set(raw.get('ambiguous_node_ids', ()))
        conflicts.update(duplicate_ids | tainted_ids)
        conflicts.update(nid for nid, records in nodes.items()
                         if any((row['path'], row['name']) in repeated_names for row in records))
        # Upstream can collapse two definitions into one node. Definition-site containment
        # still exposes the conflict; never reconstruct or redirect a missing symbol.
        sites = defaultdict(set)
        for edge in raw['edges']:
            check_deadline(deadline)
            if edge.get('relation') not in _DEFINITION_RELATIONS:
                continue
            nid = edge.get('target')
            if not isinstance(nid, str):
                continue
            path, line = edge.get('source_file'), location(edge.get('source_location'))
            if path in sites_by_path and line in sites_by_path[path]:
                sites[nid].add((path, line))
        multiple_definition_sites, mismatched_definition_sites = set(), set()
        for nid, anchors in sites.items():
            if len(anchors) > 1:
                multiple_definition_sites.add(nid)
            elif nid in nodes and any((n['path'], n['first']) not in anchors for n in nodes[nid]):
                mismatched_definition_sites.add(nid)
        conflicts.update(multiple_definition_sites | mismatched_definition_sites)
        edge_rejections = Counter()
        unsupported_relations = 0
        for edge in raw['edges']:
            check_deadline(deadline)
            relation = edge.get('relation')
            if relation not in _DIRECTIONAL_RELATIONS:
                unsupported_relations += relation not in _DEFINITION_RELATIONS
                continue
            issue = _directional_edge_issue(edge, nodes, conflicts)
            if issue:
                edge_rejections[issue] += 1
        result = (artifact, raw, sources, nodes, conflicts, invalid)
        self.availability[side] = {
            "status": "loaded", "artifact_id": artifact.id,
            "revision_sha": self.snapshot.revision(side), "files": len(sources),
            "omissions": len(artifact.manifest["omissions"]), "failed_sources": len(raw.get("failed_sources", [])),
            "inventory_complete": not getattr(self.provider, "context_inventory_limited", False),
            "coverage": "partial_or_unknown",
            "omission_reasons": dict(Counter(o['reason'] for o in artifact.manifest['omissions'])),
            "invalid_entries": invalid, "conflicts": len(conflicts),
            "raw_nodes": len(raw['nodes']) + quarantine_kinds['node'],
            "raw_edges": len(raw['edges']) + quarantine_kinds['edge'],
            "source_definitions": sum(len(at_line) for path in defs_by_location.values() for at_line in path.values()),
            "validated_node_records": sum(map(len, nodes.values())),
            "rejections": dict(sorted(rejections.items())),
            "directional_edge_rejections": dict(sorted(edge_rejections.items())),
            "other_relationship_records": unsupported_relations,
            "source_parse_failures": dict(sorted(parse_failures.items())),
            "conflict_reasons": {
                "duplicate_node_id": len(duplicate_ids), "quarantined_node_id": len(tainted_ids),
                "multiple_definition_anchors": len(multiple_definition_sites),
                "definition_anchor_mismatch": len(mismatched_definition_sites),
            },
        }
        if cbm:
            self.availability[side]["index_coverage"] = raw.get("index_coverage", {})
        check_deadline(deadline)
        self._sides[side] = result
        return result

    def query(self, symbol, *, kind='callers', side='head', path='', preferred_paths=(), deadline=None):
        deadline = deadline if deadline is not None else time.monotonic() + 30
        if not isinstance(symbol, str) or len(symbol) > 512 or not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*|<module>', symbol):
            return LeadResult('unavailable', 'invalid_symbol')
        if kind not in {'node', 'callers', 'callees', 'imports', 'tests'} or side not in {'base', 'head'}:
            return LeadResult('unavailable', 'invalid_query')
        try:
            artifact, raw, sources, nodes, conflicts, invalid = self._index(side, deadline)
            if path:
                relative_path(path)
            matches = [(nid, n) for nid, members in nodes.items() for n in members
                       if (not path or n['path'] == path) and n['name'] == symbol]
            if not path and preferred_paths:
                preferred = [(nid, n) for nid, n in matches if n['path'] in preferred_paths]
                if preferred:
                    matches = preferred
            if len(matches) > 1 or (matches and matches[0][0] in conflicts):
                return LeadResult('ambiguous', 'conflicting_or_ambiguous_identity', artifact.id)
            class_seed = None
            if kind in {'callers', 'tests'}:
                class_seed = _initializer_class_seed(matches[0][1]['path'] if matches else path,
                                                     symbol, sources, nodes, conflicts)
            if not matches and class_seed is None:
                return LeadResult('unavailable', 'symbol_not_indexed', artifact.id)
            rows, rejected = [], invalid
            if kind == 'node':
                nid, node = matches[0]
                rows.append({'path': node['path'], 'line': node['first'], 'symbol': node['name'],
                             'node_id': nid, 'artifact_id': artifact.id, 'resolution': 'source_anchored_lead'})
            else:
                # Graphify anchors ordinary construction at the class, not the
                # initializer. Scan both ids once, retaining the original endpoint.
                seeds = {nid for nid, _ in matches}
                if class_seed is not None:
                    seeds.add(class_seed)
                for edge in raw['edges']:
                    check_deadline(deadline)
                    if edge.get('relation') not in ({'imports', 'imports_from'} if kind == 'imports' else {'calls'}):
                        continue
                    if edge.get('target' if kind in {'callers', 'tests'} else 'source') not in seeds:
                        continue
                    try:
                        src_id, tgt_id = edge['source'], edge['target']
                        issue = _directional_edge_issue(edge, nodes, conflicts)
                        if issue:
                            raise ValueError(issue)
                        src, tgt = nodes[src_id][0], nodes[tgt_id][0]
                        path = relative_path(edge.get('source_file'))
                        line = location(edge.get('source_location'))
                        if kind == 'tests' and not ('tests' in path.split('/') or path.rsplit('/', 1)[-1].startswith('test_')):
                            continue
                        rows.append({'path': path, 'line': line, 'symbol': src['name'],
                            'source_id': src_id, 'target_id': tgt_id, 'source_path': src['path'], 'target_path': tgt['path'],
                            'source_symbol': src['name'], 'target_symbol': tgt['name'],
                            'target_first': tgt['first'], 'target_last': tgt['last'],
                            'relation': edge['relation'], 'confidence': edge.get('confidence', 'UNKNOWN'),
                            'resolution': 'inferred' if edge.get('confidence') == 'INFERRED' else 'source_anchored_lead',
                            'artifact_id': artifact.id, 'provenance': {k: edge[k] for k in ('source_file','source_location','_origin','context') if k in edge}})
                        if not matches:
                            rows[-1]['seed_resolution'] = 'declaring_class_navigation'
                        if len(rows) >= 40:
                            rejected += 1
                            break
                    except (KeyError, TypeError, ValueError):
                        rejected += 1
            omitted = len(artifact.manifest['omissions']) + len(raw.get('failed_sources', []))
            return LeadResult('partial', 'invalid_graph_entries' if rejected else 'graph_source_omissions' if omitted else 'graph_coverage_unknown', artifact.id,
                              json.dumps(rows), self.limitations + ((f'{rejected} invalid entries omitted',) if rejected else ())
                              + ((f'{omitted} source omissions reported',) if omitted else ()))
        except (GraphUnavailable, InputError, OSError, TypeError, ValueError, RecursionError):
            return LeadResult('unavailable', 'artifact_or_source_unavailable')


class CompositeGraphProvider:
    """Query both sealed providers without merging their identity or resolving disagreement."""

    def __init__(self, members, *, selective=False):
        self.members = members
        self.selective = selective
        self._raw_cache = {}

    @property
    def availability(self):
        return {f"{name}/{side}": record for name, member in self.members.items()
                for side, record in member.availability.items()}

    def prepare(self, deadline, *, budget=None, refresh_graphify=False):
        self._raw_cache.clear()
        for name, member in self.members.items():
            member.prepare(deadline, refresh=name == "graphify" and refresh_graphify,
                           workers=1, budget=budget)

    def query(self, symbol, *, reserve_extra, reserve_primary=None, **kwargs):
        from itertools import zip_longest

        results, outcomes = [], []
        truncated = False
        queried = 0
        for name, member in self.members.items():
            side_status = getattr(member, "availability", {}).get(kwargs["side"], {})
            if (self.selective and name == "codebase_memory"
                    and (kwargs.get("kind") not in {"callers", "callees", "tests"}
                         or any(result.leads or result.status == "ambiguous" for result in results))):
                outcomes.append(dict(provider=name, status="skipped", reason="selective_routing",
                                     artifact_id="", leads=0))
                continue
            cache_key = None
            if self.selective and side_status.get("status") == "loaded" and side_status.get("artifact_id"):
                cache_key = (name, side_status["artifact_id"], kwargs["side"], symbol,
                             kwargs.get("kind"), kwargs.get("path"), tuple(kwargs.get("preferred_paths", ())))
            if (self.selective and kwargs.get("deadline") is not None
                    and time.monotonic() >= kwargs["deadline"]):
                outcomes.append(dict(provider=name, status="unavailable", reason="retrieval_deadline",
                                     artifact_id="", leads=0))
                truncated = True
                break
            cached = self._raw_cache.get(cache_key)
            if cached is not None:
                result = cached
            elif side_status.get("status") == "degraded":
                result = LeadResult("unavailable", side_status.get("code", "artifact_or_source_unavailable"))
            else:
                reservation = None
                if self.selective:
                    reservation = reserve_primary if name == "graphify" else reserve_extra
                elif queried:
                    reservation = reserve_extra
                if reservation is not None and not reservation():
                    result = LeadResult("unavailable", "shared_query_budget")
                    truncated = True
                else:
                    result = member.query(symbol, **kwargs)
                    queried += 1
                    if (cache_key is not None and len(self._raw_cache) < 128
                            and result.status == "partial" and result.artifact_id == side_status["artifact_id"]):
                        self._raw_cache[cache_key] = result
            results.append(result)
            outcomes.append(dict(provider=name, status=result.status, reason=result.reason,
                                 artifact_id=result.artifact_id, leads=len(result.leads)))
            if self.selective:
                outcomes[-1]["raw_cache_hit"] = cached is not None
        identities = tuple(dict.fromkeys(r.artifact_id for r in results if r.artifact_id))
        rows = [row for pair in zip_longest(*(r.leads for r in results)) for row in pair if row]
        limitations = list(dict.fromkeys(value for r in results for value in r.limitations))
        limitations.extend(r.reason for r in results if r.status != "partial" and r.reason)
        if len(rows) > 40:
            limitations.append("Combined graph lead limit reached")
            truncated = True
        status = ("ambiguous" if not rows and any(r.status == "ambiguous" for r in results)
                  else "partial" if identities else "unavailable")
        return LeadResult(status, "combined_context", identities[0] if identities else "",
                          json.dumps(rows[:40]), tuple(limitations), identities, tuple(outcomes), truncated)


@dataclass
class RetrievalBudget:
    max_queries: int = 4
    max_spans: int = 20
    max_chars: int = 16000
    max_seconds: float = 30
    queries: int = 0
    spans: int = 0
    chars: int = 0
    started: float = field(default_factory=time.monotonic)
    seen: set = field(default_factory=set)
    active_seconds: float = 0.0
    work_seconds: dict = field(default_factory=dict)
    review_budget: object = field(default=None, repr=False, compare=False)
    _active: dict = field(default_factory=dict, repr=False, compare=False)

    ceilings: tuple = ()
    graph_depth: int = 1
    expansions: list = field(default_factory=list)
    _last_yield: int = 0
    _lock: object = field(default_factory=RLock, repr=False, compare=False)

    @synchronized
    def expand(self, reason):
        # Only unique admitted source can buy another round of local work.
        if (not self.ceilings or self.spans <= self._last_yield or
                self._active_used(time.monotonic()) >= self.max_seconds):
            return False
        previous = (self.max_queries, self.max_spans, self.max_chars, self.graph_depth)
        if previous == self.ceilings:
            return False
        current = tuple(min(cap, value * 2) for value, cap in zip(previous, self.ceilings))
        self.max_queries, self.max_spans, self.max_chars, self.graph_depth = current
        self.expansions.append(dict(reason=reason, new_spans=self.spans-self._last_yield,
                                    limits=current))
        self._last_yield = self.spans
        return True

    @synchronized
    def reserve(self, *, keep=0):
        if self.queries >= self.max_queries - keep or self._active_used(time.monotonic()) >= self.max_seconds:
            return False
        self.queries += 1
        return True

    @synchronized
    def admit(self, identity, chars, metadata_chars=0):
        new_span = identity not in self.seen
        chars = (chars if new_span else 0) + metadata_chars
        if (new_span and self.spans >= self.max_spans) or self.chars + chars > self.max_chars:
            self.expand('capture_pressure')
        if ((new_span and self.spans >= self.max_spans) or self.chars + chars > self.max_chars
                or self._active_used(time.monotonic()) >= self.max_seconds):
            return False
        self.seen.add(identity)
        self.spans += int(new_span)
        self.chars += chars
        return True


    def bind_review(self, review):
        with self._lock:
            self.review_budget = review

    def _active_used(self, now):
        return self.active_seconds + sum(now - item[0] for item in self._active.values())

    def remaining(self):
        with self._lock:
            if self.review_budget is not None:
                self.review_budget.remaining()
            remaining = self.max_seconds - self._active_used(time.monotonic())
            if remaining <= 0:
                raise GraphUnavailable('retrieval_deadline')
            return remaining

    def deadline(self):
        with self._lock:
            remaining = self.remaining() / max(1, len(self._active))
            if self.review_budget is not None:
                remaining = min(remaining, self.review_budget.remaining())
            return time.monotonic() + remaining

    @contextmanager
    def active(self, category='tool_execution'):
        """Charge nested work once per thread and sum independent worker time."""
        thread = get_ident()
        with self._lock:
            self.remaining()
            if thread in self._active:
                self._active[thread][1] += 1
            else:
                self._active[thread] = [time.monotonic(), 1, category]
        try:
            yield self
            self.remaining()
        finally:
            with self._lock:
                item = self._active[thread]
                item[1] -= 1
                if item[1] == 0:
                    elapsed = time.monotonic() - item[0]
                    self.active_seconds += elapsed
                    self.work_seconds[item[2]] = self.work_seconds.get(item[2], 0.0) + elapsed
                    del self._active[thread]


def active_retrieval(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self.budget.active('retrieval'):
            return method(self, *args, **kwargs)
    return wrapped


def merge_provider_leads(graph, lexical, *, limit=40):
    """Share the lead limit across providers and preserve overlap provenance."""
    from itertools import zip_longest

    graph_by_anchor = {}
    for path, line, edge in graph:
        edges = graph_by_anchor.setdefault((path, line), [])
        if edge not in edges:
            edges.append(edge)
    lexical_anchors = dict.fromkeys((hit['path'], hit['line']) for hit in lexical)
    anchors = dict.fromkeys(anchor for pair in zip_longest(graph_by_anchor, lexical_anchors)
                            for anchor in pair if anchor is not None)
    leads = [(path, line, {'_lexical': (path, line) in lexical_anchors,
                           '_selected_edges': graph_by_anchor.get((path, line), [])})
             for path, line in list(anchors)[:limit]]
    return leads, len(anchors) > limit


class SnapshotLeadRetrieval:
    """One review-shared graph+lexical budget/cache; compatible search() for path selection."""
    def __init__(self, provider, snapshot, *, graph=None, changed_paths=(), budget=None):
        self.provider, self.snapshot, self.graph = provider, snapshot, graph
        self.changed = tuple(changed_paths)
        self.budget = budget or RetrievalBudget()
        self._cache, self._lexical = {}, {}
        self.observations = {}
        self.trace = []
        self.context_queries = {}
        self.role_paths = {}
        self.directed_requests = set()
        self._lock = self.budget._lock
        self.cache_hits = 0
        self.tool_cache = {}
        self.graph_navigation_leads = {}
        self.navigation = {}
        self.roles = {}
        self.capture_cache = {}
        from core.repository_knowledge.python_index import SnapshotPythonIndex

        self.python_index = SnapshotPythonIndex(provider, snapshot, self.changed)

    def search(self, symbol, *, tests_only=False):
        try:
            return self.query(symbol, kind='tests' if tests_only else 'callers')
        except GraphUnavailable:
            return {'matches': [], 'status': 'deferred', 'error': 'retrieval_deadline'}

    def _lexical_index(self, side):
        if side not in self._lexical:
            outer = self
            class SelectedSide:
                context_file_limit = getattr(outer.provider, 'context_file_limit', 200)
                context_inventory_limited = getattr(outer.provider, 'context_inventory_limited', False)
                def paths(self, snapshot):
                    try:
                        check_deadline(outer.budget.deadline())
                        return inventory_paths(outer.provider, snapshot, side)
                    except GraphUnavailable as exc:
                        raise InputError('retrieval_inventory_unavailable') from exc
                def read(self, snapshot, name):
                    try:
                        check_deadline(outer.budget.deadline())
                        source = outer.provider.read(snapshot, name, side)
                        check_deadline(outer.budget.deadline())
                        return source
                    except GraphUnavailable as exc:
                        raise InputError('retrieval_deadline') from exc
            self._lexical[side] = SnapshotImpactIndex(SelectedSide(), self.snapshot, self.changed,
                                                      check_remaining=self.budget.remaining)
        return self._lexical[side]

    @active_retrieval
    @synchronized
    def search_literal(self, text, *, side="head"):
        key = ("literal", self.snapshot.id, side, text)
        if key in self._cache:
            self.cache_hits += 1
            return copy.deepcopy(self._cache[key])
        if side not in {"base","head"} or not self.budget.reserve():
            return {"status":"deferred","matches":[],"error":"shared_query_budget"}
        row = self._lexical_index(side).search_literal(text)
        row.update(side=side, revision_sha=self.snapshot.revision(side))
        self._cache[key] = copy.deepcopy(row)
        return row

    @active_retrieval
    @synchronized
    def query(self, symbol, *, kind='callers', side='head', path='', lexical_symbol='', providers='both', capture_previews=True, selector=None, selection_id=''):
        if providers not in {'both','graph','lexical'}:
            raise ValueError('invalid retrieval provider selection')
        key = (symbol, kind, side, path, lexical_symbol, providers, capture_previews, selection_id)
        if key in self._cache:
            self.cache_hits += 1
            return copy.deepcopy(self._cache[key])
        result = {'symbol': symbol, 'source': 'snapshot_graphify_lexical', 'side': side,
                  'snapshot_id': self.snapshot.id, 'revision_sha': self.snapshot.revision(side) if side in {'base','head'} else '',
                  'matches': [], 'graph_status': 'unavailable', 'limitations': list(LIMITATIONS),
                  'truncated': False, 'status': 'partial', 'n': 0, 'lexical_status': 'not_requested'}
        module_imports = symbol == '<module>' and kind == 'imports' and bool(path) and providers == 'graph'
        if side not in {'base', 'head'} or not isinstance(symbol, str) or len(symbol) > 512 or (not module_imports and not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*', symbol)):
            return result | {'error': 'invalid_query', 'status': 'denied'}
        leads = []
        queries_before = self.budget.queries
        graph_members = self.graph.members.values() if isinstance(self.graph, CompositeGraphProvider) else (self.graph,)
        if all(getattr(member, 'availability', {}).get(side, {}).get('status') == 'degraded'
               for member in graph_members):
            result['graph_reason'] = 'artifact_or_source_unavailable'
        elif self.graph is not None and providers != 'lexical':
            selective = isinstance(self.graph, CompositeGraphProvider) and self.graph.selective
            if selective or self.budget.reserve():
                try:
                    route = {}
                    if isinstance(self.graph, CompositeGraphProvider):
                        def reserve_extra():
                            return self.budget.reserve(keep=2 if self.graph.selective else 0)
                        route['reserve_extra'] = reserve_extra
                    if selective:
                        route['reserve_primary'] = self.budget.reserve
                    observed = self.graph.query(symbol, kind=kind, side=side, path=path,
                                                preferred_paths=self.changed, deadline=self.budget.deadline(), **route)
                    if getattr(observed, 'artifact_ids', ()):
                        result['artifact_ids'] = observed.artifact_ids
                    if getattr(observed, 'provider_outcomes', ()):
                        result['provider_outcomes'] = observed.provider_outcomes
                        result['truncated'] |= observed.truncated
                    result['graph_status'] = observed.status
                    result['limitations'] = list(observed.limitations)
                    result['graph_reason'] = observed.reason
                    result['artifact_id'] = observed.artifact_id
                    leads = [(row['path'], row['line'], row) for row in observed.leads]
                except Exception:
                    result['graph_reason'] = 'provider_failed'
            else:
                result['truncated'] = True
        raw_graph_leads = tuple(edge for _, _, edge in leads)
        graph_leads = len(raw_graph_leads)
        result['graph_lead_count'] = graph_leads
        # Lexical discovery is separately charged when this route admits it.
        lexical = ()
        if providers != 'graph' and self.budget.reserve():
            found = self._lexical_index(side).search(lexical_symbol or symbol, tests_only=kind == 'tests')
            lexical = found.get('matches', ())
            result['truncated'] |= bool(found.get('truncated') or found.get('error'))
            result['lexical_status'] = found.get('status')
        elif providers != 'graph':
            result['truncated'] = True
            result['lexical_status'] = 'budget_exhausted'
        leads, omitted_leads = merge_provider_leads(leads, lexical)
        result['truncated'] |= omitted_leads
        selected_windows = {}
        if selector is not None and leads:
            provisional = dict(result, matches=[
                {'path': name, 'line': line,
                 'relationships': relation['_selected_edges'],
                 'origins': (['graph'] if relation['_selected_edges'] else [])
                            + (['lexical'] if relation['_lexical'] else [])}
                for name, line, relation in leads])
            # Selection reads only pinned source, before preview/source admission.
            selected = selector(provisional)
            if provisional.get('source_navigation'):
                result['source_navigation'] = provisional['source_navigation']
            selected_windows = {(name,max(first,last-1)):(first,last) for name,first,last in selected}
            if provisional.get('candidate_errors'):
                result['candidate_errors'] = provisional['candidate_errors']
            if provisional.get('selection_ambiguous'):
                result['selection_ambiguous'] = True
            relationships = [edge for _, _, lead in leads for edge in lead['_selected_edges']]
            lexical_hits = [(name, line) for name, line, lead in leads if lead['_lexical']]
            leads = [
                (name, max(first, last - 1), {
                    '_lexical': any(p == name and first <= line <= last for p, line in lexical_hits),
                    '_selected_edges': [edge for edge in relationships
                                        if relationship_anchors_source(edge, kind, name, first, last)]})
                for name, first, last in selected]
        def edge_key(edge):
            return json.dumps(edge, sort_keys=True)
        selected_relationships = {edge_key(edge) for _, _, relation in leads for edge in relation['_selected_edges']}
        grouped = {}
        for name, line, relation in leads:
            if self.budget._active_used(time.monotonic()) >= self.budget.max_seconds:
                result['truncated'] = True
                break
            try:
                relative_path(name)
                if type(line) is not int or line <= 0:
                    raise ValueError('invalid_anchor')
                if not capture_previews:
                    hit = grouped.setdefault((name, line), {'path': name, 'line': line,
                                                           'relationships': [], 'origins': [], 'preview_only': True})
                    hit['origins'] = (['graph'] if relation['_selected_edges'] else []) + (
                        ['lexical'] if relation['_lexical'] else [])
                    hit['relationships'] = relation['_selected_edges']
                    continue
                source = self.provider.read(self.snapshot, name, side)
                if source.snapshot_id != self.snapshot.id or source.side != side or source.revision_sha != self.snapshot.revision(side):
                    raise ValueError('source_identity')
                lines = source.content.decode('utf-8').splitlines()
                if line > len(lines) or hashlib.sha256(source.content).hexdigest() != source.content_sha256:
                    raise ValueError('source_identity')
                first, last = selected_windows.get((name,line),(max(1,line-1),min(len(lines),line+1)))
                if not 1 <= first <= last <= len(lines) or last-first >= 100:
                    raise ValueError('invalid_window')
                # A trailing blank after the matched line is not representable
                # in the observation's joined text and splitlines() range.
                if (name, line) not in selected_windows:
                    while last > line and not lines[last - 1]:
                        last -= 1
                text = '\n'.join(lines[first-1:last])
                if len(text) > 4000:
                    result['truncated'] = True
                    continue
                span_key = (self.snapshot.id, side, name, first, last, source.content_sha256)
                from core.domain.observations import SourceObservation, observation_id
                obs = SourceObservation(id=observation_id(self.snapshot.id, side, name, text, 'truncated', start_line=first, scope='window'),
                    snapshot_id=self.snapshot.id, revision_sha=source.revision_sha, revision_side=side, path=name,
                    status='truncated', start_line=first, end_line=last, text=text, file_sha256=source.content_sha256,
                    excerpt_sha256=hashlib.sha256(text.encode()).hexdigest(), scope='window',
                    detail='Bounded source window selected by optional contextual retrieval; relationship not semantic proof.')
                prior = grouped.get(span_key)
                candidate = copy.deepcopy(prior) if prior is not None else {
                    'path': name, 'line': line, 'text': lines[line-1].strip()[:240],
                    'content_sha256': source.content_sha256, 'changed': name in self.changed,
                    'kind': 'test' if 'tests' in name.split('/') or name.rsplit('/',1)[-1].startswith('test_') else 'source',
                    'context': [{'line': n, 'text': lines[n-1][:240]} for n in range(first,last+1)],
                    'observation_id': obs.id, 'relationships': [], 'origins': [],
                    'preview_only': True, 'preview_truncated': any(len(lines[n-1])>240 for n in range(first,last+1))}
                edges = relation['_selected_edges']
                candidate['relationships'].extend(edge for edge in edges if edge not in candidate['relationships'])
                for origin in (['graph'] if edges else []) + (['lexical'] if relation['_lexical'] else []):
                    if origin not in candidate['origins']:
                        candidate['origins'].append(origin)
                metadata_cost = len(json.dumps(candidate, sort_keys=True)) - (len(json.dumps(prior, sort_keys=True)) if prior else 0)
                if not self.budget.admit(span_key, len(text), metadata_cost):
                    result['truncated'] = True
                    if not (edges and relation['_lexical']):
                        continue
                    candidate['relationships'] = prior['relationships'] if prior else []
                    if not candidate['relationships']:
                        candidate['origins'].remove('graph')
                    metadata_cost = len(json.dumps(candidate, sort_keys=True)) - (
                        len(json.dumps(prior, sort_keys=True)) if prior else 0)
                    if not self.budget.admit(span_key, len(text), metadata_cost):
                        continue
                self.observations[obs.id] = obs
                grouped[span_key] = candidate
            except (ValueError, TypeError, KeyError, InputError, UnicodeError):
                result['truncated'] = True
        result['matches'] = list(grouped.values())
        result['n'] = len(result['matches'])
        result['text'] = '\n'.join(f"{h['path']}:{h['line']}: {h.get('text','')}" for h in result['matches'])
        result['retrieval_budget'] = {'queries': self.budget.queries, 'spans': self.budget.spans, 'chars': self.budget.chars}
        matches_by_edge = {}
        for hit in result['matches']:
            for edge in hit.get('relationships', ()):
                matches_by_edge.setdefault(edge_key(edge), []).append(hit.get('observation_id'))
        lineage = []
        seen_relationships = set()
        for rank, edge in enumerate(raw_graph_leads, 1):
            identity = tuple(edge.get(k) for k in ('source_path', 'source_symbol', 'target_path',
                                                  'target_symbol', 'relation', 'path', 'line'))
            relationship_key = edge_key(edge)
            observations = matches_by_edge.get(relationship_key, ())
            lineage.append({k: edge[k] for k in ('artifact_id', 'source_path', 'source_symbol',
                            'target_path', 'target_symbol', 'path', 'line', 'relation', 'confidence',
                            'resolution') if k in edge} | {
                'rank': rank, 'duplicate_anchor': identity in seen_relationships,
                'source_selected': relationship_key in selected_relationships,
                'preview_returned': bool(observations),
                'preview_observations': [oid for oid in observations if oid],
            })
            seen_relationships.add(identity)
        self.trace.append({'symbol': symbol, 'kind': kind, 'side': side, 'graph_status': result['graph_status'],
                           'snapshot_id': self.snapshot.id, 'revision_sha': result['revision_sha'],
                           'seed_path': path, 'relationship_lineage': lineage,

                           'graph_reason': result.get('graph_reason'), 'graph_leads': graph_leads,
                           'lexical_status': result['lexical_status'], 'providers': providers,
                           'graph_observation_ids': [h['observation_id'] for h in result['matches']
                                                     if h.get('observation_id') and h.get('relationships')],
                           'artifact_id': result.get('artifact_id'), 'matches': result['n'], 'truncated': result['truncated'],
                           **({'provider_outcomes': result['provider_outcomes']} if 'provider_outcomes' in result else {})})
        from core.review.context_health import request_outcome
        row = request_outcome(self.snapshot, kind, result, side=side, path=path, symbol=symbol)
        self.context_queries[(row['id'], row['status'], row['reason'])] = row
        # A request denied before any lookup may become eligible after an
        # evidence-driven expansion. Keep completed and partial work cached
        # so the same request cannot charge a completed provider twice.
        if self.budget.queries != queries_before or not result['truncated']:
            self._cache[key] = copy.deepcopy(result)
        return result
