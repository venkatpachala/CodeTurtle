"""Change-directed source questions. No semantic verdict or replacement call resolver."""
from __future__ import annotations

import ast
from contextlib import nullcontext
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import PurePosixPath

from core.input.snapshot import InputError
from core.repository_knowledge.graph_artifacts import GraphUnavailable, check_deadline
from core.domain.observations import SourceObservation, observation_id
from core.repository_knowledge.snapshot_graph import (
    SnapshotLeadRetrieval, definitions, initializer_owner, relationship_anchors_source,
)
from core.review.admission import get


@dataclass(frozen=True)
class ContextQuestion:
    snapshot_id: str
    revision_sha: str
    unit_id: str
    path: str
    symbol: str
    side: str
    relation: str
    role: str
    reason: str
    call_span: tuple[int, int] = ()
    callee: str = ''

    def __post_init__(self):
        object.__setattr__(self,'call_span',tuple(self.call_span))
        if self.side not in {'head','base'} or len(self.call_span) not in {0,2}:
            raise ValueError('invalid context question')
        if self.call_span and (any(type(n) is not int or n<1 for n in self.call_span) or self.call_span[1]<self.call_span[0]):
            raise ValueError('invalid changed call span')

    @property
    def id(self):
        return 'CQ-' + hashlib.sha256(json.dumps(asdict(self),sort_keys=True).encode()).hexdigest()[:24]

    def record(self):
        return json.loads(json.dumps(asdict(self) | {'id':self.id}))


def changed_lines(unit, index):
    selected = [h for h in index.hunks_for(get(unit,'path')) if h.new_start == get(unit,'start_line',1)] if index else []
    lines = {'base':set(),'head':set()}
    for h in selected:
        old,new = h.old_start,h.new_start
        for text in h.body.splitlines():
            if text.startswith('\\'):
                continue
            if text.startswith('-'):
                lines['base'].add(old);old+=1
            elif text.startswith('+'):
                lines['head'].add(new);new+=1
            else:
                old+=1;new+=1
    return lines


def plan_context_questions(units, change_context, *, snapshot, index):
    if isinstance(change_context,dict) and change_context.get('snapshot_id')!=snapshot.id:
        raise ValueError('structural context snapshot mismatch')
    changes = change_context.get('changes',[]) if isinstance(change_context,dict) else [c.model_dump() for c in change_context.changes]
    questions=[]
    for unit in units:
        path,uid=get(unit,'path'),get(unit,'id')
        touched=changed_lines(unit,index)
        owners=[]
        for change in changes:
            if change['path']!=path:
                continue
            for side in ('head','base'):
                first,last=change.get(side+'_line'),change.get(side+'_end_line')
                if first is None or last is None:
                    continue
                declarations = change.get(side + '_declarations', ())
                relevant=[n for n in touched[side] if first<=n<=last or any(a <= n <= b for a,b in declarations)]
                if not relevant and not any(touched.values()) and first<=get(unit,'end_line',get(unit,'start_line',1)) and last>=get(unit,'start_line',1):
                    relevant=[first]
                for line in relevant:
                    nested=[c for c in changes if c['path']==path and c.get(side+'_line') is not None and c.get(side+'_end_line') is not None
                            and (c[side+'_line']<=line<=c[side+'_end_line'] or
                                 any(a <= line <= b for a,b in c.get(side+'_declarations', ()))) and (c[side+'_line'],c[side+'_end_line'])!=(first,last)
                            and first<=c[side+'_line'] and c[side+'_end_line']<=last]
                    if not nested:
                        owners.append(change);break
        unique={c['symbol']:c for c in owners}
        for change in unique.values():
            symbol=change['symbol']
            if change.get('signature_changed') or change.get('base_declarations') or change.get('head_declarations') or change['status'] in {'added','removed'}:
                sides=('base',) if change['status']=='removed' else ('head',) if change['status']=='added' else ('head','base')
                for side in sides:
                    questions.append(ContextQuestion(snapshot.id,snapshot.revision(side),uid,path,symbol,side,'callers','caller_contract','signature_or_definition_compatibility'))
            calls=change.get('changed_calls',())
            for side,first,last,callee in calls:
                if touched[side] and not any(first<=n<=last for n in touched[side]):
                    continue
                questions.append(ContextQuestion(snapshot.id,snapshot.revision(side),uid,path,symbol,side,'callees','callee_contract',
                    'changed_invocation', (first,last),callee))
            # A body-only edit has no signature lead. Callers are still required
            # context. They are planned after callee questions so a shared
            # four-query budget spends on the changed call first.
            if change['status']=='modified' and not change.get('signature_changed') and not (change.get('base_declarations') or change.get('head_declarations')):
                for side in ('head','base'):
                    questions.append(ContextQuestion(snapshot.id,snapshot.revision(side),uid,path,symbol,side,'callers','caller_contract','body_change_caller_contract'))
        if not any(q.unit_id==uid for q in questions):
            seed=next(iter(unique),'')
            questions.append(ContextQuestion(snapshot.id,snapshot.revision('head'),uid,path,seed,'head','none','unsupported_change_context','no_supported_change_rule'))
    return tuple({q.id:q for q in questions}.values())


def ensure_retrieval(tools):
    if not isinstance(tools.impact,SnapshotLeadRetrieval):
        # Production disabled mode uses the same admission as optional graph mode.
        # Existing injected route spies remain injectable for low-level adapter tests.
        from core.input.impact import SnapshotImpactIndex
        if isinstance(tools.impact,SnapshotImpactIndex):
            tools.impact=SnapshotLeadRetrieval(tools.provider,tools.snapshot,changed_paths=tools.bundle.paths)
    return tools.impact


def _module(path):
    parts=list(PurePosixPath(path).with_suffix('').parts)
    if parts and parts[0]=='src':parts=parts[1:]
    if parts and parts[-1]=='__init__':parts=parts[:-1]
    return '.'.join(parts)


def _imports(tree,path):
    bindings={}
    def add(name, value):
        if name in bindings and bindings[name] != value:
            bindings[name] = (None, None)
        else:
            bindings[name] = value

    for node in tree.body:
        if isinstance(node,ast.ImportFrom):
            parent=_module(path).split('.') if path.endswith('/__init__.py') else _module(path).split('.')[:-1]
            if node.level:
                if node.level>len(parent)+1:
                    continue
                parent=parent[:len(parent)-node.level+1]
                module='.'.join([*parent,*((node.module or '').split('.') if node.module else [])])
            else:module=node.module or ''
            for alias in node.names:
                if alias.name!='*':add(alias.asname or alias.name,(module,alias.name))
        elif isinstance(node,ast.Import):
            for alias in node.names:add(alias.asname or alias.name,(alias.name,''))
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and node.name in bindings:
            bindings[node.name]=(None,None)
        if isinstance(node,(ast.Assign,ast.AnnAssign,ast.AugAssign)):
            for bound in ast.walk(node):
                if isinstance(bound,ast.Name) and isinstance(bound.ctx,ast.Store):bindings[bound.id]=(None,None)
        if isinstance(node,(ast.If,ast.For,ast.AsyncFor,ast.While,ast.Try,ast.TryStar,ast.With,ast.AsyncWith,ast.Match)):
            # Conditional module bindings are uncertain; do not choose a branch.
            for bound in ast.walk(node):
                if isinstance(bound,ast.Name) and isinstance(bound.ctx,ast.Store):bindings[bound.id]=(None,None)
                if isinstance(bound,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):bindings[bound.name]=(None,None)
                if isinstance(bound,(ast.Import,ast.ImportFrom)):
                    for alias in bound.names:bindings[alias.asname or alias.name.split('.')[0]]=(None,None)
                if isinstance(bound,(ast.ExceptHandler,ast.MatchAs,ast.MatchStar)) and bound.name:bindings[bound.name]=(None,None)
                if isinstance(bound,ast.MatchMapping) and bound.rest:bindings[bound.rest]=(None,None)
    return bindings


def _function(tree,name):
    from core.intelligence.python_symbols import definitions_by_name
    runtime, _ = definitions_by_name(tree)
    return runtime.get(name, [])


def _call_name(node):
    if isinstance(node,ast.Name):return node.id
    if isinstance(node,ast.Attribute):
        root=_call_name(node.value)
        return root+'.'+node.attr if root else ''
    return ''


def _refers(callname, caller_path, caller_tree, target_path, target_symbol, bindings=None):
    """Narrow syntactic relevance filter, not a runtime dispatch resolver."""
    imports=_imports(caller_tree,caller_path) if bindings is None else bindings
    first,*tail=callname.split('.')
    if first in imports:
        module,name=imports[first]
        return module==_module(target_path) and '.'.join(([name] if name else [])+tail)==target_symbol
    return caller_path==target_path and callname==target_symbol


def _same_class_receiver(callname, tree, scope, path, target_path, symbol):
    if path != target_path or '.' not in symbol or not isinstance(scope,(ast.FunctionDef,ast.AsyncFunctionDef)) or scope.decorator_list:
        return False
    args=[*scope.args.posonlyargs,*scope.args.args]
    if not args or callname != args[0].arg+'.'+symbol.rsplit('.',1)[-1]:return False
    receiver=args[0].arg
    if any(isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store) and n.id==receiver for n in ast.walk(scope)):return False
    owner=symbol.rsplit('.',1)[0]
    classes=_function(tree,owner)
    return len(classes)==1 and isinstance(classes[0],ast.ClassDef) and scope in classes[0].body


def _shadowed(owner, name):
    if not isinstance(owner,(ast.FunctionDef,ast.AsyncFunctionDef)):
        return False
    parameters=[*owner.args.posonlyargs,*owner.args.args,*owner.args.kwonlyargs]
    if owner.args.vararg:parameters.append(owner.args.vararg)
    if owner.args.kwarg:parameters.append(owner.args.kwarg)
    if name in {p.arg for p in parameters}:return True
    for node in ast.walk(owner):
        if isinstance(node,ast.Name) and isinstance(node.ctx,ast.Store) and node.id==name:return True
        if node is not owner and isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and node.name==name:return True
        if isinstance(node,(ast.Import,ast.ImportFrom)) and any((a.asname or a.name.split('.')[0])==name for a in node.names):return True
        if isinstance(node,ast.ExceptHandler) and node.name==name:return True
        if isinstance(node,(ast.MatchAs,ast.MatchStar)) and node.name==name:return True
        if isinstance(node,ast.MatchMapping) and node.rest==name:return True
    return False


def _constructor_member(call, scope, tree, path, target_path, symbol):
    """Declared source relation only; never runtime dispatch proof."""
    if '.' not in symbol or not isinstance(call.func,ast.Attribute) or not isinstance(call.func.value,ast.Name):return False
    cls,method=symbol.rsplit('.',1)
    if call.func.attr!=method or not isinstance(scope,(ast.FunctionDef,ast.AsyncFunctionDef)):return False
    if any(isinstance(n,(ast.Global,ast.Nonlocal)) for n in ast.walk(scope)):return False
    args=[*scope.args.posonlyargs,*scope.args.args,*scope.args.kwonlyargs]
    if scope.args.vararg:args.append(scope.args.vararg)
    if scope.args.kwarg:args.append(scope.args.kwarg)
    name=call.func.value.id
    before=call.lineno
    for depth in range(2):
        if name in {a.arg for a in args}:return False
        writes=[n for n in ast.walk(scope) if isinstance(n,ast.Name) and n.id==name and isinstance(n.ctx,(ast.Store,ast.Del))]
        assignments=[n for n in scope.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id==name and n.lineno<before]
        if len(writes)!=1 or len(assignments)!=1:return False
        import copy
        remainder=copy.copy(scope)
        remainder.body=[n for n in scope.body if n is not assignments[0]]
        if _shadowed(remainder,name):return False
        if any(isinstance(n,(ast.Import,ast.ImportFrom)) or (isinstance(n,ast.Attribute) and isinstance(n.ctx,(ast.Store,ast.Del)) and _call_name(n).split('.')[0]==name) or (isinstance(n,ast.Call) and _call_name(n.func) in {'setattr','delattr'}) for n in ast.walk(scope)):return False
        value=assignments[0].value
        if isinstance(value,ast.Name) and depth==0:
            before=assignments[0].lineno
            name=value.id
            continue
        if not isinstance(value,ast.Call):return False
        ctor=_call_name(value.func)
        if not ctor or _shadowed(scope,ctor.split('.')[0]):return False
        return _refers(ctor,path,tree,target_path,cls)
    return False


def _read(tools,path,side,retrieval):
    budget=getattr(retrieval,'budget',None)
    with budget.active('retrieval') if budget else nullcontext():
        deadline=budget.deadline() if budget else None
        check_deadline(deadline)
        source=tools.provider.read(tools.snapshot,path,side)
        check_deadline(deadline)
        return source


def schedule_questions(questions):
    """Stable round-robin over supported active owners; no future-unit prefetch."""
    buckets={};unsupported=[]
    for q in questions:
        if q.relation=='none' or q.callee=='<dynamic>':unsupported.append(q);continue
        buckets.setdefault((q.unit_id,q.path,q.symbol),[]).append(q)
    # Production contract questions before test/builtin fan-out; breadth remains stable.
    def priority(q):
        test=any(part in {'test','tests'} for part in q.path.split('/')) or q.path.rsplit('/',1)[-1].startswith('test_')
        return (test,q.relation!='callers',q.side!='head')
    for rows in buckets.values():rows.sort(key=priority)
    buckets=dict(sorted(buckets.items(),key=lambda item:priority(item[1][0])))
    result=[]
    for tests in (False,True):
        group=[rows for rows in buckets.values() if priority(rows[0])[0] == tests]
        for depth in range(max((len(rows) for rows in group),default=0)):
            result.extend(rows[depth] for rows in group if depth<len(rows))
    return result+unsupported


def _reusable_source(tools,retrieval,path,side,first,last,source):
    """Exact canonical range reuse only after caller validates the evidence role."""
    if source is None:return None
    from core.repository_knowledge.graph_artifacts import relative_path
    relative_path(path)
    body=source.content.decode('utf-8');lines=body.splitlines()
    if (source.snapshot_id!=tools.snapshot.id or source.side!=side or source.revision_sha!=tools.snapshot.revision(side)
            or hashlib.sha256(source.content).hexdigest()!=source.content_sha256 or not 1<=first<=last<=len(lines)):
        return None
    text='\n'.join(lines[first-1:last])
    if last-first>=100 or len(text)>4000:return None
    for obs in retrieval.observations.values():
        if (obs.snapshot_id==tools.snapshot.id and obs.revision_side==side and obs.revision_sha==source.revision_sha
                and obs.path==path and obs.start_line==first and obs.end_line==last
                and obs.file_sha256==source.content_sha256 and obs.text==text
                and obs.excerpt_sha256==hashlib.sha256(text.encode()).hexdigest()
                and obs.scope=='window' and obs.status=='truncated'
                and obs.id==observation_id(tools.snapshot.id,side,path,text,'truncated',start_line=first,scope='window')):
            return obs
    return None


def _source_window(tools,path,side,first,last,source):
    try:
        body=source.content.decode('utf-8')
    except UnicodeError:
        return None
    lines=body.splitlines()
    if (source.snapshot_id!=tools.snapshot.id or source.side!=side or source.revision_sha!=tools.snapshot.revision(side)
            or hashlib.sha256(source.content).hexdigest()!=source.content_sha256 or not 1<=first<=last<=len(lines)):
        return None
    text='\n'.join(lines[first-1:last])
    if last-first>=100 or len(text)>4000:return None
    return lines,text


def _upward_extension(tools,path,side,first,last,retrieval,source):
    """Admit only the lines above an already stored window. Downward growth still reserves.

    A graph hit on the call line stores line±1. That window ends on the caller
    and omits a binding import above it. Paying a second query for that prefix
    crowded out the last admitted witness. A lexical window that still has to
    grow downward is not this case.
    """
    budget=getattr(retrieval,'budget',None)
    if budget is None or source is None:return None
    window=_source_window(tools,path,side,first,last,source)
    if window is None:return None
    lines,text=window
    prior=None
    for obs in retrieval.observations.values():
        if not (obs.snapshot_id==tools.snapshot.id and obs.revision_side==side and obs.revision_sha==source.revision_sha
                and obs.path==path and obs.file_sha256==source.content_sha256 and obs.end_line==last
                and first<obs.start_line<=last and obs.scope=='window' and obs.status=='truncated'):
            continue
        prior_text='\n'.join(lines[obs.start_line-1:obs.end_line])
        if (obs.text!=prior_text or obs.excerpt_sha256!=hashlib.sha256(prior_text.encode()).hexdigest()
                or obs.id!=observation_id(tools.snapshot.id,side,path,prior_text,'truncated',start_line=obs.start_line,scope='window')):
            continue
        if prior is None or obs.start_line<prior.start_line:prior=obs
    if prior is None:return None
    extra=len(text)-len(prior.text)
    if extra<0:return None
    obs=SourceObservation(id=observation_id(tools.snapshot.id,side,path,text,'truncated',start_line=first,scope='window'),
        snapshot_id=tools.snapshot.id,revision_sha=source.revision_sha,revision_side=side,path=path,status='truncated',
        start_line=first,end_line=last,text=text,file_sha256=source.content_sha256,
        excerpt_sha256=hashlib.sha256(text.encode()).hexdigest(),scope='window',
        detail='Bounded source window selected by optional contextual retrieval; relationship not semantic proof.')
    if not budget.admit((tools.snapshot.id,side,path,first,last,source.content_sha256),extra,len(json.dumps(obs.model_dump(mode='json')))):
        return None,'clipped'
    tools.source_observations[obs.id]=obs
    retrieval.observations[obs.id]=obs
    if tools.evidence_view is not None:tools.evidence_view.register((obs,))
    return obs,'fulfilled'


def _capture(tools,path,side,first,last,retrieval,source=None):
    from core.repository_knowledge.graph_artifacts import relative_path
    relative_path(path)
    budget=getattr(retrieval,'budget',None)
    reused=_reusable_source(tools,retrieval,path,side,first,last,source)
    if reused is not None:
        # Role references still consume serialized admission; source bytes were already charged.
        if budget is None or not budget.admit((tools.snapshot.id,side,path,first,last,source.content_sha256),0,len(json.dumps({'observation_ref':reused.id}))):return None,'clipped'
        tools.source_observations[reused.id]=reused
        if tools.evidence_view is not None:tools.evidence_view.register((reused,))
        return reused,'reused'
    extended=_upward_extension(tools,path,side,first,last,retrieval,source)
    if extended is not None:return extended
    if budget is None or not budget.reserve():return None,'deferred'
    source=_read(tools,path,side,retrieval)
    return capture_window(tools, path, side, first, last, retrieval, source)


def capture_window(tools, path, side, first, last, retrieval, source):
    """Register a bounded window after the caller has reserved a query."""
    budget = retrieval.budget
    if source.path != path:
        return None, 'unavailable'
    body=source.content.decode('utf-8');lines=body.splitlines()
    if (source.snapshot_id!=tools.snapshot.id or source.side!=side or source.revision_sha!=tools.snapshot.revision(side)
            or hashlib.sha256(source.content).hexdigest()!=source.content_sha256 or not 1<=first<=last<=len(lines)):
        return None,'unavailable'
    text='\n'.join(lines[first-1:last])
    if last-first>=100 or len(text)>4000:return None,'clipped'
    obs=SourceObservation(id=observation_id(tools.snapshot.id,side,path,text,'truncated',start_line=first,scope='window'),
        snapshot_id=tools.snapshot.id,revision_sha=source.revision_sha,revision_side=side,path=path,status='truncated',
        start_line=first,end_line=last,text=text,file_sha256=source.content_sha256,
        excerpt_sha256=hashlib.sha256(text.encode()).hexdigest(),scope='window',
        detail='Bounded source window selected by optional contextual retrieval; relationship not semantic proof.')
    packet=obs.model_dump(mode='json')
    if not budget.admit((tools.snapshot.id,side,path,first,last,source.content_sha256),len(text),len(json.dumps(packet))):return None,'clipped'
    tools.source_observations[obs.id]=obs
    retrieval.observations[obs.id]=obs
    if tools.evidence_view is not None:tools.evidence_view.register((obs,))
    return obs,'fulfilled'


def _caller_span(tree, path, source_text, scope, call):
    """Keep a module import that binds the callee when the contiguous span fits.

    The function window alone hides `from api import greet`. The limit is the
    existing 100-line and 4,000-character capture, not a new budget.
    """
    start, end = scope.lineno, scope.end_lineno
    callname = _call_name(call.func)
    root = callname.split('.')[0] if callname else ''
    imports = _imports(tree, path)
    roots = {root}
    if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
        start = min([start, *(d.lineno for d in scope.decorator_list)])
        # Include the binding for a constructor or callback, not only the invoked factory.
        roots.update(n.id for n in ast.walk(scope)
                     if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load))
    roots = {r for r in roots if r in imports and imports[r][0] is not None}
    if not roots:
        return start, end
    for node in tree.body:
        bound = False
        if isinstance(node, ast.ImportFrom):
            bound = any((alias.asname or alias.name) in roots for alias in node.names)
        elif isinstance(node, ast.Import):
            bound = any((alias.asname or alias.name.split('.')[0]) in roots for alias in node.names)
        if bound and node.lineno < start:
            lines = source_text.splitlines()
            text = '\n'.join(lines[node.lineno-1:end])
            if end - node.lineno < 100 and len(text) <= 4000:
                start = node.lineno
                break
    return start, end


def source_origins(result, path, first, last, relation):
    """Keep graph origin when lexical navigation resolves the same source."""
    origins = []
    artifact_ids = result.get('artifact_ids', (result.get('artifact_id'),))
    for hit in result.get('matches', ()):
        for edge in hit.get('relationships', ()):
            artifact_id = edge.get('artifact_id')
            if (artifact_id and artifact_id in artifact_ids
                    and relationship_anchors_source(edge, relation, path, first, last)):
                item = {'provider': 'graph', 'artifact_id': artifact_id,
                        'relationship': edge, 'semantic_status': 'navigation_lead'}
                if item not in origins:
                    origins.append(item)
        if hit.get('path') == path and first <= hit.get('line', 0) <= last:
            for provider in ('lexical', 'native_python'):
                if provider in hit.get('origins', ()):
                    item = {'provider': provider, 'semantic_status': 'navigation_lead'}
                    if item not in origins:
                        origins.append(item)
    return origins[:16]


def _role_candidates(tools,q,result,owner_tree,retrieval,deadline):
    budget = getattr(retrieval, 'budget', None)
    with budget.active('retrieval') if budget else nullcontext():
        return _select_role_candidates(tools, q, result, owner_tree, retrieval,
                                       budget.deadline() if budget else deadline)


def _select_role_candidates(tools,q,result,owner_tree,retrieval,deadline):
    from core.intelligence.python_symbols import definitions_by_name
    from core.review.navigation import inherited_call
    from core.review.receiver_navigation import attribute_origin, receiver_hint

    owner_class = initializer_owner(owner_tree, q.symbol) if q.relation == 'callers' else None
    sources={}
    candidates=[]
    visited=set()
    for hit in result.get('matches',()):
        check_deadline(deadline)
        try:
            path,line=hit['path'],hit['line']
            if q.relation=='callers' and path in visited:continue
            visited.add(path)
            source=_read(tools,path,q.side,retrieval)
            sources[path]=source
            text = source.content.decode('utf-8')
            tree=ast.parse(text)
            if q.relation=='callers':
                bindings=_imports(tree,path)
                runtime, _ = definitions_by_name(tree)
                names = {node: name for name, nodes in runtime.items() for node in nodes}
                scopes=[f for f in ast.walk(tree) if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef))]
                for node in ast.walk(tree):
                    check_deadline(deadline)
                    if isinstance(node,ast.Call):
                        callee = _call_name(node.func)
                        class_call = bool(owner_class and _refers(callee, path, tree, q.path, owner_class, bindings))
                        owners=[]
                        for f in scopes:
                            check_deadline(deadline)
                            if f.lineno<=node.lineno<=node.end_lineno<=f.end_lineno:owners.append(f)
                        scope=min(owners,key=lambda f:f.end_lineno-f.lineno) if owners else node
                        receiver=_same_class_receiver(_call_name(node.func),tree,scope,path,q.path,q.symbol)
                        constructor=_constructor_member(node,scope,tree,path,q.path,q.symbol)
                        inherited = inherited_call(node,scope,tree,path,q.path,q.symbol)
                        constructor = constructor or inherited
                        callback=False
                        if node.args and isinstance(node.args[0],(ast.Name,ast.Attribute)) and _refers(callee,path,tree,'functools.py','partial',bindings):
                            callback=_refers(_call_name(node.args[0]),path,tree,q.path,q.symbol,bindings) and not _shadowed(scope,_call_name(node.args[0]).split('.')[0]) and not _shadowed(scope,callee.split('.')[0])
                        direct = class_call or _refers(callee,path,tree,q.path,q.symbol,bindings)
                        if direct and any(_shadowed(f,callee.split('.')[0]) for f in owners):
                            direct = class_call = False
                        hint = provenance = None
                        if not (direct or receiver or constructor or callback):
                            hint = receiver_hint(node, scope, tree, path, q.path, q.symbol,
                                                 refers=_refers, shadowed=_shadowed)
                            if hint is None or hint[1] == 'ambiguous':
                                provenance = attribute_origin(node, scope, tree, source, q.path, q.symbol, owner_tree)
                                if provenance:
                                    hint = ('attribute_origin', 'plausible_navigation_lead')
                            if hint is None:
                                continue
                        uncertain_decorator = False
                        if constructor:
                            target=_function(owner_tree,q.symbol);classes=_function(owner_tree,q.symbol.rsplit('.',1)[0])
                            cls=q.symbol.rsplit('.',1)[0]
                            if '.' in cls or cls in _imports(owner_tree,q.path) or len(target)!=1 or len(classes)!=1 or not isinstance(classes[0],ast.ClassDef) or classes[0].decorator_list or classes[0].keywords or any(not isinstance(b,ast.Name) or b.id!='object' for b in classes[0].bases) or any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name in {'__new__','__getattribute__','__getattr__'} for n in classes[0].body):continue
                            method=q.symbol.rsplit('.',1)[1]
                            module_mutation=any(isinstance(n,ast.Attribute) and isinstance(n.ctx,(ast.Store,ast.Del)) and _call_name(n).split('.')[0]==cls
                                for statement in owner_tree.body if not isinstance(statement,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)) for n in ast.walk(statement))
                            member_mutation=any(isinstance(n,ast.Attribute) and n.attr==method and isinstance(n.ctx,(ast.Store,ast.Del)) for n in ast.walk(classes[0]))
                            descriptor=any(_call_name(d)=='property' for d in target[0].decorator_list)
                            if module_mutation or member_mutation or descriptor:continue
                            uncertain_decorator = bool(target[0].decorator_list)
                        nav={'path':path,'side':q.side,'owner':names.get(scope,getattr(scope,'name','')),
                             'line':node.lineno,'relation':'callback_reference' if callback else 'inherited_member' if inherited else 'constructor_member' if constructor else 'syntactic_call','runtime_dispatch':'unestablished'}
                        if class_call:
                            # Navigation to a class invocation never proves initializer dispatch.
                            nav['relation'] = 'class_invocation'
                        if uncertain_decorator:
                            nav['binding_uncertainty'] = 'decorated_member'
                        if hint:
                            nav['relation'], nav['certainty'] = hint
                            nav['binding_uncertainty'] = 'receiver_dispatch_unresolved'
                        if provenance:
                            nav['receiver_path'] = provenance
                        rows=result.setdefault('source_navigation',[])
                        if nav not in rows and len(rows)<16:rows.append(nav)
                        first,last=_caller_span(tree,path,text,scope,node)
                        if provenance:
                            start = min(first, *provenance['lines'])
                            end = max(last, *provenance['lines'])
                            if end - start < 100 and len('\n'.join(text.splitlines()[start-1:end])) <= 4000:
                                first, last = start, end
                        if callback and isinstance(scope,(ast.FunctionDef,ast.AsyncFunctionDef)):
                            first=min([first,*(d.lineno for d in scope.decorator_list)])
                        candidates.append((path,first,last))
                        quality = result.setdefault('candidate_quality', {})
                        key = (path, first, last)
                        quality[key] = min(quality.get(key, 2), int(bool(hint or uncertain_decorator)))
            else:
                # Raw graph rows still describe the source call site, not target source.
                for edge in hit.get('relationships',()):
                    check_deadline(deadline)
                    if edge.get('source_path')==q.path and edge.get('source_symbol')==q.symbol and q.call_span[0]<=edge.get('line',0)<=q.call_span[1]:
                        target=edge.get('target_path');name=edge.get('target_symbol')
                        if not target or not name:continue
                        target_source=_read(tools,target,q.side,retrieval)
                        sources[target]=target_source
                        target_tree=ast.parse(target_source.content.decode('utf-8'))
                        ds=_function(target_tree,name)
                        if len(ds)==1 and _refers(q.callee,q.path,owner_tree,target,name):candidates.append((target,ds[0].lineno,ds[0].end_lineno))
                # Lexical definition is only relevant when direct import/local syntax
                # names that candidate. Unknown aliases/receivers stay unresolved.
                for name,first,last in definitions(source.content.decode('utf-8')):
                    check_deadline(deadline)
                    if (name==q.callee.split('.')[-1] and _refers(q.callee,q.path,owner_tree,path,name)
                            and [n.lineno for n in _function(tree,name)] == [first]):
                        candidates.append((path,first,last))
        except (InputError,ValueError,KeyError,TypeError,UnicodeError,SyntaxError,RecursionError):
            result['candidate_errors']=result.get('candidate_errors',0)+1
            continue
    candidates=list(dict.fromkeys(candidates))
    return candidates,sources


def _candidate_fits(candidate,sources):
    path,first,last=candidate
    return (last-first<100 and len('\n'.join(sources[path].content.decode('utf-8').splitlines()[first-1:last]))<=4000)


def rank_candidates(candidates,sources,tools,retrieval,side,quality=None):
    # Rank meaningful bindings ahead of ambiguous observations within fitting source.
    quality = quality or {}
    return sorted(candidates,key=lambda c:(not _candidate_fits(c,sources),
        quality.get(c, 0),
        _reusable_source(tools,retrieval,c[0],side,c[1],c[2],sources.get(c[0])) is None))


def conditional_fallback(retrieval):
    return True


def retrieve_context_questions(tools, questions):
    with getattr(ensure_retrieval(tools), '_lock', nullcontext()):
        return _retrieve_questions(tools, questions)


def _retrieve_questions(tools, questions):
    retrieval=ensure_retrieval(tools)
    records=getattr(tools,'context_questions',None)
    if records is None:tools.context_questions=records={}
    packets=[]
    budget=getattr(retrieval,'budget',None)
    for q in schedule_questions(questions):
        if q.id in records and records[q.id].get('attempted'):
            packets.append(records[q.id]);continue
        record={'question':q.record(),'lookup_status':'not_attempted','role_status':'unresolved','reason':q.reason,
                'observation_refs':[],'observations':[],'delivered_to':[],'attempted':True,
                'analytical_context':'unestablished','semantic_correctness':'not_verified'}
        records[q.id]=record
        try:
            deadline=budget.deadline() if budget else None
            if budget and budget.queries >= budget.max_queries-1 and getattr(budget, 'ceilings', ()):
                budget.expand('pending_' + q.role)
            if getattr(tools,'reserve_context_exploration',False) and budget and budget.queries>=budget.max_queries-1:
                record.update(role_status='deferred',reason='reserved_source_exploration');packets.append(record);continue
            if q.snapshot_id!=tools.snapshot.id or q.revision_sha!=tools.snapshot.revision(q.side):raise ValueError('foreign_question')
            if q.relation=='none' or q.callee=='<dynamic>':
                if q.relation=='none' and q.symbol and q.symbol!='<module>':
                    generic=tools._graph_leads(q.symbol,'callers',side=q.side,path=q.path)
                    record['lookup_status']=generic.get('status','unavailable')
                    record['generic_context']=generic
                record['reason']='unsupported_change_or_dynamic_call';packets.append(record);continue
            owner_source=_read(tools,q.path,q.side,retrieval)
            owner_tree=ast.parse(owner_source.content.decode('utf-8'))
            if len(_function(owner_tree,q.symbol))!=1:
                record.update(role_status='ambiguous',reason='seed_definition_ambiguous');packets.append(record);continue
            if q.relation=='callees' and not any(isinstance(n,ast.Call) and (n.lineno,n.end_lineno)==q.call_span and _call_name(n.func)==q.callee for n in ast.walk(_function(owner_tree,q.symbol)[0])):
                raise ValueError('call_site_mismatch')
            owner=_function(owner_tree,q.symbol)[0]
            enclosing=[n for n in ast.walk(owner_tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.lineno<=owner.lineno and owner.end_lineno<=n.end_lineno]
            if q.relation=='callees' and any(_shadowed(n,q.callee.split('.')[0]) for n in enclosing):
                record.update(role_status='ambiguous',reason='locally_shadowed_call_binding');packets.append(record);continue
            lexical=q.callee.split('.')[-1] if q.relation=='callees' else ''
            if q.relation == 'callers' and q.symbol.endswith('.__init__'):
                lexical = initializer_owner(owner_tree, q.symbol) or ''
            native=isinstance(retrieval,SnapshotLeadRetrieval)
            mode=('graph' if retrieval.graph is not None else 'lexical') if native and conditional_fallback(retrieval) else 'both'
            # When only one non-reserved query remains, follow a failed graph
            # lookup on the opposite side with direct lexical source discovery.
            if (mode == 'graph' and getattr(tools, 'reserve_context_exploration', False)
                    and budget.queries >= budget.max_queries - 2
                    and any(t['kind'] == q.relation and t['symbol'] == q.symbol
                            and t['side'] != q.side and t['providers'] == 'graph'
                            and not t['graph_observation_ids'] for t in retrieval.trace)):
                mode = 'lexical'
                record['routing_reason'] = 'reserve_last_lookup_for_source'
            selected_capture=mode=='graph' or getattr(tools,'reserve_context_exploration',False)
            options={'providers':mode,'capture_previews':selected_capture} if native else {}
            if native and selected_capture:
                def select(provisional):
                    selected,sources=_role_candidates(tools,q,provisional,owner_tree,retrieval,deadline)
                    selected=rank_candidates(selected,sources,tools,retrieval,q.side,provisional.get('candidate_quality'))
                    if q.relation=='callees' and len(selected)>1:
                        provisional['selection_ambiguous']=True
                        return []
                    return [c for c in selected if _candidate_fits(c,sources)][:1]
                options.update(selector=select,selection_id=str((q.path,q.symbol,q.side,q.relation,q.callee,q.call_span)))
            result=tools._graph_leads(q.symbol,q.relation,side=q.side,path=q.path,lexical_symbol=lexical,**options)
            record['lookup_status']=result.get('status','unavailable')
            record['truncated']=bool(result.get('truncated'))
            if result.get('snapshot_id')!=q.snapshot_id or result.get('revision_sha')!=q.revision_sha:
                raise ValueError('lookup_side_identity')
            if result.get('lexical_status')=='budget_exhausted' and not result.get('matches'):
                record.update(role_status='deferred',reason='shared_query_budget');packets.append(record);continue
            candidates,sources=_role_candidates(tools,q,result,owner_tree,retrieval,deadline)
            quality = result.get('candidate_quality', {})
            if mode == "graph" and (not any(_candidate_fits(c,sources) and not quality.get(c) for c in candidates) or result.get('candidate_errors') or result.get('graph_status')=='ambiguous' or (q.relation=='callees' and len(candidates)>1)):
                if getattr(tools,'reserve_context_exploration',False) and budget.queries>=budget.max_queries-1:
                    fallback={'matches':[],'lexical_status':'reserved_source_exploration','truncated':True}
                else:
                    fallback_selected=getattr(tools,'reserve_context_exploration',False)
                    fallback=tools._graph_leads(q.symbol,q.relation,side=q.side,path=q.path,lexical_symbol=lexical,providers='lexical',capture_previews=fallback_selected,**({'selector':select,'selection_id':str((q.path,q.symbol,q.side,q.relation,q.callee,q.call_span))} if fallback_selected else {}))
                # Retain raw directional relationship rows, even if source is shared.
                result={**result,'matches':result.get('matches',[])+fallback.get('matches',[]),
                        'lexical_status':fallback.get('lexical_status'),'truncated':bool(result.get('truncated') or fallback.get('truncated'))}
                candidates,sources=_role_candidates(tools,q,result,owner_tree,retrieval,deadline)
            reexport_seed = any(hit.get('path', '').endswith('/__init__.py')
                                for hit in result.get('matches', ()))
            if (native and q.relation == 'callers' and q.symbol.isidentifier() and not candidates
                    and reexport_seed and budget.queries < budget.max_queries - 1 and budget.reserve()):
                with budget.active('retrieval'):
                    references, omitted = retrieval.python_index.callers(q.path, q.symbol, q.side, budget.deadline())
                result['truncated'] |= omitted
                for ref in references:
                    path = ref.source.path
                    sources[path] = ref.source
                    candidates.append((path, ref.first, ref.last))
                    result.setdefault('matches', []).append({'path': path, 'line': ref.line,
                                                             'origins': ['native_python']})
                    result.setdefault('source_navigation', []).append({
                        'path': path, 'side': q.side, 'owner': ref.scope, 'line': ref.line,
                        'relation': 'explicit_import_call_site', 'runtime_dispatch': 'unestablished',
                    })
                record['native_lookup'] = {'status': 'located' if references else 'unresolved',
                                           'omitted': omitted}
            record['lookup']={k:result.get(k) for k in ('graph_status','lexical_status','truncated','artifact_id','candidate_errors')}
            record['source_navigation']=result.get('source_navigation',[])
            record['lookup']['relationships']=[edge for hit in result.get('matches',[]) for edge in hit.get('relationships',[])]
            lifecycle = record['evidence_lifecycle'] = {
                'artifact_authenticated': bool(result.get('artifact_id')),
                'relationship_returned': bool(result.get('graph_lead_count')),
                'graph_relationship_anchored': False,
                'source_candidates': len(candidates),
                'source_resolved': bool(candidates), 'source_authenticated': False,
                'source_admitted': False, 'serialized_to': [], 'model_use': 'unassessed'}
            if q.relation=='callees' and (len(candidates)>1 or result.get('selection_ambiguous')):
                record.update(role_status='ambiguous',reason='target_identity_ambiguous')
            elif candidates:
                # One bounded source witness per role; further witnesses remain a limitation.
                # Prefer already captured exact source, then fitting ranges; stable original order breaks ties.
                candidates=rank_candidates(candidates,sources,tools,retrieval,q.side,result.get('candidate_quality'))
                record['candidate_selection'] = [
                    {'path': candidate[0], 'range': list(candidate[1:]),
                     'reason': 'selected' if index == 0 else 'bounded_role_alternative',
                     'receiver_uncertain': bool(result.get('candidate_quality', {}).get(candidate))}
                    for index, candidate in enumerate(candidates[:8])
                ]
                path,first,last=candidates[0]
                obs,status=_capture(tools,path,q.side,first,last,retrieval,source=sources.get(path))
                record['capture_status']=status
                record.update(role_status='retrieved' if obs else status,witness_status='relevant' if obs else 'unavailable',reason='required_syntactic_source_captured' if obs else 'required_source_'+status)
                if obs:
                    # Calls to decorated members provide a useful source path,
                    # while the decorator can replace dispatch or behavior.
                    navigation = [lead for lead in record['source_navigation']
                                  if lead['path'] == path and first <= lead['line'] <= last]
                    if navigation and all(lead.get('binding_uncertainty') == 'decorated_member' for lead in navigation):
                        record.update(role_status='ambiguous', reason='decorated_member_dispatch_unresolved')
                    elif result.get('candidate_quality', {}).get((path, first, last)):
                        record.update(role_status='ambiguous', reason='receiver_dispatch_unresolved')
                    record['observation_refs']=[obs.id];record['observations']=[obs.model_dump(mode='json')]
                    origins = source_origins(result, path, first, last, q.relation)
                    record['source_provenance'] = [{'observation_id': obs.id, 'origins': origins}]
                    lifecycle.update(graph_relationship_anchored=any(o['provider'] == 'graph' for o in origins),
                                     source_admitted=True)
                    if hasattr(retrieval,'role_paths'):
                        retrieval.role_paths.setdefault((q.path,q.symbol),set()).add(obs.path)
            else:
                record.update(role_status='ambiguous' if result.get('graph_status')=='ambiguous' else 'unresolved',reason='no_relevant_role_witness')
        except GraphUnavailable:
            record.update(role_status='deferred', reason='retrieval_deadline')
        except (InputError,ValueError,KeyError,TypeError,UnicodeError,SyntaxError,RecursionError):
            record.update(role_status='unavailable',reason='source_or_question_unavailable')
        packets.append(record)
    return packets



def _request_fields(row):
    return {k: v for k, v in row.items() if k not in {'delivered_to', 'evidence_lifecycle', 'source_provenance',
                                                   'candidate_selection', 'proof_delivery_receipts', 'native_lookup'}}

def packet_for_request(records, *, stage, remaining):
    """Only this task's selected evidence: retain it or emit an explicit omission."""
    packets=[]
    seen=set()
    for row in records:
        packet=_request_fields(row)
        packet['observations']=[o for o in packet['observations'] if o['id'] not in seen]
        packet['delivery_boundary']='prepared_for_completion'
        size=len(json.dumps(packet))+2
        if size>remaining:
            if row['role_status'] != 'ambiguous':
                row.update(role_status='clipped',reason='required_question_request_omission')
            packet={'question':{'id':row['question']['id']},'observations':[],
                    'role_status':'clipped','reason':'required_question_request_omission'}
            size=len(json.dumps(packet))+2
            # Full identities and omitted rows remain in the external role ledger.
            # Omission metadata cannot evict an already admitted source witness.
            if size>remaining:
                continue
        else:
            seen.update(o['id'] for o in packet['observations'])
        remaining-=size
        packets.append(packet)
    return packets


def question_records(tools):
    return [{k:v for k,v in row.items() if k!='observations'} for row in getattr(tools,'context_questions',{}).values()]


def explore_missing_context(tools, questions, unit_id, *, allowed=True, review_budget=None):
    """One source-derived evidence question; no model text becomes a tool argument."""

    retrieval = ensure_retrieval(tools)
    with getattr(retrieval, '_lock', nullcontext()):
        return _explore_missing_context(tools, questions, unit_id, retrieval, allowed, review_budget)


def _explore_missing_context(tools, questions, unit_id, retrieval, allowed, review_budget):
    if getattr(tools,'context_exploration_used',False):return None
    candidates=[q for q in schedule_questions(questions) if q.unit_id==unit_id and q.relation=='callers'
                and not any(p in {'test','tests'} for p in q.path.split('/'))]
    if not candidates:return None
    q=candidates[0];row=tools.context_questions[q.id]
    seed_path,seed_symbol=q.path,q.symbol
    for nav in row.get('source_navigation',[]):
        if nav.get('owner') and any(o['path']==nav['path'] and o['start_line']<=nav['line']<=o['end_line'] for o in row.get('observations',[])):
            seed_path,seed_symbol=nav['path'],nav['owner'];break
    question=ContextQuestion(q.snapshot_id,q.revision_sha,q.unit_id,seed_path,seed_symbol,q.side,'callers','caller_contract','missing_context_source_reference')
    attempt={'question':question.record(),'parent_question_id':q.id,'status':'deferred','reason':'existing_capacity_unavailable','new_observation_refs':[],
             'runtime_dispatch':'unestablished'}
    row['exploration']=attempt;tools.context_exploration_used=True
    budget = retrieval.budget
    if not allowed or budget.queries>=budget.max_queries or time_expired(budget):return attempt
    if review_budget is not None:
        from core.review.budget import BudgetExceeded
        try:
            if not review_budget.reserve_source_exploration():
                attempt['reason']='review_source_exploration_already_used';return attempt
        except BudgetExceeded:return attempt
    before=set(tools.source_observations)
    try:
        owner=ast.parse(_read(tools,seed_path,q.side,retrieval).content.decode('utf-8'))
        if len(_function(owner,seed_symbol))!=1:raise ValueError('ambiguous_exploration_seed')
        def select(result):
            cs,sources=_role_candidates(tools,question,result,owner,retrieval,budget.deadline())
            return [c for c in rank_candidates(cs,sources,tools,retrieval,q.side,result.get('candidate_quality'))
                    if _candidate_fits(c,sources)][:1]
        result=tools._graph_leads(seed_symbol,'callers',side=q.side,path=seed_path,providers='lexical',capture_previews=True,selector=select,selection_id=question.id)
        cs,sources=_role_candidates(tools,question,result,owner,retrieval,budget.deadline())
        cs=rank_candidates(cs,sources,tools,retrieval,q.side,result.get('candidate_quality'))
        attempt['source_navigation']=result.get('source_navigation',[])
        if cs:
            path,first,last=cs[0];obs,status=_capture(tools,path,q.side,first,last,retrieval,source=sources[path])
            if obs and obs.id not in before:
                row['observations'].append(obs.model_dump(mode='json'));row['observation_refs'].append(obs.id)
                if result.get('candidate_quality', {}).get(cs[0]) or seed_symbol != q.symbol or seed_path != q.path:
                    if not row.get('delivered_to'):
                        row.update(role_status='ambiguous',reason='exploration_binding_unresolved')
                elif row['role_status'] != 'ambiguous':
                    row['role_status']='retrieved'
                attempt.update(status='captured',reason='new_authenticated_source',new_observation_refs=[obs.id]);return attempt
        attempt.update(status='unresolved',reason='no_new_authenticated_source')
    except (InputError,ValueError,KeyError,TypeError,UnicodeError,SyntaxError,RecursionError):
        attempt.update(status='unavailable',reason='source_resolution_unavailable')
    return attempt


def time_expired(budget):
    try:
        budget.remaining()
        return False
    except GraphUnavailable:
        return True


def initialize_questions(tools, questions):
    if not hasattr(tools,'context_questions'):tools.context_questions={}
    for q in questions:
        tools.context_questions.setdefault(q.id,{'question':q.record(),'lookup_status':'not_attempted',
            'role_status':'deferred','reason':'question_not_started','attempted':False,'observations':[],
            'observation_refs':[],'delivered_to':[],'analytical_context':'unestablished','semantic_correctness':'not_verified'})


def mark_request_delivery(tools, prompt, stage):
    try:
        package=json.loads(prompt.split('\nPACKAGE\n',1)[1])
    except (ValueError,IndexError):
        return
    packets=package.get('impact_context',[]) if stage in {'semantic_discovery','assessment_repair'} else package.get('contract_context',[])
    present={o['id']:o for packet in packets for o in packet.get('observations',())}
    present.update((o['id'], o) for o in package.get('context_observations', ()))
    present.update((o['id'], o) for o in package.get('changed_source') or ())
    for entry in package.get('source_results', ()):
        if getattr(tools, 'navigation_packets', {}).get(entry.get('id')) != json.dumps(entry, sort_keys=True):
            continue
        observation = entry.get('result', {}).get('observation')
        if isinstance(observation, dict) and 'id' in observation:
            present[observation['id']] = observation
    for packet in packets:
        row=getattr(tools,'context_questions',{}).get(packet.get('question',{}).get('id'))
        if (row is None or not row['observation_refs'] or row['question'] != packet.get('question')
                or set(packet.get('observation_refs', ())) != set(row['observation_refs'])):
            continue
        if all(ref in present and present[ref]==tools.source_observations[ref].model_dump(mode='json') for ref in row['observation_refs']):
            if stage not in row['delivered_to']:row['delivered_to'].append(stage)
            claim = package.get('hypothesis_id')
            if row['role_status']=='retrieved' or (
                    row['role_status']=='clipped' and row.get('witness_status') == 'relevant'
                    and row.get('reason') == 'required_question_request_omission'):
                row['role_status']='fulfilled'
            if claim and stage.startswith('semantic_proof') and row['role_status'] == 'fulfilled':
                receipt = (claim, hashlib.sha256(prompt.encode()).hexdigest())
                delivered = row.setdefault('proof_delivery_receipts', [])
                if receipt not in delivered:
                    delivered.append(receipt)
            lifecycle = row.get('evidence_lifecycle')
            if lifecycle is not None and stage not in lifecycle['serialized_to']:
                lifecycle['serialized_to'].append(stage)


def validate_question_records(tools, record):
    selected={row['unit_id'] for row in record.get('admission',()) if row.get('selected')}
    units=[u for u in tools.bundle.units if get(u,'id') in selected]
    expected={q.id:q.record() for q in plan_context_questions(units,tools.bundle.change_context,snapshot=tools.snapshot,index=tools.index)}
    rows=record.get('context_questions')
    # Exploration includes additional charged work. Never attest it from a
    # legacy question-only checkpoint; recapture under the current run budget.
    if any(call.get('model_directed') or call.get('lifecycle') for call in record.get('tool_calls', ())):
        return False
    if isinstance(rows,list) and any(r.get('exploration') for r in rows if isinstance(r,dict)):return False
    if not isinstance(rows,list) or len(rows)!=len(expected):return False
    return all(isinstance(r,dict) and r.get('question')==expected.get(r.get('question',{}).get('id')) for r in rows) and len({r['question']['id'] for r in rows})==len(expected)


def pack_request_context(package, *, instruction, tools=None, stage='semantic_discovery', limit=None, overflow_limit=None, compact_json=False, optional_limit=None, pending_id=None, pending_ids=(), pending_role_id=None):
    if limit is None:
        from core.review.context_budget import context_character_limit
        limit = context_character_limit()
    """Pack this semantic stage only. Measure the exact JSON prompt, not tokens.

    Required source/authority stays atomic. Optional rows never evict admitted
    required source. Full omission identities live in the existing run ledger.
    """
    import copy
    from core.review.context_budget import MandatoryContextOverflow
    package=copy.deepcopy(package)
    optional=[]
    omissions=[]
    # The admitted operation pair and original authority remain mandatory.
    # Other resolved observations are useful only if they fit after the
    # active relationship evidence. The full investigation ledger is kept.
    adaptive = bool(getattr(getattr(getattr(tools, 'impact', None), 'budget', None), 'ceilings', ()))
    admission = package.get('investigation', {}).get('evidence_admission', {})
    supplementary = []
    if adaptive and stage.startswith('semantic_proof') and admission.get('admitted'):
        operation_ids = {operation['observation_id'] for operation in admission['operations']}
        opposing = {ref for row in package['investigation'].get('evidence', ())
                    if row.get('direction') == 'opposing' for ref in row.get('observation_refs', ())}
        observations = list(package.get('context_observations', []))
        for ref in sorted(opposing):
            view = getattr(tools, 'evidence_view', None)
            obs = view.observations.get(ref) if view else None
            if not obs or not view.authenticate(obs, (obs.path,)):
                raise ValueError('opposing source unavailable for investigation')
            observations = [row for row in observations if row['id'] != ref]
            observations.append(obs.model_dump(mode='json'))
        operation_ids.update(opposing)
        package['context_observations'] = [obs for obs in observations if obs['id'] in operation_ids]
        supplementary = [(index, obs) for index, obs in enumerate(observations)
                         if obs['id'] not in operation_ids]
        # Gaps already appear in the evidence context and obligation ledger.
        admission.pop('unresolved_proof_obligations', None)
        evidence = package.get('evidence_context', {})
        unique_refs = {}
        for ref in evidence.get('source_observation_refs', []):
            unique_refs[ref['id']] = ref
        if 'source_observation_refs' in evidence:
            evidence['source_observation_refs'] = list(unique_refs.values())
        investigation = package['investigation']
        if 'unsupported_relationships' in investigation:
            # Unsupported binding diagnostics cannot displace original source.
            # Directional evidence and obligation records remain mandatory.
            optional.extend(('investigation.unsupported_relationships', index, value)
                            for index, value in enumerate(investigation['unsupported_relationships']))
            investigation['unsupported_relationships'] = []
    for field in ('call_binding_facts','behavioral_examples','related_tests','review_focus','repository_map'):
        if field=='repository_map' and field not in package:continue
        if field=='call_binding_facts' and field not in package:continue
        negative_facts = set()
        for index,value in enumerate(package.pop(field,[])):
            if (field == 'call_binding_facts' and isinstance(value, dict)
                    and value.get('status') == 'unsupported'):
                # Same path/side/reason may be emitted once per fragment.
                # Differing anchors, sides and claims remain independent.
                identity = json.dumps(value, sort_keys=True)
                if identity in negative_facts:
                    continue
                negative_facts.add(identity)
            optional.append((field,index,value))
        package[field]=[]
    structural=package.get('structural_context')
    if structural:
        owners={(r.get('question',{}).get('path'),r.get('question',{}).get('symbol'))
                for r in package.get('impact_context',[])+package.get('contract_context',[])}
        required=[]
        for index,value in enumerate(structural.get('changes',[])):
            if (value.get('path'),value.get('symbol')) in owners:required.append(value)
            else:optional.append(('structural_context.changes',index,value))
        structural['changes']=required
    context_key='impact_context' if 'impact_context' in package else 'contract_context'
    rows=package.pop(context_key,[])
    package[context_key]=[]
    navigation=package.pop('source_results',[])
    # The fixed summary is reserved before source. Its size does not grow with
    # the number or length of omitted items; the full ledger stays external.
    package['context_omissions']={'present':bool(package.get('context_omissions',{}).get('present')),
                                  'details':'context_packing'}
    separators = (",", ":") if compact_json else None
    def size(candidate):
        return len(instruction + '\nPACKAGE\n' + json.dumps(candidate, separators=separators))
    def omit(field,index,value,reason,required=False):
        identity={'field':field,'index':index,'sha256':hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()}
        if isinstance(value,dict):
            if field == 'context_observations' and 'id' in value:
                identity['observation_id'] = value['id']
            if 'observation_refs' in value:
                identity['observation_refs'] = value['observation_refs']
            for name in ('path','side','revision_sha','snapshot_id','unit_id'):
                if name in value:identity[name]=value[name]
            if 'question' in value:identity['question']=value['question']
            if field == 'source_results' and 'id' in value:identity['id']=value['id']
        omissions.append(dict(identity,reason=reason,required=required))
        package['context_omissions']['present']=True
    if tools is not None and package.get('changed_source'):
        from core.review.evidence_transport import EvidenceView
        view=getattr(tools,'evidence_view',None) or EvidenceView(tools.provider,tools.snapshot)
        authenticated=[]
        for index,obs in enumerate(package['changed_source']):
            canonical=getattr(tools,'source_observations',{}).get(obs.get('id'))
            if canonical is not None and canonical.path in {u.get('path') for u in package.get('units',[])} and canonical.model_dump(mode='json')==obs and view.authenticate(canonical,(canonical.path,)):
                authenticated.append(obs)
            else:omit('changed_source',index,obs,'unauthenticated_changed_operation',True)
        package['changed_source']=authenticated
    windows = package.pop('producer_windows', [])
    mandatory_characters = size(package)
    if limit < mandatory_characters <= (overflow_limit or limit):
        # Borrow only enough for the required packet. Optional context cannot
        # expand the fixed stage ceiling.
        limit = mandatory_characters
    if mandatory_characters > limit:
        omit('mandatory_base',0,package,'mandatory_packet_overflow',True)
        if tools is not None:
            tools.context_packing=getattr(tools,'context_packing',[])+[dict(stage=stage,omissions=omissions,status='unavailable')]
            if hasattr(tools,'record_context'):tools.record_context('request_packing',{'truncated':True,'error':'mandatory_packet_overflow'},stage=stage)
        raise MandatoryContextOverflow(mandatory_characters, limit)
    seen={obs['id'] for obs in package.get('context_observations', [])} if adaptive else set()
    supplied={o['id']:o for r in rows for o in r.get('observations',())}
    # Requested feedback takes priority over automatic relationship rows after
    # mandatory operations. Its exact registered packet must reach the model.
    # Give newly requested feedback first claim on remaining room, then
    # present the accepted history in chronological order.
    if windows:
        trial = dict(package, producer_windows=windows)
        if size(trial) <= limit:
            package = trial
        else:
            omit('producer_windows', 0, windows, 'paired_producer_overflow', True)
    # Mandatory work, claim groups and pending feedback can borrow from the
    # soft reserve. Old navigation history must not spend it.
    hard_limit = limit
    if optional_limit is not None:
        limit = max(size(package), min(optional_limit, limit))
    pending = set(pending_ids)
    if pending_id is not None:
        pending.add(pending_id)
    def pack_navigation():
        nonlocal package, limit
        accepted_navigation = []
        contextual_documents = []
        def priority(indexed):
            index, entry = indexed
            if entry.get('id') in pending:
                return 0, -index
            if (stage.startswith('semantic_proof') and entry.get('request', {}).get('tool') == 'find_value_consumers'
                    and entry.get('result', {}).get('status') == 'captured'):
                return 1, -index
            return 2, -index

        for index, entry in sorted(enumerate(navigation), key=priority):
            if tools is not None and getattr(tools,'navigation_packets',{}).get(entry.get('id'))!=json.dumps(entry,sort_keys=True):
                omit('source_results',index,entry,'unauthenticated_navigation_result',True)
                continue
            if entry.get('id') in getattr(tools, 'optional_contract_ids', ()):
                contextual_documents.append((index, entry))
                continue
            raw = entry['result'].get('observation')
            if (windows and raw and entry['id'] not in pending and any(
                    obs['revision_sha'] == raw['revision_sha'] and obs['path'] == raw['path']
                    and obs['revision_side'] == raw['revision_side']
                    and obs['start_line'] <= raw['start_line'] <= raw['end_line'] <= obs['end_line']
                    and obs['file_sha256'] == raw['file_sha256']
                    for obs in package['context_observations'])):
                omit('source_results', index, entry, 'historical_source_in_complete_operation')
                continue
            trial=copy.deepcopy(package);trial.setdefault('source_results',[]).append(entry)
            if size(trial) <= (hard_limit if entry.get('id') in pending else limit):
                package=trial
                limit = max(limit, size(package))
                accepted_navigation.append((index, entry))
                observation = entry.get('result', {}).get('observation')
                if isinstance(observation, dict) and tools is not None:
                    canonical = getattr(tools, 'source_observations', {}).get(observation.get('id'))
                    view = getattr(tools, 'evidence_view', None)
                    if (canonical is not None and view is not None
                            and canonical.model_dump(mode='json') == observation
                            and view.authenticate(canonical, (canonical.path,))):
                        seen.add(canonical.id)
            else:
                contextual = entry.get('request', {}).get('tool') == 'find_value_consumers'
                omit('source_results',index,entry,'navigation_request_omission',not contextual)
        if accepted_navigation:
            package['source_results'] = [entry for _, entry in sorted(accepted_navigation)]
        return contextual_documents

    def pack_contextual_documents(contextual_documents):
        nonlocal package, limit
        if contextual_documents:
            # Protect original authority ahead of optional history. A compact
            # source lead never counts as delivery of a navigation envelope.
            for index, entry in list(contextual_documents):
                raw = entry['result'].get('observation', {})
                obs = getattr(tools, 'source_observations', {}).get(raw.get('id'))
                if (obs and obs.model_dump(mode='json') == raw
                        and tools.evidence_view.authenticate(obs, (obs.path,))):
                    envelope = copy.deepcopy(package)
                    envelope.setdefault('source_results', []).insert(0, entry)
                    if size(envelope) <= limit and not package.get("producer_windows"):
                        package = envelope
                        seen.add(obs.id)
                        contextual_documents.remove((index, entry))
                        continue
                    trial = copy.deepcopy(package)
                    trial.setdefault('document_leads', []).append(raw)
                    if size(trial) <= hard_limit:
                        package = trial
                        limit = max(limit, size(package))
                        seen.add(obs.id)
                        contextual_documents.remove((index, entry))
                        omit('source_results', index, entry, 'navigation_metadata_omitted_source_retained')

    contextual_documents = []
    if pending_role_id is None:
        contextual_documents = pack_navigation()
        pack_contextual_documents(contextual_documents)
    metadata_packets=[]
    admitted_roles = []
    for index,row in sorted(enumerate(rows), key=lambda item: (
            not (pending_role_id and item[1].get('question', {}).get('id') == pending_role_id),
            not bool(item[1].get('observation_refs') or item[1].get('observations')))):
        if 'question' not in row:
            # Legacy lookup answers are contextual previews, not required proof.
            optional.append((context_key,index,row));continue
        packet=copy.deepcopy(_request_fields(row))
        packet['delivery_boundary']='prepared_for_completion'
        if not packet.get('observations') and not packet.get('observation_refs'):
            # Full identities remain in the existing external question ledger.
            packet={k:packet[k] for k in ('question','role_status','reason','observations','observation_refs','truncated','generic_context') if k in packet}
        observations=packet.get('observations',[])
        if not observations and packet.get('observation_refs'):
            observations=[supplied[ref] for ref in packet['observation_refs'] if ref in supplied]
            packet['observations']=observations
        valid=True
        if tools is not None:
            known=getattr(tools,'context_questions',{}).get(packet['question'].get('id'))
            valid=(known is not None and known.get('question')==packet['question'] and
                   set(known.get('observation_refs',()))==set(packet.get('observation_refs',())))
            if known is not None:packet['role_status']=known['role_status']
        if tools is not None and (observations or packet.get('observation_refs')):
            from core.review.evidence_transport import EvidenceView
            view=getattr(tools,'evidence_view',None) or EvidenceView(tools.provider,tools.snapshot)
            question=packet['question']
            side=question.get('side')
            known=getattr(tools,'context_questions',{}).get(question.get('id'))
            if (side not in {'base','head'} or question.get('snapshot_id')!=tools.snapshot.id or
                    known is None or known.get('question')!=question or
                    question.get('revision_sha')!=tools.snapshot.revision(side) or
                    set(packet.get('observation_refs',()))!={o.get('id') for o in observations}):
                valid=False
            for obs in observations:
                canonical=getattr(tools,'source_observations',{}).get(obs.get('id'))
                if (obs.get('revision_side')!=side or obs.get('snapshot_id')!=question.get('snapshot_id') or
                        obs.get('revision_sha')!=question.get('revision_sha') or
                        canonical is None or canonical.model_dump(mode='json')!=obs or
                        not view.authenticate(canonical,(canonical.path,))):valid=False;break
            if valid and known is not None and known.get('evidence_lifecycle') is not None:
                known['evidence_lifecycle']['source_authenticated'] = True
        if not valid:
            omit(context_key,index,row,'unauthenticated_required_observation',True)
            packet.update(observations=[],observation_refs=[],role_status='unavailable',reason='unauthenticated_required_observation')
            row.update(role_status='unavailable',reason='unauthenticated_required_observation')
        packet['observations']=[o for o in packet.get('observations',[]) if o['id'] not in seen]
        # Generic unresolved leads are optional; never let them displace a role.
        generic=packet.pop('generic_context',None)
        if generic is not None:optional.append((context_key,index,dict(packet,observations=[],observation_refs=[],generic_context=generic)))
        if not packet.get('observations') and not packet.get('observation_refs'):
            packet['question']={k:v for k,v in row['question'].items() if k in {
                'id','snapshot_id','revision_sha','side','role','unit_id','path','symbol','relation','callee','call_span'}}
            metadata_packets.append((index,row,packet))
            continue
        trial=copy.deepcopy(package);trial[context_key].append(packet)
        role_limit = hard_limit if pending_role_id and packet['question'].get('id') == pending_role_id else limit
        compacted = []
        if size(trial) > role_limit:
            for position, original_index in reversed(list(enumerate([*admitted_roles, index]))):
                previous = trial[context_key][position]
                diagnostics = {key: previous.pop(key) for key in ('lookup', 'source_navigation')
                               if key in previous}
                if diagnostics:
                    diagnostics['question'] = previous['question']
                    diagnostics['observation_refs'] = previous.get('observation_refs', [])
                    compacted.append((original_index, diagnostics))
                if size(trial) <= role_limit:
                    break
        if size(trial) <= role_limit:
            limit = max(limit, size(trial))
            for omitted_index, diagnostics in compacted:
                omit(context_key, omitted_index, diagnostics, 'provider_diagnostics_omitted_for_source')
            trial['context_omissions'] = package['context_omissions']
            package = trial
            admitted_roles.append(index)
            seen.update(o['id'] for o in packet['observations'])
        else:
            omit(context_key,index,row,'required_question_request_omission',True)
            row.update(role_status='clipped',reason='required_question_request_omission')
    if pending_role_id is not None:
        # Spend the optional history allowance only after the required
        # recovery question has had its chance at the exact packet cap.
        contextual_documents = pack_navigation()
        pack_contextual_documents(contextual_documents)
    if package.get('producer_windows'):
        # Required question rows have had their turn. Avoid spending the
        # remaining capacity merely to repeat background and diagnostics.
        limit = size(package)
    for index, observation in supplementary:
        if observation['id'] in seen:
            continue
        trial = copy.deepcopy(package)
        trial['context_observations'].append(observation)
        if size(trial) <= limit:
            package = trial
            seen.add(observation['id'])
        else:
            omit('context_observations', index, observation, 'supplementary_source_request_omission', True)
    for index, entry in contextual_documents:
        observation_id = entry['result'].get('observation', {}).get('id')
        if observation_id in seen:
            omit('source_results', index, entry, 'document_already_in_request')
            continue
        trial = copy.deepcopy(package)
        trial.setdefault('source_results', []).insert(0, entry)
        if size(trial) <= limit:
            package = trial
            seen.add(observation_id)
        else:
            # The registered navigation envelope was too large. Retain an
            # exact, independently authenticated source excerpt if possible.
            # Never mark this as delivery of the full navigation packet.
            obs = getattr(tools, 'source_observations', {}).get(observation_id)
            view = getattr(tools, 'evidence_view', None)
            reason = 'supplementary_document_omission'
            if (obs is not None and view is not None and view.authenticate(obs, (obs.path,))
                    and obs.model_dump(mode='json') == entry['result']['observation']):
                trial = copy.deepcopy(package)
                trial.setdefault('document_leads', []).append(obs.model_dump(mode='json'))
                # Only elide metadata duplicated by the enclosing evidence
                # context or claim. Every observation remains canonical.
                context = trial.get('evidence_context', {})
                for origin in context.get('origins', ()):
                    if origin.get('snapshot_id') == context.get('snapshot_id') == obs.snapshot_id:
                        del origin['snapshot_id']
                for ref in context.get('source_observation_refs', ()):
                    if trial.get('path') and ref.get('path') == trial['path']:
                        del ref['path']
                if size(trial) <= limit:
                    package = trial
                    seen.add(observation_id)
                    reason = 'navigation_metadata_omitted_source_retained'
            omit('source_results', index, entry, reason)
    # Navigation summaries never evict actual observations. Fold repeated
    # declaration metadata into one bounded map when the packet has room.
    for index,row,packet in metadata_packets:
        trial=copy.deepcopy(package);trial[context_key].append(packet)
        if size(trial)<=limit:
            package=trial
        else:
            omit(context_key,index,row,'required_question_request_omission',True)
            row.update(role_status='clipped',reason='required_question_request_omission')
    for field,index,value in optional:
        trial=copy.deepcopy(package)
        if '.' in field:
            parent, key = field.split('.', 1)
            destination = trial[parent][key]
        else:
            destination = trial[field]
        destination.append(value)
        if size(trial)<=limit:package=trial
        else:omit(field,index,value,'optional_context_request_omission')
    assert size(package)<=limit
    if tools is not None:
        # Reflect only final role omissions, never speculative preflight states.
        by_id=getattr(tools,'context_questions',{})
        for row in rows:
            qid=row.get('question',{}).get('id')
            if qid in by_id and row.get('role_status') in {'clipped','unavailable'}:
                if row['role_status'] == 'clipped' and by_id[qid].get('role_status') == 'ambiguous':
                    # Packing cannot resolve the relationship. Preserve the
                    # ambiguity while the separate packing record tracks loss.
                    continue
                by_id[qid].update(role_status=row['role_status'],reason=row['reason'])
        def source_ids(value):
            if isinstance(value, dict):
                if {'id', 'text', 'excerpt_sha256'} <= value.keys():
                    yield value['id']
                for nested in value.values():
                    yield from source_ids(nested)
            elif isinstance(value, list):
                for nested in value:
                    yield from source_ids(nested)
        retained = sorted(set(source_ids(package)))
        tools.context_packing=getattr(tools,'context_packing',[])+[dict(stage=stage,omissions=omissions,
            hypothesis_id=package.get('hypothesis_id'), retained_observation_ids=retained,
            packed_navigation=[entry['id'] for entry in package.get('source_results', ())],
            packed_producers=[window['parent_id'] for window in package.get('producer_windows', ())],
            mandatory_characters=mandatory_characters, available_characters=hard_limit,
            prompt_characters=size(package),status='clipped' if package['context_omissions']['present'] else 'prepared')]
        if omissions and hasattr(tools,'record_context'):
            tools.record_context('request_packing',{'truncated':True},stage=stage,
                                 required_omissions=sum(o['required'] for o in omissions),omitted_items=len(omissions))
    return package
