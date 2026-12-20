"""Bounded static Python binding leads over existing authenticated captures.

No imports/eval, repository crawl, call graph or reachability proof. Only direct
module definitions and unique explicit imports in the supplied source set.
"""
from __future__ import annotations
import ast
import hashlib
import json
from core.review.context_selection import _imports, _module, _shadowed


def bind_arguments(arguments, call):
    """Bind argument SHAPES; never evaluate argument/default expressions."""
    if any(isinstance(a,ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
        return {'binding':'unsupported','reason':'ambiguous argument unpacking'}
    pos=[*arguments.posonlyargs,*arguments.args]; names=[p.arg for p in pos]
    posonly={p.arg for p in arguments.posonlyargs}
    assigned=set(names[:len(call.args)]); extra=len(call.args)>len(pos)
    if extra and arguments.vararg is None:return {'binding':'incompatible','reason':'too many positional arguments','missing':[]}
    seen=set()
    for kw in call.keywords:
        name=kw.arg
        if name in seen:return {'binding':'incompatible','reason':'duplicate keyword argument','missing':[]}
        seen.add(name)
        if name in posonly:
            if arguments.kwarg is not None:continue
            return {'binding':'incompatible','reason':'positional-only keyword','missing':[]}
        if name in assigned:return {'binding':'incompatible','reason':'multiple values for argument','missing':[]}
        if name in names or name in {p.arg for p in arguments.kwonlyargs}:assigned.add(name)
        elif arguments.kwarg is None:return {'binding':'incompatible','reason':'unexpected keyword argument','missing':[]}
    required=names[:len(pos)-len(arguments.defaults)]
    required += [p.arg for p,d in zip(arguments.kwonlyargs,arguments.kw_defaults) if d is None]
    missing=[n for n in required if n not in assigned]
    return {'binding':'incompatible' if missing else 'compatible','missing':missing,
            'reason':'missing required arguments' if missing else 'static argument shape binds'}


def _uncertain_initialization(tree):
    for node in tree.body:
        if not isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
        if node.decorator_list:return True
        for default in (*node.args.defaults,*node.args.kw_defaults):
            if default is not None:
                try:ast.literal_eval(default)
                except (ValueError,TypeError,RecursionError):return True
        for annotation in (node.returns,*(a.annotation for a in (*node.args.posonlyargs,*node.args.args,*node.args.kwonlyargs,*([node.args.vararg] if node.args.vararg else []),*([node.args.kwarg] if node.args.kwarg else [])))):
            if annotation is not None and not (isinstance(annotation,ast.Name) and annotation.id in {'str','int','bool','bytes','list','tuple','dict','float'}):return True
    return False


def binding_facts(observations, snapshot_id, *, view=None, max_files=12, max_facts=32):
    """Authenticate first, then analyze only complete admitted source bodies."""
    if view is None or view.snapshot.id!=snapshot_id:
        return [{'status':'unavailable','reason':'snapshot authentication unavailable'}]
    sources={}; trees={}; facts=[]; omitted=False; conflicts=set()
    paths=sorted({o.path for o in observations if o.path.endswith('.py')})
    def gap(path,side,reason):
        if len(facts)<max_facts:facts.append({'status':'unsupported','path':path,'side':side,'snapshot_id':snapshot_id,'reason':reason})
    for obs in sorted(observations,key=lambda o:(o.path,o.revision_side,o.id)):
        if obs.path not in paths[:max_files]:omitted=True;continue
        if not obs.path.endswith('.py'):continue
        key=(obs.revision_side,obs.path)
        if key in conflicts:continue
        if (obs.snapshot_id!=snapshot_id or obs.status not in ('success','truncated')
                or not view.complete_capture(obs,paths)):
            gap(obs.path,obs.revision_side,'incomplete or unauthenticated source');continue
        if key in sources:
            previous=sources[key]
            if previous.file_sha256!=obs.file_sha256 or not (view.complete_capture(obs,paths) or view.complete_capture(previous,paths)):
                conflicts.add(key);sources.pop(key,None);trees.pop(key,None)
                gap(obs.path,obs.revision_side,'conflicting file identities')
            elif view.complete_capture(obs,paths) and not view.complete_capture(previous,paths):
                try:
                    replacement=ast.parse(obs.text)
                except (SyntaxError,ValueError,RecursionError):
                    gap(obs.path,obs.revision_side,'bounded syntax unavailable')
                    continue
                sources[key]=obs;trees[key]=replacement
            continue
        try:
            if len(obs.text)>64000:raise ValueError('source size')
            tree=ast.parse(obs.text)
            if sum(1 for _ in ast.walk(tree))>5000:raise ValueError('syntax size')
        except (SyntaxError,ValueError,RecursionError):
            gap(obs.path,obs.revision_side,'bounded syntax unavailable');continue
        sources[key]=obs;trees[key]=tree
    for (side,path),tree in sorted(trees.items()):
        obs=sources[(side,path)];imports=_imports(tree,path)
        definitions={}
        for node in tree.body:
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                definitions[node.name]=node if node.name not in definitions else None
        # A mutable/conditional module can replace any otherwise static target.
        module_uncertain=_uncertain_initialization(tree) or any(isinstance(n,(ast.Global,ast.Nonlocal)) for n in ast.walk(tree)) or any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.decorator_list for n in tree.body) or any(not isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.Import,ast.ImportFrom))
            and not (isinstance(n,ast.Expr) and isinstance(n.value,ast.Constant) and isinstance(n.value.value,str)) for n in tree.body)
        wildcard=any(isinstance(n,ast.ImportFrom) and any(a.name=='*' for a in n.names) for n in tree.body)
        import_names={}
        for n in tree.body:
            if isinstance(n,(ast.Import,ast.ImportFrom)):
                for a in n.names:
                    name=a.asname or (a.name.split('.')[0] if isinstance(n,ast.Import) else a.name)
                    import_names[name]=import_names.get(name,0)+1
        for owner in tree.body:
            if not isinstance(owner,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
            def calls(node):
                if node is not owner and isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef,ast.Lambda)):return
                if isinstance(node,ast.Call):yield node
                for child in ast.iter_child_nodes(node):yield from calls(child)
            for call in calls(owner):
                if len(facts)>=max_facts:omitted=True;break
                expression=ast.get_source_segment(obs.text,call) or ''
                raw={'status':'unsupported','snapshot_id':snapshot_id,'side':side,'revision_sha':obs.revision_sha,
                     'path':path,'caller':owner.name,'call_line':call.lineno,'call_end_line':call.end_lineno,
                     'call':expression,'caller_observation':obs.id,'caller_sha256':obs.file_sha256,
                     'limitation':'Argument binding only; argument evaluation, reachability and semantic expectations are not proved.'}
                target=None;target_path=path
                root=call.func.id if isinstance(call.func,ast.Name) else call.func.value.id if isinstance(call.func,ast.Attribute) and isinstance(call.func.value,ast.Name) else ''
                reason='dynamic dispatch or uncertain alias'
                if not module_uncertain and not wildcard and not owner.decorator_list and definitions.get(owner.name) is owner and root and not _shadowed(owner,root):
                    if isinstance(call.func,ast.Name) and root in definitions and root not in import_names:
                        target=definitions[root]
                    elif root in imports and import_names.get(root)==1 and root not in definitions:
                        mod,name=imports[root]
                        if isinstance(call.func,ast.Attribute):
                            name=call.func.attr if name=='' else None
                        matches=[p for s,p in trees if s==side and _module(p)==mod]
                        if name and len(matches)==1:
                            target_path=matches[0]
                            matches=[n for n in trees[(side,target_path)].body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==name]
                            if len(matches)==1:target=matches[0]
                if target is not None and not target.decorator_list:
                    target_tree=trees[(side,target_path)]
                    # Imported modules with writes/effects cannot establish stable identity.
                    unsafe=_uncertain_initialization(target_tree) or any(not isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and not (isinstance(n,ast.Expr) and isinstance(n.value,ast.Constant) and isinstance(n.value.value,str)) for n in target_tree.body) if target_path!=path else False
                    if not unsafe:
                        target_obs=sources[(side,target_path)]
                        raw.update(status='resolved',callee=target.name,callee_path=target_path,
                            callee_line=target.lineno,callee_end_line=target.end_lineno,
                            callee_observation=target_obs.id,callee_sha256=target_obs.file_sha256,
                            signature=ast.dump(target.args,include_attributes=False),**bind_arguments(target.args,call))
                    else:raw['reason']='imported target module has uncertain bindings'
                else:raw['reason']=reason if target is None else 'decorated target'
                raw['id']='CB-'+hashlib.sha256(json.dumps(raw,sort_keys=True).encode()).hexdigest()[:24]
                facts.append(raw)
    if omitted:facts.append({'status':'deferred','snapshot_id':snapshot_id,'reason':'existing bounded file/fact admission exhausted'})
    return facts
