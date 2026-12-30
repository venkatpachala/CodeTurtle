"""Bounded syntax leads over pinned source. No imports or target execution."""
import ast
from dataclasses import asdict

from core.input.impact import context_path
from core.intelligence.python_symbols import definitions_by_name, FUNCTION, first_line, signature_delta, symbol_identity
from core.review.context_selection import (_imports, _module, _call_name, _shadowed, _constructor_member,
                                           _role_candidates, ContextQuestion, capture_window, _function)
from core.repository_knowledge.graph_artifacts import GraphUnavailable, inventory_paths, check_deadline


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


def guarded_import_hints(tree, path, names):
    """Expose type-checking imports without resolving a runtime binding."""
    aliases = _imports(tree, path)
    guards = {name for name, binding in aliases.items() if binding in {
        ('typing', 'TYPE_CHECKING'), ('typing_extensions', 'TYPE_CHECKING')}}
    guards.update(name + '.TYPE_CHECKING' for name, binding in aliases.items()
                  if binding in {('typing', ''), ('typing_extensions', '')})
    for branch in tree.body:
        if not isinstance(branch, ast.If) or _call_name(branch.test) not in guards:
            continue
        for statement in branch.body:
            if not isinstance(statement, (ast.Import, ast.ImportFrom)):
                continue
            imports = _imports(ast.Module(body=[statement], type_ignores=[]), path)
            for name, (module, symbol) in imports.items():
                if name in names:
                    yield dict(name=name, module=module, symbol=symbol, line=statement.lineno,
                               guard_line=branch.lineno, runtime_binding='unestablished')


def literal_dispatch_hint(node, tables):
    """Describe an explicit literal key and source reference, not a call edge."""
    lookup = node.func
    if not isinstance(lookup, ast.Subscript) or not isinstance(lookup.slice, ast.Constant):
        return None
    key = lookup.slice.value
    if type(key) is not str or len(key) > 80:
        return None
    table = tables.get(lookup.value.id) if isinstance(lookup.value, ast.Name) else lookup.value
    if not isinstance(table, ast.Dict) or len(table.keys) > 24:
        return None
    matches = [value for entry, value in zip(table.keys, table.values)
               if isinstance(entry, ast.Constant) and type(entry.value) is str and entry.value == key]
    if len(matches) != 1 or any(entry is None for entry in table.keys):
        return None
    target = _call_name(matches[0])
    if target and len(target) <= 160:
        return dict(line=node.lineno, table_line=table.lineno, boundary='literal_dispatch',
                    key=key, reference=target, reachability='unresolved')


def dispatch_hints(tree):
    """Preserve literal argv and dispatch table clues without following runtime edges."""
    for scope in ast.walk(tree):
        if not isinstance(scope, FUNCTION):
            continue
        constants = {}
        tables = {}
        for stmt in scope.body:
            if isinstance(stmt, ast.Assign) and len(stmt.targets)==1 and isinstance(stmt.targets[0], ast.Name):
                name = stmt.targets[0].id
                if isinstance(stmt.value, ast.Dict) and all(
                    type(other.ctx) is ast.Load or other is stmt.targets[0]
                    for other in ast.walk(scope) if isinstance(other, ast.Name) and other.id == name
                ):
                    tables[name] = stmt.value
                else:
                    tables.pop(name, None)
                if (isinstance(stmt.value, ast.Constant) and type(stmt.value.value) is str and
                        sum(isinstance(n, ast.Name) and n.id==name and isinstance(n.ctx, ast.Store)
                            for n in ast.walk(scope)) == 1):
                    constants[name] = stmt.value.value
            for node in ast.walk(stmt):
                if not isinstance(node, ast.Call):
                    continue
                dispatch = literal_dispatch_hint(node, tables)
                if dispatch:
                    yield dispatch
                if not node.args:
                    continue
                if _call_name(node.func) not in {'subprocess.run','subprocess.Popen','subprocess.call','os.system'}:
                    continue
                args = node.args[0]
                values = args.elts if isinstance(args, (ast.Tuple, ast.List)) else [args]
                yield dict(line=node.lineno, boundary=_call_name(node.func), reachability='unresolved',
                           argv=[(v.value if isinstance(v,ast.Constant) and type(v.value) is str
                                  else constants.get(getattr(v,'id',''), '?'))[:80] for v in values[:6]])


def _parent_declaration(index, origin, name, deadline):
    """Navigate one explicit, transparent subclass to a named declaration."""
    from core.intelligence.call_binding import _scope_binds, _explicit_member_write

    child, _, method = name.rpartition('.')
    if not child.isidentifier() or not method.isidentifier():
        return None
    tree = origin.syntax.tree
    children = origin.syntax.definitions[0].get(child, ())
    if len(children) != 1 or not isinstance(children[0], ast.ClassDef):
        return None
    node = children[0]
    if (node not in tree.body or node.decorator_list or node.keywords or len(node.bases) != 1
            or _scope_binds(tree.body, child, allowed=(node,))
            or _explicit_member_write(tree, child, method)
            or not all(isinstance(stmt, ast.Pass) or
                       isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)
                       for stmt in node.body)):
        return None
    parent = _call_name(node.bases[0])
    if not parent or _explicit_member_write(tree, parent, method):
        return None
    target = origin
    if parent.split('.')[0] in _imports(tree, origin.source.path):
        resolved = index.resolve_import(origin, parent, deadline)
        if not resolved:
            return None
        target, parent = resolved
    runtime = target.syntax.definitions[0]
    owners = runtime.get(parent, ())
    symbol = parent + '.' + method
    declarations = runtime.get(symbol, ())
    body = target.syntax.tree.body
    if (len(owners) != 1 or not isinstance(owners[0], ast.ClassDef)
            or owners[0] not in body or owners[0].decorator_list or owners[0].keywords
            or _scope_binds(body, parent, allowed=owners)
            or (target is origin and owners[0].lineno >= node.lineno)
            or len(declarations) != 1 or not isinstance(declarations[0], FUNCTION)
            or declarations[0].decorator_list or declarations[0] not in owners[0].body
            or _scope_binds(owners[0].body, method, allowed=declarations)
            or _explicit_member_write(target.syntax.tree, parent, method)):
        return None
    return target, symbol


def structural_lookup(tools, request, retrieval, deadline):
    path, side, name = request.path, request.side, request.query
    index = retrieval.python_index
    paths, _ = index.inventory(side, deadline)
    if path not in paths or not path.endswith('.py'):
        return dict(status='denied', error='outside_python_inventory')
    origin = index.read(path, side, deadline=deadline,
                        bounded=request.tool == 'find_value_consumers' and name.isidentifier())
    source, tree = origin.source, origin.syntax.tree
    meta = {'resolution':'syntactic_lead', 'runtime_dispatch':'unestablished'}
    uncertain = dict(status='unavailable', error='ambiguous_or_unsupported_binding',
                     hint='Search a specific import, assignment or consumer on this revision.')
    if request.tool == 'find_references':
        if len(origin.syntax.definitions[0].get(name, ())) != 1:
            return uncertain
        from core.repository_knowledge.callback_paths import command_key
        command = command_key(origin.syntax.definitions[0][name][0])
        references, omitted = index.references(path, name, side, deadline, callbacks=True, command=command)
        if not references:
            return uncertain | {'omitted': omitted}
        chosen = references[0]
        source = chosen.source
        path, first, last = source.path, chosen.first, chosen.last
        resolution = ('possible_command_dispatch' if chosen.kind == 'possible_command_dispatch'
                      else 'explicit_import_reference')
        meta.update(resolution=resolution, omitted=omitted or len(references) > 6,
                    locations=[dict(path=ref.source.path, first=ref.first, last=ref.last,
                                    line=ref.line, column=ref.column, scope=ref.scope, kind=ref.kind)
                               for ref in references[:6]])
    elif request.tool == 'find_callers':
        if len(_function(tree,name)) != 1:
            return uncertain
        question=ContextQuestion(tools.snapshot.id,source.revision_sha,'navigation',path,name,side,
                                 'callers','caller_contract','model_request')
        # The lexical scan is one charged lookup. The selector uses source roles,
        # never a same-spelling hit as the actual caller.
        result = retrieval._lexical_index(side).search(name)
        choices, sources = _role_candidates(tools,question,result,tree,retrieval,deadline)
        if not choices:
            references, omitted = index.callers(path, name, side, deadline) if name.isidentifier() else ([], False)
            if not references:
                return uncertain | {'omitted': omitted or result.get('truncated', False)}
            chosen = references[0]
            source = chosen.source
            path, first, last = source.path, chosen.first, chosen.last
            meta.update(resolution='explicit_import_call_site', omitted=omitted or len(references) > 6,
                        locations=[(ref.source.path, ref.first, ref.last) for ref in references[:6]],
                        relationships=[dict(line=ref.line, scope=ref.scope, source_path=ref.source.path,
                                            target_path=ref.target_path, target_symbol=ref.target_symbol,
                                            runtime_dispatch='unestablished') for ref in references[:6]])
        else:
            from core.change_units import unit_kind
            quality = result.get('candidate_quality', {})
            choices.sort(key=lambda c: (quality.get(c, 0), unit_kind(c[0]) == 'test',
                                        c[0] in retrieval.changed))
            path, first, last = choices[0]
            source = sources[path]
            meta.update(locations=choices[:6], omitted=len(choices)>6 or result.get('truncated',False),
                        relationships=result.get('source_navigation',[])[:6])
            if quality.get((path, first, last)):
                meta['resolution'] = 'ambiguous_receiver_lead'
    elif request.tool == 'compare_signatures' and name == '<module>':
        from core.intelligence.change_impact import operation_impact

        if path not in retrieval.changed or getattr(tools.provider, 'context_inventory_limited', False):
            return uncertain
        other = 'base' if side == 'head' else 'head'
        other_paths, _ = index.inventory(other, deadline)
        pair = {side: tree, other: None}
        revisions = {side: dict(sha=source.revision_sha, file_sha256=source.content_sha256)}
        if path in other_paths:
            opposite = index.read(path, other, deadline=deadline, bounded=True)
            pair[other] = opposite.syntax.tree
            revisions[other] = dict(sha=opposite.source.revision_sha, file_sha256=opposite.source.content_sha256)
        size = len(source.content.splitlines())
        if request.line > size:
            return uncertain
        first, last = max(1, request.line - 2), min(size, request.line + 2)
        meta.update(resolution='module_impact_lead', revisions=revisions,
                    change_impact=operation_impact(pair['base'], pair['head'],
                                                   deadline_check=lambda: check_deadline(deadline)))
    elif request.tool == 'trace_value_origin':
        from core.review.repository_flow import trace_origin

        found = trace_origin(index, origin, name, request.line, deadline)
        if found is None:
            return dict(status='unavailable', error='no_bounded_value_origin')
        endpoint, edges = found
        source = endpoint.file.source
        path, first, last = source.path, first_line(endpoint.operation), endpoint.operation.end_lineno
        meta.update(resolution='value_origin_lead', relationship=dict(path=edges, line=endpoint.line))
    elif request.tool == 'find_value_consumers':
        from core.review.context_selection import changed_lines
        from core.review.value_navigation import changed_value_seeds, consumer_leads

        groups = [changed_lines(unit, tools.index)[side] for unit in tools.bundle.units
                  if (unit.get('path') if isinstance(unit, dict) else unit.path) == path]
        changes = [lines for lines in groups if request.line in lines]
        anchored = ()
        changed = set().union(*groups)
        from core.review.value_navigation import receiver_anchors, receiver_field_operation

        if '.' in name and not origin.syntax.definitions[0].get(name):
            found = receiver_field_operation(tree, name, changed, request.line, deadline)
            if found is not None:
                operation, anchored = found
                meta.update(requested_symbol=name, anchor_resolution='exact_receiver_field_write',
                            requested_line=request.line, source_seed=asdict(anchored[0]))
                changes, name = [changed], operation
        if not changes and '.' in name:
            anchored = receiver_anchors(tree, name, changed, request.line, deadline=deadline)
            if len(anchored) == 1:
                changes = [changed]
                meta.update(anchor_resolution='changed_receiver_dependency',
                            requested_line=request.line, source_seed=asdict(anchored[0]))
        if len(changes) != 1:
            return dict(status='unavailable', error='ambiguous_or_missing_changed_anchor',
                        candidate_anchors=[asdict(seed) for seed in anchored])
        from core.review.repository_flow import trace_forward, trace_return

        flow = None
        resolution = 'value_flow_lead'
        if name.isidentifier():
            from core.review.default_flow import forwarded_default

            flow = forwarded_default(index, origin, name, changes[0], deadline)
            if flow is not None:
                resolution = 'default_argument_consumer_lead'
            else:
                flow = trace_forward(index, origin, name, changes[0], deadline)
                if flow is None:
                    flow = trace_return(index, origin, name, changes[0], deadline)
        else:
            seeds = anchored or changed_value_seeds(tree, name, changes[0], deadline=deadline)
            leads = [lead for lead in consumer_leads(tree, name, seeds, deadline=deadline)
                     if lead.symbol != name]
            from core.review.repository_flow import trace_registration

            flow = trace_registration(origin, name, leads, deadline)
            if flow is None:
                flow = trace_forward(index, origin, name, changes[0], deadline, attribute_leads=leads)
            else:
                resolution = 'stored_value_consumer_lead'
        if flow is not None:
            source, node, relationship = flow
            path, first, last = source.path, first_line(node), node.end_lineno
            text = source.content.decode('utf-8').splitlines()
            if len('\n'.join(text[first-1:last])) > 700:
                return dict(status='unavailable', error='source_clipped')
            meta.update(resolution=resolution, relationship=relationship, complete_operation=True)
        elif name.isidentifier():
            return dict(status='unavailable', error='no_bounded_downstream_consumer')
        else:
            if not leads:
                return dict(status='unavailable', error='no_bounded_downstream_consumer')
            lines = source.content.decode('utf-8').splitlines()
            lead = next((item for item in leads if item.end_line - item.start_line < 100
                         and len('\n'.join(lines[item.start_line-1:item.end_line])) <= 4000), None)
            if lead is None:
                return dict(status='unavailable', error='source_clipped')
            first, last = lead.start_line, lead.end_line
            complete = len('\n'.join(lines[first-1:last])) <= 700
            if not complete:
                # Preserve the anchored use even when its enclosing operation
                # would crowd the proof. This is explicitly a partial window.
                first, last = max(first, lead.line - 2), min(last, lead.line + 2)
                while last > lead.line and not lines[last - 1]:
                    last -= 1
            meta.update(resolution='attribute_consumer_lead', relationship=asdict(lead),
                        complete_operation=complete, omitted=not complete or len(leads) > 1)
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
                imported = name.split('.')[0] in _imports(tree, path)
                if imported or request.tool == 'resolve_import':
                    resolved = index.resolve_import(origin, name, deadline,
                                                    operation=owners[0] if request.tool == 'find_callees' else None,
                                                    qualified=True)
                    if resolved is None:
                        return uncertain
                    target, target_name = resolved
                    if request.tool == 'resolve_import':
                        initial = destination(tree, path, name, paths)
                        if len(initial) == 1 and initial[0] != (target.source.path, target_name):
                            meta['reexport'] = {'path': initial[0][0], 'symbol': initial[0][1],
                                                'revision_sha': source.revision_sha}
                    targets = [(target.source.path, target_name)]
                else:
                    targets = destination(tree, path, name, paths)
            if len(targets) != 1:
                return uncertain | {'locations': sorted(targets)[:6]}
            path, name = targets[0]
            origin = index.read(path, side, deadline=deadline)
            source, tree = origin.source, origin.syntax.tree
        runtime, declarations = origin.syntax.definitions
        matches = runtime.get(name, ())
        if not matches and request.tool == 'find_symbol':
            inherited = _parent_declaration(index, origin, name, deadline)
            if inherited:
                origin, name = inherited
                source, tree = origin.source, origin.syntax.tree
                path = source.path
                runtime, declarations = origin.syntax.definitions
                matches = runtime[name]
                meta.update(resolution='single_parent_declaration_lead', requested_symbol=request.query)
        if not matches and request.tool == 'find_symbol':
            _, sites = origin.syntax.binding_sites(name, deadline)
            if not sites:
                return uncertain
            _, first_site = next((r for r in sites if r[0] in {'parameter', 'write', 'import'}), sites[0])
            first = first_site.lineno
            last = first_site.end_lineno
            meta.update(resolution='lexical_scope_sites', omitted=len(sites) > 8,
                        locations=[dict(kind=kind, line=site.lineno, end_line=site.end_lineno,
                                        column=site.col_offset) for kind, site in sites[:8]])
        elif len(matches) != 1:
            return uncertain | {'locations': [(first_line(n), n.end_lineno) for n in matches[:6]]}
        else:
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
            if request.tool == 'compare_signatures':
                from core.intelligence.change_impact import operation_impact

                other = 'base' if side == 'head' else 'head'
                other_paths, _ = index.inventory(other, deadline)
                complete = not getattr(tools.provider, 'context_inventory_limited', False)
                if not isinstance(node, FUNCTION) or not complete:
                    return uncertain
                pair = {side: node, other: None}
                if path in other_paths:
                    other_file = index.read(path, other, deadline=deadline)
                    nodes, stubs = other_file.syntax.definitions
                    others = nodes.get(name, ())
                    if (len(others) > 1 or (not others and name in stubs)
                            or (others and not isinstance(others[0], FUNCTION))):
                        return uncertain
                    if others:
                        pair[other] = others[0]
                        meta.update(comparison=signature_delta(pair['base'], pair['head']),
                                    other_identity=symbol_identity(tools.snapshot, other_file.source, name, others[0]))
                meta['change_impact'] = operation_impact(pair['base'], pair['head'],
                                                         deadline_check=lambda: check_deadline(deadline))
    check_deadline(deadline)
    if request.tool == 'find_symbol' and meta.get('identity'):
        lines = source.content.decode('utf-8').splitlines()
        if last - first >= 100 or len('\n'.join(lines[first-1:last])) > 4000:
            # A declaration page is a lead. Continue by exact read_source
            # line without changing the original operation's proof scope.
            if not isinstance(node, FUNCTION) or node.body[0].lineno <= node.lineno:
                return dict(status='unavailable', error='source_clipped')
            end = last
            last = node.body[0].lineno - 1
            meta.update(omitted=True, complete_operation=False, operation_end=end,
                        continuation=dict(tool='read_source', line=last + 1))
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
            entry = dict(path=path,symbol=name,sides={},omissions={},authority='navigation_only')
            pair = {}
            for side in ('base','head'):
                try:
                    with retrieval.budget.active("retrieval"):
                        check_deadline(retrieval.budget.deadline())
                        indexed = retrieval.python_index.read(path, side, deadline=retrieval.budget.deadline())
                        source, tree = indexed.source, indexed.syntax.tree
                        runtime, stubs = indexed.syntax.definitions
                        if len(runtime.get(name,())) != 1:
                            entry['omissions'][side] = 'operation_identity_unavailable'
                            continue
                        node=runtime[name][0]
                        identity=symbol_identity(tools.snapshot,source,name,node)
                        declarations = [symbol_identity(tools.snapshot,source,name,n,'overload')
                                        for n in stubs.get(name,())[:16]]
                        names={n.id for n in ast.walk(node) if isinstance(n,ast.Name)}
                        imports={k:v for k,v in _imports(tree,path).items() if k in names}
                        details=dict(identity=identity, declarations=declarations,
                            declarations_omitted=len(stubs.get(name,()))-len(declarations),
                            parameters=[p.arg for p in (*node.args.posonlyargs,*node.args.args,*node.args.kwonlyargs)]
                                       if isinstance(node,FUNCTION) else [],
                            imports=dict(islice(imports.items(),12)),
                            guarded_imports=list(islice(guarded_import_hints(tree,path,names),4)),
                            calls=list(dict.fromkeys(_call_name(n.func) or '<dynamic>'
                                       for n in ast.walk(node) if isinstance(n,ast.Call)))[:16],
                            dispatch=list(islice(dispatch_hints(ast.Module(body=[node],type_ignores=[])),4)))
                    pair[side] = node
                    entry['sides'][side] = details
                except GraphUnavailable:
                    entry['omissions'][side] = 'retrieval_deadline'
                except (ValueError, InputError, UnicodeError, RecursionError, SyntaxError):
                    entry['omissions'][side] = 'operation_source_unavailable'
            if len(pair)==2:
                try:
                    with retrieval.budget.active("retrieval"):
                        delta = signature_delta(pair['base'],pair['head'])
                    entry['signature_delta'] = delta
                    entry['flow_seed'] = any(isinstance(stmt, ast.Return) or (
                        isinstance(stmt, (ast.Assign, ast.AnnAssign))
                        and isinstance(stmt.value, (ast.Constant, ast.IfExp)))
                        for node in pair.values() if isinstance(node, FUNCTION) for stmt in node.body
                    ) and any(details['imports'] for details in entry['sides'].values())
                    entry['imports_changed'] = entry['sides']['base']['imports'] != entry['sides']['head']['imports']
                except GraphUnavailable:
                    entry['omissions']['signature_delta'] = 'retrieval_deadline'
            retrieval.navigation[key]=entry
        entry=retrieval.navigation[key]
        links=[{'side':r['question']['side'],'role':r['question']['role'],
                'status':r['role_status'],'observations':r.get('observation_refs',[])}
               for r in records if r['question']['path']==path and r['question']['symbol']==name]
        # Mentioned changed operations outrank other definitions. Each distinct
        # path gets one position, regardless of the number of repeated matches.
        compact={s:dict(lines=[v['identity']['first'],v['identity']['last']],
                        id=v['identity']['id'],args=v['parameters'][:12],
                        imports=v['imports'],guarded_imports=v['guarded_imports'],
                        calls=v['calls'][:6],dispatch=v['dispatch'])
                 for s,v in entry['sides'].items()}
        packet = dict(path=path,symbol=name,scope='navigation_only',sides=compact,
                      signature_delta=entry.get('signature_delta'),links=links[:6],
                      related_paths=[p for p,_ in related.most_common(4)])
        if entry.get('omissions'):
            packet['omissions'] = entry['omissions']
        result.append(packet)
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
