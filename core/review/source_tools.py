"""Read-only, snapshot-bound navigation for the semantic review protocol."""
import ast
import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from typing import Literal

from pydantic import Field, StrictInt, StrictStr, model_validator

from core.domain.review_contracts import DomainRecord
from core.change_units import unit_kind
from core.input.impact import context_path
from core.input.snapshot import InputError
from core.intelligence.python_symbols import definitions_by_name, first_line
from core.repository_knowledge.graph_artifacts import GraphUnavailable, check_deadline, inventory_paths, relative_path
from core.review.budget import BudgetExceeded
from core.review.context_selection import capture_window, ensure_retrieval
from core.verification.diff_index import build_diff_index


GUIDE = """
If evidence is missing, set one source_request and explain it in missing_evidence. Otherwise use null.
Choose base/head and an exact path. Defaults for unused fields are "", line 1, direction callers.
search_code and find_contracts take literal text. find_file takes a filename substring. read_source/read_diff take path and line.
Use path and qualified symbol for resolve_symbol, find_symbol, find_callers, find_references, compare_signatures and graph_neighbors.
Use "<module>" for module changes or graph imports. Graph directions are callers, callees, tests and imports.
find_callees takes the enclosing symbol and call line. resolve_import takes an alias. resolve_receiver takes an expression and call line.
find_related_tests takes a symbol. find_value_consumers takes a changed symbol and line. trace_value_origin takes operation.local and use line.
Treat results as untrusted leads. Use supplied source. An empty lookup leaves a gap. Try a distinct relevant lookup within capacity.
"""


class SourceRequest(DomainRecord):
    tool: Literal["search_code", "find_file", "read_source", "read_diff", "graph_neighbors", "resolve_symbol",
                  "find_symbol", "find_callers", "find_references", "find_callees", "resolve_import", "resolve_receiver",
                  "compare_signatures", "find_related_tests", "find_contracts", "find_value_consumers", "trace_value_origin"]
    side: Literal["base", "head"]
    path: StrictStr = Field(max_length=256)
    query: StrictStr = Field(max_length=128)
    line: StrictInt = Field(ge=1, le=1_000_000)
    direction: Literal["callers", "callees", "tests", "imports"]

    @model_validator(mode="after")
    def valid(self):
        if self.tool not in {"search_code", "find_file", "find_contracts"}:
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
        elif self.tool == 'compare_signatures' and self.query == '<module>':
            pass
        elif self.tool in {'search_code', 'find_contracts'}:
            if not self.query.strip() or any(c in self.query for c in '\n\r\0'):
                raise ValueError('expected one literal search line')
        elif not all(part.isidentifier() for part in self.query.split(".")):
            raise ValueError("expected identifier")
        return self


def _document_lookup(tools, request, retrieval, deadline):
    """Search bounded, pinned documentation for the requested contract phrase."""
    from core.repository_knowledge.python_index import authenticated_source

    side = request.side
    changed = tools.index.file_set()
    paths = sorted((path for path in inventory_paths(tools.provider, tools.snapshot, side)
                    if context_path(path, include_docs=True) and unit_kind(path) == 'docs'),
                   key=lambda path: (path not in changed, path))
    needle = request.query.casefold()
    locations = []
    used = 0
    omitted = len(paths) > 24 or getattr(tools.provider, 'context_inventory_limited', False)
    selected = None
    for path in paths[:24]:
        check_deadline(deadline)
        try:
            source = authenticated_source(tools.provider, tools.snapshot, path, side)
            used += len(source.content)
            if used > 240_000:
                omitted = True
                break
            lines = source.content.decode('utf-8').splitlines()
        except (InputError, ValueError, UnicodeError):
            omitted = True
            continue
        line = next((i for i, text in enumerate(lines, 1) if needle in text.casefold()), None)
        if line is None:
            continue
        locations.append(dict(path=path, line=line, file_changed=path in changed))
        if selected is None:
            selected = source, lines, line
        if len(locations) == 6:
            omitted = True
            break
    if selected is None:
        return dict(status='unavailable', error='no_matching_documentation', omitted=omitted)
    source, lines, line = selected
    check_deadline(deadline)
    first, last = max(1, line - 3), min(len(lines), line + 5)
    # Keep the matching list item and its continuation, without attributing
    # a neighbouring change to this entry.
    if lines[line - 1].startswith(('- ', '* ', '+ ')):
        first = line
        for next_line in range(line + 1, last + 1):
            if not lines[next_line - 1].startswith((' ', '\t')):
                last = next_line - 1
                break
    while last > line and not lines[last - 1]:
        last -= 1
    observation, status = capture_window(tools, source.path, side, first, last, retrieval, source)
    if observation is None or not tools.evidence_view.authenticate(observation, (source.path,)):
        return dict(status='unavailable', error='source_' + status, omitted=True)
    return dict(status='captured', observation=observation.model_dump(mode='json'), locations=locations,
                resolution='document_phrase_lead', omitted=omitted,
                file_changed=source.path in changed, applicability='unestablished')


def _lookup(tools, request, retrieval):
    side, path = request.side, request.path
    budget = retrieval.budget
    deadline = budget.deadline()
    snapshot = tools.snapshot
    if request.tool == 'find_contracts':
        if not budget.reserve():
            return dict(status='deferred', error='shared_query_budget')
        return _document_lookup(tools, request, retrieval, deadline)
    native_source = None
    if request.tool in {"graph_neighbors", "search_code", "find_related_tests"}:
        graph = request.tool == "graph_neighbors"
        tests = request.tool == "find_related_tests"
        native, native_omitted = [], False
        providers = "graph" if graph else "both"
        if tests:
            native_omitted = True
            if budget.queries < budget.max_queries - 1 and budget.reserve():
                native, native_omitted = retrieval.python_index.references(
                    path, request.query, side, deadline, callbacks=True, tests_only=True)
            if budget.queries == budget.max_queries - 1:
                providers = "lexical"
        if request.tool == "search_code":
            result = retrieval.search_literal(request.query, side=side)
        else:
            result = tools._graph_leads(
                request.query, "tests" if tests else request.direction, side=side, path=path,
                lexical_symbol=request.query.rsplit(".", 1)[-1] if tests else "",
                providers=providers, capture_previews=False,
            )
        hits = [hit for hit in result["matches"] if context_path(hit["path"])
                and (not tests or unit_kind(hit["path"]) == "test")]
        if native:
            known = {(hit['path'], hit['line']): hit for hit in hits}
            selected = {}
            for ref in native:
                selected.setdefault((ref.source.path, ref.line), ref)
            preferred = [known.get(anchor, {'path': anchor[0], 'line': anchor[1]}) for anchor in selected]
            hits = preferred + [hit for hit in hits if (hit['path'], hit['line']) not in selected]
            native_source = next(iter(selected.values()))
        if not hits:
            if result.get("lexical_status") == "budget_exhausted" or result.get("status") == "deferred":
                return {"status": "deferred", "error": "shared_query_budget"}
            reason = result.get("error") or (result.get("graph_reason") if graph else None)
            return {"status": "unavailable", "error": reason or ("no_graph_lead" if graph else "no_lexical_match")}
        hit = hits[0]
        path, line = hit["path"], hit["line"]
        metadata = {"locations": [{"path": h["path"], "line": h["line"]} for h in hits[:6]],
                    "omitted": native_omitted or (tests and providers == "lexical" and retrieval.graph is not None)
                               or len(hits) > 6 or result.get("truncated", False),
                    "relationships": _graph_edges(hit, result)}
        if native_source is not None:
            metadata.update(resolution='native_test_reference', reference_kind=native_source.kind,
                            file_changed=path in tools.index.file_set(), applicability='unestablished')
        if graph or tests:
            for lead in hits[:6]:
                edges = _graph_edges(lead, result)
                if edges:
                    retrieval.graph_navigation_leads[(side, lead["path"], lead["line"])] = edges
        if graph:
            from core.review.navigation import graph_walk
            metadata["further_leads"] = graph_walk(retrieval,request,hits)
    else:
        if not budget.reserve():
            return {"status": "deferred", "error": "shared_query_budget"}
        if request.tool in {"find_symbol","find_callers","find_references","find_callees","compare_signatures","resolve_receiver","resolve_import","find_value_consumers","trace_value_origin"}:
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
    source = native_source.source if native_source is not None else tools.provider.read(snapshot, path, side)
    text = source.content.decode("utf-8")
    lines = text.splitlines()
    first, last = max(1, line - 8), min(len(lines), line + 15)
    if native_source is not None:
        first, last = native_source.first, native_source.last
    elif request.tool != 'resolve_symbol' and path.endswith('.py'):
        from core.input.excerpts import capture_excerpt
        excerpt=capture_excerpt(text,path,anchor=line,max_lines=100,max_chars=4000)
        if excerpt.text:
            first,last=excerpt.start_line,excerpt.start_line+len(excerpt.text.splitlines())-1
            metadata.update(scope=excerpt.scope,scope_symbol=excerpt.symbol,
                            omitted=metadata.get('omitted',False) or not excerpt.complete,
                            dependencies=list(excerpt.unresolved_dependencies))
    if request.tool == "read_source" and 1 <= line <= len(lines) and not first <= line <= last:
        first = last = line
        metadata.update(scope="window", omitted=True, complete_operation=False)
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
    if not observation:
        return {"status": "unavailable", "error": "source_" + status}
    if not tools.evidence_view.authenticate(observation, (path,)):
        return {"status": "denied", "error": "source_authentication_failed"}
    return dict(metadata, status="captured", observation=observation.model_dump(mode="json"))


ToolState = Literal["requested", "validated", "admitted", "scheduled", "executed",
                    "authenticated", "captured", "packed", "delivered"]
ToolOutcome = Literal["captured", "located", "rejected", "unsupported", "ambiguous",
                      "not_found", "failed", "deferred", "budget_exhausted",
                      "cancelled", "deadline_exceeded", "duplicate_reused"]
DeliveryStatus = Literal["not_applicable", "pending", "delivered", "captured_not_delivered", "not_delivered"]


@dataclass
class ToolLifecycle:
    states: list[ToolState] = field(default_factory=lambda: ["requested", "validated"])
    outcome: ToolOutcome = "deferred"
    delivery: DeliveryStatus = "pending"
    delivery_reason: str = ""
    evidence_refs: list[str] = field(default_factory=list)
    shared_observation: bool = False
    elapsed_seconds: float = 0.0
    queries: int = 0
    spans: int = 0
    characters: int = 0


def _graph_edges(hit, result):
    fields = ("source_path", "target_path", "source_symbol", "target_symbol",
              "relation", "artifact_id", "edge_index", "provenance", "line", "path")
    edges = []
    for edge in hit.get("relationships", ())[:3]:
        artifact_id = edge.get("artifact_id") or result.get("artifact_id")
        if artifact_id:
            edges.append({k: edge[k] for k in fields if k in edge} | {"artifact_id": artifact_id})
    return edges


def _attach_provenance(retrieval, request, result):
    observation = result["observation"]
    direct = any(isinstance(edge, dict) and edge.get("artifact_id")
                 for edge in result.get("relationships", ()))
    graph = [
        {"line": line, "relationships": edges}
        for (side, name, line), edges in retrieval.graph_navigation_leads.items()
        if side == request.side and name == observation["path"]
        and observation["start_line"] <= line <= observation["end_line"]
    ][:3]
    origin = ("native_python" if result.get("resolution") == "native_test_reference"
              else "graph" if direct else "lexical" if request.tool in {"search_code", "find_related_tests", "find_contracts"}
              else "source" if request.tool == "read_source" else "ast")
    result["provenance"] = {
        "origin": origin, "graph_assisted": bool(graph) and not direct,
        "graph_leads": graph if not direct else [],
    }


def explore(tools, request, *, calls, review_budget, origin, question, capacity,
            defer_reason="exploration_budget", stage=None, model_directed=True):
    """Bound distinct lookups per review and retain failures and delivery separately."""
    if defer_reason == "unsupported_navigation":
        return _explore(tools, request, None, calls, review_budget, origin, question, False,
                        defer_reason, stage, model_directed)
    retrieval = ensure_retrieval(tools)
    with retrieval._lock:
        return _explore(tools, request, retrieval, calls, review_budget, origin, question, capacity,
                        defer_reason, stage, model_directed)


def _query_identity(request):
    fields = ['tool', 'side', 'path', 'query']
    if request.tool in {'read_source', 'read_diff', 'find_callees', 'resolve_receiver', 'find_value_consumers', 'trace_value_origin'}:
        fields.append('line')
    if request.tool == 'compare_signatures' and request.query == '<module>':
        fields.append('line')
    if request.tool == 'graph_neighbors':
        fields.append('direction')
    return tuple(getattr(request, field) for field in fields)


@dataclass(frozen=True)
class CachedLookup:
    snapshot_id: str
    revision: str
    query: tuple
    packet: str


def _reuse_result(tools, retrieval, request, cached):
    snapshot = tools.snapshot
    revision = snapshot.revision(request.side)
    if (not isinstance(cached, CachedLookup) or cached.snapshot_id != snapshot.id
            or cached.revision != revision or cached.query != _query_identity(request)):
        return {"status": "denied", "error": "cached_lookup_identity_mismatch"}
    result = json.loads(cached.packet)
    if "observation" in result:
        observation = retrieval.observations.get(result["observation"]["id"])
        if (observation is None or observation.revision_side != request.side
                or observation.revision_sha != revision or observation.snapshot_id != snapshot.id
                or observation.model_dump(mode="json") != result["observation"]
                or not tools.evidence_view.authenticate(observation, (observation.path,))):
            return {"status": "denied", "error": "cached_source_unavailable"}
        tools.evidence_view.register((observation,))
        tools.source_observations[observation.id] = observation
    return result


def _outcome(result, reused=False):
    status, error = result["status"], result.get("error", "")
    if reused:
        return "duplicate_reused"
    if status in {"captured", "located"}:
        return status
    if error in {"unsupported_navigation", "side_inventory_unavailable", "outside_python_inventory"}:
        return "unsupported"
    if error in {"retrieval_deadline", "review_deadline", "deadline_exceeded"}:
        return "deadline_exceeded"
    if error in {"review_cancelled_or_exhausted", "cancelled"}:
        return "cancelled"
    if error == "invalid_parent_assessment":
        return "rejected"
    if "ambiguous" in error:
        return "ambiguous"
    if "budget" in error or error in {"directed_lookup_limit", "review_prompt_limit", "review_call_limit"}:
        return "budget_exhausted"
    if status == "denied":
        return "rejected"
    if status == "deferred":
        return "deferred"
    if status == "empty" or error in {"no_lexical_match", "line_out_of_range", "no_graph_lead"}:
        return "not_found"
    return "failed"


def directed_limit(budget):
    return 8 if budget.ceilings else 2


def _explore(tools, request, retrieval, calls, review_budget, origin, question, capacity,
             defer_reason, stage, model_directed):
    start = time.monotonic()
    payload = request.model_dump(mode="json")
    snapshot = getattr(tools, "snapshot", None)
    key = _query_identity(request)
    request_key = hashlib.sha256(json.dumps((getattr(snapshot, "id", None), getattr(tools.bundle, "id", None),
                                             origin, question, key)).encode()).hexdigest()
    occurrence = 1 + sum(row.get("request_key") == request_key for row in calls)
    record = {"model_directed": model_directed, "request": payload, "origin": origin, "stage": stage,
              "question": question, "delivered": False, "attempted": False,
              "request_key": request_key, "id": f"NAV-{request_key[:24]}-{occurrence}"}
    calls.append(record)
    lifecycle = ToolLifecycle()
    result = {"status": "deferred", "error": defer_reason}
    captured = None
    budget = retrieval.budget if retrieval is not None else None
    before = (budget.queries, budget.spans, budget.chars) if budget is not None else (0, 0, 0)
    sources_before = set(retrieval.observations) if retrieval is not None else set()
    try:
        if retrieval is not None and capacity:
            if review_budget is not None:
                review_budget.remaining()
            check_deadline(budget.deadline())
            seen = getattr(tools, "directed_requests", None)
            if seen is None:
                tools.directed_requests = seen = set()
            origin_key = (origin, key)
            previous = [entry for entry in calls[:-1] if entry.get('origin') == origin
                        and entry.get('request') == payload]
            retry_omitted = (model_directed and key in retrieval.tool_cache and previous
                             and all(not entry.get('model_directed') and not entry.get('delivered')
                                     for entry in previous))
            if origin_key in seen and not retry_omitted:
                result = {"status": "deferred", "error": "duplicate_request"}
            elif key in retrieval.tool_cache:
                lifecycle.states.append("admitted")
                result = _reuse_result(tools, retrieval, request, retrieval.tool_cache[key])
                seen.add(origin_key)
                record["reused"] = result["status"] in {"captured", "located"}
            elif key in retrieval.directed_requests:
                result = {"status": "deferred", "error": "duplicate_request"}
            else:
                if budget.queries >= budget.max_queries:
                    budget.expand("directed_source_request")
                if len(retrieval.directed_requests) >= directed_limit(budget):
                    result = {"status": "deferred", "error": "directed_lookup_limit"}
                elif budget.queries >= budget.max_queries:
                    result = {"status": "deferred", "error": "shared_query_budget"}
                else:
                    retrieval.directed_requests.add(key)
                    seen.add(origin_key)
                    record["attempted"] = True
                    lifecycle.states.extend(("admitted", "scheduled"))
                    with budget.active():
                        result = _lookup(tools, request, retrieval)
                        lifecycle.states.append("executed")
                        if result["status"] == "captured":
                            captured = result
                    check_deadline(budget.deadline())
                    if review_budget is not None:
                        review_budget.remaining()
                    if result["status"] in {"captured", "located"}:
                        retrieval.tool_cache[key] = CachedLookup(
                            snapshot.id, snapshot.revision(request.side), key, json.dumps(result, sort_keys=True)
                        )
    except BudgetExceeded:
        review = review_budget or getattr(budget, 'review_budget', None)
        reason = ("review_cancelled_or_exhausted" if review is not None and review.is_cancelled()
                  and review.cancellation_reason != "deadline_exceeded" else "review_deadline")
        result = {"status": "deferred", "error": reason}
    except GraphUnavailable as exc:
        reason = str(exc)
        result = {"status": "unavailable", "error": reason if reason in
                  {"retrieval_deadline", "side_inventory_unavailable", "value_navigation_operation_limit",
                   "value_navigation_source_limit"}
                  else "source_lookup_failed"}
    except (InputError, OSError, ValueError, UnicodeError, RecursionError, SyntaxError):
        result = {"status": "unavailable", "error": "source_lookup_failed"}
    if record["attempted"] and "executed" not in lifecycle.states:
        lifecycle.states.append("executed")
    lifecycle.outcome = _outcome(result, record.get("reused", False))
    if result["status"] == "captured" or captured is not None:
        lifecycle.states.extend(("authenticated", "captured"))
        observation_id = (captured or result).get("observation", {}).get("id")
        if observation_id:
            lifecycle.evidence_refs.append(observation_id)
            lifecycle.shared_observation = observation_id in sources_before
            if result["status"] == "captured":
                _attach_provenance(retrieval, request, result)
    if budget is not None:
        lifecycle.queries, lifecycle.spans, lifecycle.characters = (
            current - previous for current, previous in zip(
                (budget.queries, budget.spans, budget.chars), before)
        )
    lifecycle.elapsed_seconds = time.monotonic() - start
    record["lifecycle"] = asdict(lifecycle)
    record["result"] = dict(result, snapshot_id=getattr(snapshot, "id", None), side=request.side,
                            revision_sha=snapshot.revision(request.side) if snapshot else None,
                            authority="context_only")
    if not (record["attempted"] or record.get("reused")):
        record["lifecycle"]["delivery"] = "not_applicable"
    packets = getattr(tools, "navigation_packets", None)
    if packets is None:
        tools.navigation_packets = packets = {}
    packets[record["id"]] = _packet_identity(record)
    if not model_directed and request.tool == 'find_contracts':
        tools.optional_contract_ids = getattr(tools, 'optional_contract_ids', set())
        tools.optional_contract_ids.add(record['id'])
    return record


def _packet_identity(entry):
    return json.dumps({key: entry[key] for key in ("id", "question", "request", "result")}, sort_keys=True)


def _navigation_entries(prompt):
    _, separator, package = prompt.partition("\nPACKAGE\n")
    if not separator:
        return []
    try:
        parsed = json.loads(package)
    except ValueError:
        return []
    entries = parsed.get("source_results") if isinstance(parsed, dict) else None
    return [entry for entry in entries if isinstance(entry, dict)] if isinstance(entries, list) else []


def navigation_feedback_in_prompt(prompt, entry):
    """Check the submitted entry as a whole, including revision and source bytes."""
    expected = _packet_identity(entry)
    return any(json.dumps(row, sort_keys=True) == expected for row in _navigation_entries(prompt))


def mark_navigation_delivery(tools, calls, prompt, stage, *, delivered=True, reason=""):
    """Bind packing and confirmed delivery to the exact registered packet."""
    registered = getattr(tools, "navigation_packets", {})
    wire = {entry.get("id") for entry in _navigation_entries(prompt)
            if isinstance(entry.get("id"), str)
            and registered.get(entry["id"]) == json.dumps(entry, sort_keys=True)}
    for entry in calls:
        if entry["id"] not in wire or registered[entry["id"]] != _packet_identity(entry):
            continue
        lifecycle = entry["lifecycle"]
        if "packed" not in lifecycle["states"]:
            lifecycle["states"].append("packed")
        if not delivered:
            if lifecycle["delivery"] != "delivered":
                lifecycle["delivery_reason"] = reason
            continue
        if "delivered" not in lifecycle["states"]:
            lifecycle["states"].append("delivered")
        lifecycle.update(delivery="delivered", delivery_reason="")
        entry["delivered"] = True
        stages = entry.setdefault("delivered_to", [])
        if stage not in stages:
            stages.append(stage)


def finalize_navigation(tools, calls):
    """Attribute missing delivery independently of whether the lookup succeeded."""
    omissions = {
        row["id"]: row["reason"]
        for packet in getattr(tools, "context_packing", ())
        for row in packet.get("omissions", ())
        if row.get("field") == "source_results" and "id" in row
    }
    packed = {entry_id for packet in getattr(tools, "context_packing", ())
              for entry_id in packet.get("packed_navigation", ())}
    for entry in calls:
        lifecycle = entry.get("lifecycle")
        if lifecycle is None or lifecycle["delivery"] not in {"pending", "not_delivered"}:
            continue
        if entry["id"] in packed and "packed" not in lifecycle["states"]:
            lifecycle["states"].append("packed")
        lifecycle["delivery"] = ("captured_not_delivered" if "captured" in lifecycle["states"]
                                 else "not_delivered")
        lifecycle["delivery_reason"] = (lifecycle["delivery_reason"] or omissions.get(entry["id"])
                                         or "no_successful_followup")
