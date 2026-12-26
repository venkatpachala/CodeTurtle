"""Bounded syntax leads over pinned source. No imports or target execution."""
import ast
import hashlib

from core.input.impact import context_path
from core.intelligence.python_symbols import definitions_by_name, FUNCTION, first_line, signature_delta, symbol_identity
from core.review.context_selection import (_imports, _module, _call_name, _shadowed, _constructor_member,
                                           _role_candidates, ContextQuestion, capture_window, _function)
from core.repository_knowledge.graph_artifacts import inventory_paths, check_deadline


def source_tree(tools, path, side):
    source = tools.provider.read(tools.snapshot, path, side)
    if (source.path != path or source.side != side or source.snapshot_id != tools.snapshot.id
            or source.revision_sha != tools.snapshot.revision(side)
            or hashlib.sha256(source.content).hexdigest() != source.content_sha256):
        raise ValueError('foreign source')
    return source, ast.parse(source.content.decode('utf-8'))


def destination(tree, path, name, paths):
    """Resolve an explicit binding only. Reject ambiguous package roots."""
    first, *tail = name.split('.')
    imports = _imports(tree, path)
    if first not in imports:
        return [(path, name)] if len(_function(tree, name)) == 1 else []
    module, imported = imports[first]
    if not module:
        return []
    symbol = '.'.join(([imported] if imported else []) + tail)
    return [(p, symbol) for p in paths if p.endswith('.py') and context_path(p) and _module(p) == module]


def inherited_call(call, scope, tree, path, target_path, symbol):
    from core.review.context_selection import _refers
    cls, _, method = symbol.rpartition('.')
    if not cls or not isinstance(call.func, ast.Attribute) or call.func.attr != method:
        return False
    for child in tree.body:
        if (not isinstance(child, ast.ClassDef) or len(child.bases) != 1 or child.keywords
                or child.decorator_list or len(_function(tree, child.name)) != 1
                or not _refers(_call_name(child.bases[0]), path, tree, target_path, cls)):
            continue
        # Only transparent single inheritance. Descriptors, overrides, class
        # mutations and opaque initialization invalidate this narrow pattern.
        if not all(isinstance(n, ast.Pass) or isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)
                   for n in child.body):
            continue
        if _constructor_member(call, scope, tree, path, path, child.name + '.' + method):
            return True
    return False


def dispatch_hints(tree):
    """Preserve literal argv as a boundary clue. Never follow it as an edge."""
    for scope in ast.walk(tree):
        if not isinstance(scope, FUNCTION):
            continue
        constants = {}
        for stmt in scope.body:
            if isinstance(stmt, ast.Assign) and len(stmt.targets)==1 and isinstance(stmt.targets[0], ast.Name):
                name = stmt.targets[0].id
                if (isinstance(stmt.value, ast.Constant) and type(stmt.value.value) is str and
                        sum(isinstance(n, ast.Name) and n.id==name and isinstance(n.ctx, ast.Store)
                            for n in ast.walk(scope)) == 1):
                    constants[name] = stmt.value.value
            for node in ast.walk(stmt):
                if not isinstance(node, ast.Call) or not node.args:
                    continue
                if _call_name(node.func) not in {'subprocess.run','subprocess.Popen','subprocess.call','os.system'}:
                    continue
                args = node.args[0]
                values = args.elts if isinstance(args, (ast.Tuple, ast.List)) else [args]
                yield dict(line=node.lineno, boundary=_call_name(node.func), reachability='unresolved',
                           argv=[(v.value if isinstance(v,ast.Constant) and type(v.value) is str
                                  else constants.get(getattr(v,'id',''), '?'))[:80] for v in values[:6]])


def structural_lookup(tools, request, retrieval, deadline):
    path, side, name = request.path, request.side, request.query
    paths = inventory_paths(tools.provider, tools.snapshot, side)
    if path not in paths or not path.endswith('.py'):
        return dict(status='denied', error='outside_python_inventory')
    source, tree = source_tree(tools, path, side)
    meta = {'resolution':'syntactic_lead', 'runtime_dispatch':'unestablished'}
    uncertain = dict(status='unavailable', error='ambiguous_or_unsupported_binding',
                     hint='Search a specific import, assignment or consumer on this revision.')
    if request.tool == 'find_callers':
        if len(_function(tree,name)) != 1:
            return uncertain
        question=ContextQuestion(tools.snapshot.id,source.revision_sha,'navigation',path,name,side,
                                 'callers','caller_contract','model_request')
        # The lexical scan is one charged lookup. The selector uses source roles,
        # never a same-spelling hit as the actual caller.
        result = retrieval._lexical_index(side).search(name)
        choices, sources = _role_candidates(tools,question,result,tree,retrieval,deadline)
        if not choices:
            return uncertain | {'omitted':result.get('truncated',False)}
        from core.change_units import unit_kind
        choices.sort(key=lambda c: (unit_kind(c[0]) == 'test', c[0] in retrieval.changed))
        path, first, last = choices[0]
        source = sources[path]
        meta.update(locations=choices[:6], omitted=len(choices)>6 or result.get('truncated',False),
                    relationships=result.get('source_navigation',[])[:6])
    else:
        if request.tool in {'resolve_import','resolve_receiver','find_callees'}:
            if request.tool == 'find_callees':
                owners = _function(tree, name)
                if len(owners)!=1:
                    return uncertain
                calls = [n for n in ast.walk(owners[0]) if isinstance(n,ast.Call)
                         and n.lineno <= request.line <= n.end_lineno]
                if len(calls)!=1:
                    return uncertain | {'locations':[n.lineno for n in calls[:6]]}
                name = _call_name(calls[0].func)
                if not name or _shadowed(owners[0], name.split('.')[0]):
                    return uncertain
            if request.tool == 'resolve_receiver':
                calls = [n for n in ast.walk(tree) if isinstance(n,ast.Call)
                         and n.lineno==request.line and _call_name(n.func)==name]
                scopes = [n for n in ast.walk(tree) if isinstance(n,FUNCTION)
                          and n.lineno <= request.line <= n.end_lineno]
                if len(calls)!=1 or len(scopes)!=1 or '.' not in name:
                    return uncertain
                scope = scopes[0]
                options=[]
                for stmt in scope.body:
                    if not isinstance(stmt,ast.Assign) or not isinstance(stmt.value,ast.Call):
                        continue
                    ctor = _call_name(stmt.value.func)
                    if ctor:
                        options.extend((p,cls+'.'+name.rsplit('.',1)[1])
                                       for p,cls in destination(tree,path,ctor,paths))
                targets = [(p,n) for p,n in set(options)
                           if _constructor_member(calls[0],scope,tree,path,p,n)]
            else:
                if request.tool=='resolve_import' and name.split('.')[0] not in _imports(tree,path):
                    return uncertain
                targets = destination(tree,path,name,paths)
            if len(targets)!=1:
                return uncertain | {'locations':sorted(targets)[:6]}
            path,name=targets[0]
            source,tree=source_tree(tools,path,side)
        runtime, declarations=definitions_by_name(tree)
        if len(runtime.get(name,()))!=1:
            return uncertain | {'locations':[(first_line(n),n.end_lineno) for n in runtime.get(name,())[:6]]}
        node=runtime[name][0]
        if request.tool == 'resolve_receiver':
            classes=runtime.get(name.rpartition('.')[0],[])
            if (len(classes)!=1 or not isinstance(classes[0],ast.ClassDef) or classes[0].decorator_list
                    or classes[0].bases or classes[0].keywords or node.decorator_list or
                    any(isinstance(x, FUNCTION) and x.name in {'__new__','__getattr__','__getattribute__'}
                        for x in classes[0].body)):
                return uncertain
        first,last=first_line(node),node.end_lineno
        meta.update(identity=symbol_identity(tools.snapshot,source,name,node),
                    declarations=[(first_line(n),n.end_lineno) for n in declarations.get(name,())[:12]],
                    omitted=len(declarations.get(name,()))>12)
        if request.tool=='compare_signatures':
            other='base' if side=='head' else 'head'
            if path not in inventory_paths(tools.provider,tools.snapshot,other):
                return uncertain
            opposite,other_tree=source_tree(tools,path,other)
            nodes=_function(other_tree,name)
            if len(nodes)!=1 or not isinstance(node,FUNCTION) or not isinstance(nodes[0],FUNCTION):
                return uncertain
            pair={side:node,other:nodes[0]}
            meta.update(comparison=signature_delta(pair['base'],pair['head']),
                        other_identity=symbol_identity(tools.snapshot,opposite,name,nodes[0]))
    check_deadline(deadline)
    obs,status=capture_window(tools,path,side,first,last,retrieval,source)
    if not obs or not tools.evidence_view.authenticate(obs,(path,)):
        return dict(status='unavailable',error='source_'+status)
    return dict(meta,status='captured',observation=obs.model_dump(mode='json'))


def impact_map(tools, questions, records):
    """Bounded operation map. Keep the full source in the existing evidence view."""
    from collections import Counter
    from itertools import islice
    from core.input.snapshot import InputError
    import json
    retrieval = tools.impact
    owners = list(dict.fromkeys((q.path,q.symbol) for q in questions if q.symbol))
    related = Counter(h['path'] for r in records for h in r.get('source_navigation',()))
    result = []
    for path,name in owners[:16]:
        key = (path,name)
        if key not in retrieval.navigation:
            entry = dict(path=path,symbol=name,sides={},authority='navigation_only')
            pair = {}
            for side in ('base','head'):
                try:
                    check_deadline(retrieval.budget.started + retrieval.budget.max_seconds)
                    source, tree = source_tree(tools,path,side)
                    runtime, stubs = definitions_by_name(tree)
                    if len(runtime.get(name,())) != 1:
                        continue
                    node=runtime[name][0]
                    pair[side]=node
                    identity=symbol_identity(tools.snapshot,source,name,node)
                    declarations = [symbol_identity(tools.snapshot,source,name,n,'overload')
                                    for n in stubs.get(name,())[:16]]
                    names={n.id for n in ast.walk(node) if isinstance(n,ast.Name)}
                    imports={k:v for k,v in _imports(tree,path).items() if k in names}
                    entry['sides'][side]=dict(identity=identity, declarations=declarations,
                        declarations_omitted=len(stubs.get(name,()))-len(declarations),
                        parameters=[p.arg for p in (*node.args.posonlyargs,*node.args.args,*node.args.kwonlyargs)]
                                   if isinstance(node,FUNCTION) else [],
                        imports=dict(islice(imports.items(),12)),
                        calls=list(dict.fromkeys(_call_name(n.func) or '<dynamic>'
                                   for n in ast.walk(node) if isinstance(n,ast.Call)))[:16],
                        dispatch=list(islice(dispatch_hints(ast.Module(body=[node],type_ignores=[])),4)))
                except (ValueError, InputError, UnicodeError, RecursionError, SyntaxError):
                    continue
            if len(pair)==2:
                entry['signature_delta']=signature_delta(pair['base'],pair['head'])
                entry['imports_changed']=entry['sides']['base']['imports'] != entry['sides']['head']['imports']
            retrieval.navigation[key]=entry
        entry=retrieval.navigation[key]
        links=[{'side':r['question']['side'],'role':r['question']['role'],
                'status':r['role_status'],'observations':r.get('observation_refs',[])}
               for r in records if r['question']['path']==path and r['question']['symbol']==name]
        # Mentioned changed operations outrank other definitions. Each distinct
        # path gets one position, regardless of the number of repeated matches.
        compact={s:dict(lines=[v['identity']['first'],v['identity']['last']],
                        id=v['identity']['id'],args=v['parameters'][:12],
                        imports=v['imports'],calls=v['calls'][:6],dispatch=v['dispatch'])
                 for s,v in entry['sides'].items()}
        result.append(dict(path=path,symbol=name,scope='navigation_only',sides=compact,
                           signature_delta=entry.get('signature_delta'),links=links[:6],
                           related_paths=[p for p,_ in related.most_common(4)]))
        tools.impact_records=getattr(tools,'impact_records',{})
        tools.impact_records[key]=dict(entry,links=links)
    return result


def graph_walk(retrieval, request, matches):
    """At most one next frontier per depth. Every new graph lookup is charged."""
    direction=request.direction
    if direction not in {'callers','callees'}:
        return []
    endpoint='source' if direction=='callers' else 'target'
    seen={(request.path,request.query)}
    rows=[]
    for _ in range(1,retrieval.budget.graph_depth):
        choices=[(edge.get(endpoint+'_path'),edge.get(endpoint+'_symbol'))
                 for hit in matches for edge in hit.get('relationships',()) if edge]
        seed=next((v for v in choices if all(v) and v not in seen and context_path(v[0])),None)
        if not seed or retrieval.budget.queries >= retrieval.budget.max_queries:
            break
        seen.add(seed)
        result=retrieval.query(seed[1],kind=direction,path=seed[0],side=request.side,
                               providers='graph',capture_previews=False)
        matches=result['matches']
        rows.append(dict(path=seed[0],symbol=seed[1],artifact=result.get('artifact_id'),
                         status=result['graph_status'],locations=[(m['path'],m['line']) for m in matches[:3]
                                if context_path(m['path'])],coverage='partial'))
    return rows
