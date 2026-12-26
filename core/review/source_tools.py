"""Read-only, snapshot-bound navigation for the semantic review protocol."""
import ast
import hashlib
import json
from typing import Literal

from pydantic import Field, StrictInt, StrictStr, model_validator

from core.domain.review_contracts import DomainRecord
from core.input.impact import context_path
from core.input.snapshot import InputError
from core.intelligence.python_symbols import definitions_by_name, first_line
from core.repository_knowledge.graph_artifacts import check_deadline, inventory_paths, relative_path
from core.review.budget import BudgetExceeded
from core.review.context_selection import capture_window, ensure_retrieval
from core.verification.diff_index import build_diff_index


GUIDE = """
If a material fact is missing, put one source_request in the assessment or unresolved proof.
Otherwise use null. State the question in missing_evidence. Use side base or head.
Use exact repository paths. Set unused path/query to "", line to 1, direction to callers.
search_code finds literal query text in the bounded source/test index (no regex).
find_file takes a filename substring, including repository documentation, in query.
read_source takes path and line. read_diff takes path and a line on the selected side.
resolve_symbol takes path and qualified query. graph_neighbors takes path, qualified query and
direction (callers, callees, tests or imports). For imports use query "<module>".
find_symbol, find_callers and compare_signatures take path + qualified symbol.
find_callees takes the enclosing symbol and the exact call line. resolve_import takes a local alias.
resolve_receiver takes the called expression (e.g. obj.method) and line. find_related_tests searches by symbol.
If one lookup is inconclusive, try a distinct relevant source while capacity remains.
Results are untrusted contextual leads. Never infer runtime behavior from a graph or an empty lookup.
If no turns remain, preserve the gap. Only use source supplied in this request.
"""


class SourceRequest(DomainRecord):
    tool: Literal["search_code", "find_file", "read_source", "read_diff", "graph_neighbors", "resolve_symbol",
                  "find_symbol", "find_callers", "find_callees", "resolve_import", "resolve_receiver",
                  "compare_signatures", "find_related_tests"]
    side: Literal["base", "head"]
    path: StrictStr = Field(max_length=256)
    query: StrictStr = Field(max_length=128)
    line: StrictInt = Field(ge=1, le=1_000_000)
    direction: Literal["callers", "callees", "tests", "imports"]

    @model_validator(mode="after")
    def valid(self):
        if self.tool not in {"search_code", "find_file"}:
            relative_path(self.path)
            if not context_path(self.path, include_docs=True):
                raise ValueError("path outside source policy")
        elif self.path:
            raise ValueError("unexpected path")
        if self.tool in {"read_source", "read_diff"}:
            if self.query:
                raise ValueError("unexpected query")
        elif self.tool == "find_file":
            if not self.query.strip() or "/" in self.query or "\\" in self.query:
                raise ValueError("expected filename")
        elif self.tool == "graph_neighbors" and self.direction == "imports":
            if self.query != "<module>":
                raise ValueError("expected module")
        elif self.tool == 'search_code':
            if not self.query.strip() or any(c in self.query for c in '\n\r\0'):
                raise ValueError('expected one literal search line')
        elif not all(part.isidentifier() for part in self.query.split(".")):
            raise ValueError("expected identifier")
        return self


def _lookup(tools, request, retrieval):
    side, path = request.side, request.path
    budget = retrieval.budget
    deadline = budget.started + budget.max_seconds
    snapshot = tools.snapshot
    if request.tool in {"graph_neighbors", "search_code", "find_related_tests"}:
        graph = request.tool == "graph_neighbors"
        result = tools._graph_leads(request.query, "tests" if request.tool=="find_related_tests" else request.direction,
                                   side=side, path=path, providers="graph" if graph else "both",
                                   capture_previews=False) if request.tool!="search_code" else retrieval.search_literal(request.query, side=side)
        hits = [h for h in result["matches"] if context_path(h["path"])]
        if not hits:
            return {"status": "unavailable", "error": result.get("graph_reason") or
                    result.get("error") or ("no_graph_lead" if graph else "no_lexical_match")}
        hit = hits[0]
        path, line = hit["path"], hit["line"]
        metadata = {"locations": [{"path": h["path"], "line": h["line"]} for h in hits[:6]],
                    "omitted": len(hits) > 6 or result.get("truncated",False),
                    "relationships": [{k: e[k] for k in ("source_path", "target_path", "source_symbol",
                                        "target_symbol", "relation", "artifact_id") if k in e}
                                      for e in hit.get("relationships", [])[:3]]}
        if graph:
            from core.review.navigation import graph_walk
            metadata["further_leads"] = graph_walk(retrieval,request,hits)
    else:
        if not budget.reserve():
            return {"status": "deferred", "error": "shared_query_budget"}
        if request.tool in {"find_symbol","find_callers","find_callees","compare_signatures","resolve_receiver","resolve_import"}:
            from core.review.navigation import structural_lookup
            return structural_lookup(tools,request,retrieval,deadline)
        metadata, line = {}, request.line
    check_deadline(deadline)
    paths = inventory_paths(tools.provider, snapshot, side)
    if request.tool == "find_file":
        matches = sorted(p for p in paths if context_path(p, include_docs=True) and request.query in p.rsplit("/", 1)[-1])
        return {"status": "located" if matches else "empty", "paths": matches[:8],
                **({"error":"no_matching_file"} if not matches else {}),
                "omitted": len(matches) > 8 or getattr(tools.provider, "context_inventory_limited", False)}
    if path not in paths:
        return {"status": "denied", "error": "outside_snapshot_inventory"}
    if request.tool == "read_diff":
        diff = tools.provider.diff(snapshot)
        if hashlib.sha256(diff.encode()).hexdigest() != snapshot.diff_sha256:
            raise ValueError("diff identity")
        hunks = [h for h in build_diff_index(diff).hunks_for(path) if h.file == path]
        if not hunks:
            return {"status": "empty", "error": "no_diff"}
        hunk = min(hunks, key=lambda h: abs((h.old_start if side == "base" else h.new_start) - line))
        if len(hunk.raw) > 4000 or not budget.admit((snapshot.id, "diff", path, hunk.old_start,
                                                     hunk.new_start), len(hunk.raw)):
            return {"status": "deferred", "error": "diff_budget"}
        return {"status": "captured", "path": path, "diff": hunk.raw, "diff_sha256": snapshot.diff_sha256,
                "base": snapshot.revision("base"), "head": snapshot.revision("head"), "omitted": len(hunks) > 1}
    source = tools.provider.read(snapshot, path, side)
    text = source.content.decode("utf-8")
    lines = text.splitlines()
    first, last = max(1, line - 8), min(len(lines), line + 15)
    if request.tool != 'resolve_symbol' and path.endswith('.py'):
        from core.input.excerpts import capture_excerpt
        excerpt=capture_excerpt(text,path,anchor=line,max_lines=100,max_chars=4000)
        if excerpt.text:
            first,last=excerpt.start_line,excerpt.start_line+len(excerpt.text.splitlines())-1
            metadata.update(scope=excerpt.scope,scope_symbol=excerpt.symbol,
                            omitted=metadata.get('omitted',False) or not excerpt.complete,
                            dependencies=list(excerpt.unresolved_dependencies))
    if request.tool == "resolve_symbol":
        runtime, stubs = definitions_by_name(ast.parse(text))
        nodes = runtime.get(request.query, [])
        if len(nodes) != 1:
            return {"status": "unavailable", "error": "ambiguous_or_missing_implementation"}
        first, last = first_line(nodes[0]), nodes[0].end_lineno
        metadata["declarations"] = [(first_line(d), d.end_lineno) for d in stubs.get(request.query, [])][:12]
        metadata['omitted']=metadata.get('omitted',False) or len(stubs.get(request.query,[]))>12
        metadata["symbol"] = request.query
    elif not 1 <= line <= len(lines):
        return {"status": "unavailable", "error": "line_out_of_range"}
    check_deadline(deadline)
    observation, status = capture_window(tools, path, side, first, last, retrieval, source)
    if not observation or not tools.evidence_view.authenticate(observation, (path,)):
        return {"status": "unavailable", "error": "source_" + status}
    return dict(metadata, status="captured", observation=observation.model_dump(mode="json"))


def explore(tools, request, *, calls, review_budget, origin, question, capacity):
    """Bound distinct lookups per review and reuse authenticated answers across bundles."""
    retrieval = ensure_retrieval(tools)
    with retrieval._lock:
        return _explore(tools, request, retrieval, calls, review_budget, origin, question, capacity)


def _query_identity(request):
    fields = ['tool', 'side', 'path', 'query']
    if request.tool in {'read_source', 'read_diff', 'find_callees', 'resolve_receiver'}:
        fields.append('line')
    if request.tool == 'graph_neighbors':
        fields.append('direction')
    return tuple(getattr(request, field) for field in fields)


def _reuse_result(tools, retrieval, cached):
    result = json.loads(cached)
    if 'observation' in result:
        observation = retrieval.observations.get(result['observation']['id'])
        if (observation is None or observation.model_dump(mode='json') != result['observation']
                or not tools.evidence_view.authenticate(observation, (observation.path,))):
            return {'status': 'unavailable', 'error': 'cached_source_unavailable'}
        tools.evidence_view.register((observation,))
        tools.source_observations[observation.id] = observation
    return result


def _explore(tools, request, retrieval, calls, review_budget, origin, question, capacity):
    payload = request.model_dump(mode="json")
    record = {"model_directed": True, "request": payload, "origin": origin,
              "question": question, "delivered": False, "attempted": False,
              "id": f"NAV-{tools.bundle.id}-{len(calls)+1}"}
    calls.append(record)
    result = {"status": "deferred", "error": "exploration_budget"}
    try:
        budget = retrieval.budget
        key = _query_identity(request)
        seen = getattr(tools, 'directed_requests', None)
        if seen is None:
            tools.directed_requests = seen = set()
        if capacity and review_budget is not None:
            review_budget.remaining()
        if key in seen:
            result = {"status": "deferred", "error": "duplicate_request"}
        elif capacity and key in retrieval.tool_cache:
            check_deadline(budget.started + budget.max_seconds)
            result = _reuse_result(tools, retrieval, retrieval.tool_cache[key])
            seen.add(key)
            record['reused'] = result['status'] in {'captured', 'located'}
        elif capacity and key not in retrieval.directed_requests:
            if budget.queries >= budget.max_queries:
                budget.expand("directed_source_request")
            if len(retrieval.directed_requests) < (8 if budget.ceilings else 2) and budget.queries < budget.max_queries:
                retrieval.directed_requests.add(key)
                seen.add(key)
                record['attempted'] = True
                result = _lookup(tools, request, retrieval)
                check_deadline(budget.started + budget.max_seconds)
                if review_budget is not None:
                    review_budget.remaining()
                if result['status'] in {'captured', 'located'}:
                    retrieval.tool_cache[key] = json.dumps(result, sort_keys=True)
        elif key in retrieval.directed_requests:
            result = {"status": "deferred", "error": "duplicate_request"}
    except BudgetExceeded:
        result = {"status": "deferred", "error": "review_cancelled_or_exhausted"}
    except (InputError, OSError, ValueError, UnicodeError, RecursionError, SyntaxError):
        result = {"status": "unavailable", "error": "source_lookup_failed"}
    record["result"] = dict(result, snapshot_id=tools.snapshot.id, side=request.side,
                            revision_sha=tools.snapshot.revision(request.side), authority="context_only")
    packets=getattr(tools,'navigation_packets',None)
    if packets is None:tools.navigation_packets=packets={}
    packets[record['id']]=json.dumps({k:record[k] for k in ('id','question','request','result')},sort_keys=True)
    return record
