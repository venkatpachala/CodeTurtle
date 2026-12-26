"""Bundle tool adapter that never falls back to mutable checkout content."""
from __future__ import annotations

import re
import json
from pathlib import PurePosixPath

from core.agent.tools import BundleTools
from core.input.snapshot import GitSnapshotProvider, InputError, ReviewSnapshot
from core.pr_facts import normalize_path


class SnapshotBundleTools(BundleTools):
    supports_scoped_source = True
    def __init__(self, bundle, *, index, provider: GitSnapshotProvider, snapshot: ReviewSnapshot, impact=None):
        super().__init__(bundle, index=index)
        self.provider = provider
        self.snapshot = snapshot
        self.source_observations = {}
        self.evidence_view = None
        self.context_obligations = {}
        from core.input.impact import SnapshotImpactIndex
        self.impact = impact or SnapshotImpactIndex(provider, snapshot, bundle.paths)

    def record_context(self, operation, result, *, side='head', **scope):
        from core.review.context_health import request_outcome
        row = request_outcome(self.snapshot, operation, result, side=side, bundle_id=self.bundle.id, **scope)
        self.context_obligations[(row['id'], row['status'], row['reason'])] = row

    def read_source(self, path: str, *, symbol: str = '', side: str = 'head', anchor: int | None = None) -> dict:
        result = self._read_source(path, symbol=symbol, side=side, anchor=anchor)
        self.record_context('read_source', result, side=side, path=path, symbol=symbol, anchor=anchor)
        return result

    def _read_source(self, path: str, *, symbol: str = "", side: str = "head", anchor: int | None = None) -> dict:
        resolved = self._in_bundle(path)
        if not resolved:
            return {"error": "outside_bundle", "status": "denied"}
        if side not in {"base", "head"}:
            return {"error": "invalid_revision_side", "status": "denied"}
        try:
            source = self.provider.read(self.snapshot, resolved, side)
        except InputError as exc:
            return {"error": str(exc), "status": "error"}
        lines = source.content.decode("utf-8", errors="replace").splitlines()
        starts = [int(unit.get("start_line", 1) if isinstance(unit, dict) else getattr(unit, "start_line", 1))
                  for unit in self.bundle.units
                  if normalize_path(unit.get("path", "") if isinstance(unit, dict) else getattr(unit, "path", "")) == resolved]
        if side == "base" and self.index is not None:
            starts = [int(h.old_start) for h in self.index.hunks_for(resolved) if h.old_start > 0]
        from core.input.excerpts import capture_excerpt
        # Local operation capture is independent of final prompt admission.
        # Prefer an exact function to clipping a large containing module.
        adaptive = bool(symbol and getattr(getattr(self.impact,'budget',None),'ceilings',()))
        excerpt = capture_excerpt("\n".join(lines), resolved, symbol=symbol,
                                  anchor=max(1, anchor or min(starts or [1])), max_lines=300 if adaptive else 100, max_chars=8500 if adaptive else 4000,
                                  prefer_symbol=adaptive)
        # Split only at actual statement boundaries; every fragment retains its
        # physical range. All fragments share the original capture allowance.
        fragments=excerpt.fragments or ((excerpt.start_line,excerpt.start_line+len(excerpt.text.splitlines())-1,excerpt.text),)
        admitted=[];numbered=[];used=0;fragment_omitted=False
        for first,last,body in sorted(fragments,key=lambda f:(not f[0]<=max(1,anchor or min(starts or [1]))<=f[1],f[0])):
            rendered="\n".join(f"{i}: {line}" for i,line in enumerate(body.splitlines(),first))
            if used+len(rendered)+(1 if numbered else 0)>(12000 if adaptive else 5000):
                fragment_omitted=True;continue
            admitted.append((first,last,body));numbered.append(rendered);used+=len(rendered)+(1 if len(numbered)>1 else 0)
        observations=[]
        fragment_budget=None
        if excerpt.fragments:
            from core.review.context_selection import ensure_retrieval
            fragment_budget=getattr(ensure_retrieval(self),'budget',None)
        try:
            source.content.decode('utf-8')
        except UnicodeDecodeError:
            pass
        else:
            import hashlib
            from core.domain.observations import SourceObservation, observation_id
            for first,last,body in admitted:
                status='success' if excerpt.complete and not excerpt.unresolved_dependencies and not fragment_omitted else 'truncated'
                observation=SourceObservation(id=observation_id(self.snapshot.id,side,resolved,body,status,
                    start_line=first,scope=excerpt.scope,symbol=excerpt.symbol),snapshot_id=self.snapshot.id,
                    revision_sha=source.revision_sha,revision_side=side,path=resolved,status=status,text=body,
                    start_line=first,end_line=last,file_sha256=source.content_sha256,
                    excerpt_sha256=hashlib.sha256(body.encode()).hexdigest(),scope=excerpt.scope,scope_symbol=excerpt.symbol,
                    detail=('Complete lexical function scope; other module source omitted. Runtime monkey-patching and external caller contracts are not established.'
                        if status=='success' and excerpt.scope=='python_function' else
                        '; '.join(excerpt.unresolved_dependencies) or 'source exceeded shared character or per-file line budget' if status=='truncated' else ''),
                    unresolved_dependencies=excerpt.unresolved_dependencies)
                if excerpt.fragments and (fragment_budget is None or not fragment_budget.admit(
                        (self.snapshot.id,side,resolved,first,last,source.content_sha256),len(body),
                        len(json.dumps(observation.model_dump(mode='json'))))):
                    fragment_omitted=True
                    continue
                self.source_observations[observation.id]=observation
                if self.evidence_view is not None:self.evidence_view.register((observation,))
                observations.append(observation.model_dump(mode='json'))
        if excerpt.fragments:
            allowed={(o['start_line'],o['end_line']) for o in observations}
            admitted=[f for f in admitted if f[:2] in allowed]
            numbered=["\n".join(f"{i}: {line}" for i,line in enumerate(body.splitlines(),first))
                      for first,last,body in admitted]
        text="\n".join(numbered)
        truncated=not excerpt.complete or bool(excerpt.unresolved_dependencies) or fragment_omitted
        return {"path": resolved, "text": text, "source": "git_snapshot",
                "side": side,
                "snapshot_id": self.snapshot.id, "revision_sha": source.revision_sha,
                "content_sha256": source.content_sha256, "truncated": truncated,
                "scope": excerpt.scope, "scope_symbol": excerpt.symbol,
                "start_line": None if excerpt.fragments else excerpt.start_line,
                "end_line": None if excerpt.fragments else excerpt.start_line + len(text.splitlines()) - 1,
                "unresolved_dependencies": list(excerpt.unresolved_dependencies),
                **({"fragments":observations,"fragment_omitted":fragment_omitted,
                    "source_ranges":[{"start_line":first,"end_line":last} for first,last,_ in admitted]}
                   if excerpt.fragments else {}),
                "limitations": ["Completeness refers only to the declared source scope; runtime contracts may require more context."],
                "status": "truncated" if truncated else "success"}

    def _graph_leads(self, symbol: str, kind: str, *, side='head', path='', lexical_symbol='', providers='both', capture_previews=True, selector=None, selection_id='') -> dict:
        if (side != 'head' or path) and not hasattr(self.impact, 'query'):
            from core.review.context_selection import ensure_retrieval
            ensure_retrieval(self)
        if hasattr(self.impact, 'query'):
            from core.repository_knowledge.snapshot_graph import SnapshotLeadRetrieval
            kwargs = dict(kind=kind, side=side, path=path)
            if isinstance(self.impact, SnapshotLeadRetrieval):
                kwargs['lexical_symbol'] = lexical_symbol
                kwargs['providers'] = providers
                kwargs.update(capture_previews=capture_previews,selector=selector,selection_id=selection_id)
            result = self.impact.query(symbol, **kwargs)
            selected = [self.impact.observations[h["observation_id"]] for h in result.get("matches", ())
                        if h.get("observation_id") in self.impact.observations]
            self.source_observations.update({obs.id: obs for obs in selected})
            if self.evidence_view is not None:
                self.evidence_view.register(selected)
            self.record_context(kind, result, symbol=symbol, side=side, path=path)
            return result
        result = self._search_repository(symbol, tests_only=kind == 'tests')
        self.record_context(kind, result, symbol=symbol, side=side, path=path)
        return result

    def graph_node(self, symbol: str, *, side='head', path='') -> dict:
        return self._graph_leads(symbol, 'node', side=side, path=path)

    def graph_callers(self, symbol: str, *, side='head', path='') -> dict:
        from core.graphctx.symbols import is_valid_symbol
        return self._graph_leads(symbol, 'callers', side=side, path=path) if is_valid_symbol(symbol) else {'error':'invalid_symbol'}

    def graph_callees(self, symbol: str, *, side='head', path='') -> dict:
        from core.graphctx.symbols import is_valid_symbol
        return self._graph_leads(symbol, 'callees', side=side, path=path) if is_valid_symbol(symbol) else {'error':'invalid_symbol'}

    def graph_tests(self, symbol: str, *, side='head', path='') -> dict:
        from core.graphctx.symbols import is_valid_symbol
        return self._graph_leads(symbol, 'tests', side=side, path=path) if is_valid_symbol(symbol) else {'error':'invalid_symbol'}

    def dispatch(self, payload):
        name = str((payload or {}).get('tool') or '')
        if name in {'graph_node','graph_callers','graph_callees','graph_tests'}:
            return getattr(self,name)(str(payload.get('symbol') or payload.get('label') or ''),
                                      side=str(payload.get('side') or 'head'),path=str(payload.get('path') or ''))
        return super().dispatch(payload)

    def callee_contract(self, symbol: str) -> dict:
        result = self._callee_contract(symbol)
        self.record_context('callee_contract', result, symbol=symbol)
        return result

    def _callee_contract(self, symbol: str) -> dict:
        if "." not in symbol:
            return {"error": "invalid_symbol", "status": "denied"}
        receiver, method = symbol.rsplit(".", 1)
        if not re.fullmatch(r"[A-Z]\w*(?:::[A-Z]\w*)*", receiver) or not re.fullmatch(r"[a-z_]\w*[!?=]?", method):
            return {"error": "invalid_symbol", "status": "denied"}
        stem = re.sub(r"(?<!^)(?=[A-Z])", "_", receiver.split("::")[-1]).lower() + ".rb"
        try:
            matches = [p for p in self.provider.paths(self.snapshot) if PurePosixPath(p).name == stem
                       and not set(PurePosixPath(p).parts) & {"vendor", "node_modules", "tmp"}]
            if len(matches) != 1:
                return {"error": "ambiguous_or_missing_callee", "status": "denied"}
            path = matches[0]
            source = self.provider.read(self.snapshot, path)
        except InputError:
            return {"error": "callee_source_unavailable", "status": "error"}
        lines = source.content.decode("utf-8", errors="replace").splitlines()
        names = {method, "optimize"}
        if method in {"downsize", "resize"}:
            names.update({"downsize_instructions_animated", "resize_instructions_animated"})
        starts = [n for n, line in enumerate(lines)
                  if any(re.match(rf"\s*def\s+self\.{re.escape(name)}\b", line) for name in names)]
        if not starts:
            return {"error": "callee_not_found", "status": "empty"}
        numbers = sorted({n for start in starts[:4] for n in range(start, min(start + 16, len(lines)))})
        text = "\n".join(f"{n+1}: {lines[n]}" for n in numbers)
        return {"symbol": symbol, "path": path, "text": text[:3500], "source": "snapshot_callee_contract",
                "snapshot_id": self.snapshot.id, "revision_sha": source.revision_sha,
                "content_sha256": source.content_sha256, "truncated": True, "status": "truncated",
                "limitations": ["Bounded Ruby method excerpts; not a resolved dispatch proof."]}

    def _search_repository(self, symbol: str, *, tests_only: bool) -> dict:
        return self.impact.search(symbol, tests_only=tests_only)
