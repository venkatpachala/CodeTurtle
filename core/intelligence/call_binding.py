"""Bounded static Python binding leads over existing authenticated captures.

No imports/eval, repository crawl, call graph or reachability proof. Only direct
module definitions and unique explicit imports in the supplied source set.
"""
from __future__ import annotations
import ast
from dataclasses import dataclass
import hashlib
import json
from typing import Literal

from core.input.snapshot import InputError
from core.intelligence.python_symbols import DEFINITION, definitions_by_name, first_line
from core.review.context_selection import _imports, _module, _shadowed


class BindingUnsupported(ValueError):
    """An unavailable calculation or incompatible call shape."""

    def __init__(self, reason, status="unsupported", *, missing=()):
        super().__init__(reason)
        self.reason = reason
        self.status = status
        self.missing = missing


@dataclass(frozen=True)
class SelectedCallable:
    symbol: str
    node: ast.FunctionDef
    mode: Literal["function", "instance", "static", "class"]


@dataclass(frozen=True)
class ArgumentOrigin:
    kind: Literal["positional", "keyword", "default", "receiver", "varargs", "kwargs"]
    position: int | None = None

    def packet(self):
        result = {"kind": self.kind}
        if self.position is not None:
            result["position"] = self.position
        return result


@dataclass(frozen=True)
class InvocationBinding:
    values: dict[str, object]
    origins: dict[str, ArgumentOrigin]
    receiver: str | None


@dataclass
class _Shape:
    expressions: dict[str, ast.expr]
    origins: dict[str, ArgumentOrigin]
    positional_targets: list[str]
    keyword_targets: dict[str, str]


def _arrange(arguments, call, receiver=False):
    """Bind syntax and provenance only. Expression interpretation is separate."""
    if any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
        raise BindingUnsupported("ambiguous_argument_unpacking")
    pos = [*arguments.posonlyargs, *arguments.args]
    names = [p.arg for p in pos]
    positional_only = {p.arg for p in arguments.posonlyargs}
    keyword_only = {p.arg for p in arguments.kwonlyargs}
    offset = int(receiver)
    extra = call.args[len(pos)-offset:]
    if extra and arguments.vararg is None:
        raise BindingUnsupported("too_many_positional_arguments", "incompatible")
    bindings = _Shape({}, {}, [], {})
    if receiver:
        if not pos:
            raise BindingUnsupported("missing_receiver_parameter")
        bindings.origins[names[0]] = ArgumentOrigin("receiver")
    for index, (name, expression) in enumerate(zip(names[offset:], call.args), 1):
        bindings.expressions[name] = expression
        bindings.origins[name] = ArgumentOrigin("positional", index)
        bindings.positional_targets.append(name)
    if arguments.vararg:
        name = arguments.vararg.arg
        bindings.expressions[name] = ast.Tuple(elts=extra, ctx=ast.Load())
        bindings.origins[name] = ArgumentOrigin("varargs")
        bindings.positional_targets.extend([name]*len(extra))
    keywords = {}
    for kw in call.keywords:
        name = kw.arg
        if name in bindings.keyword_targets:
            raise BindingUnsupported("duplicate_keyword_argument", "incompatible")
        if name in positional_only or name not in names and name not in keyword_only:
            # A positional-only spelling can still occur inside **kwargs.
            if arguments.kwarg is None:
                reason = "positional_only_keyword" if name in positional_only else "unexpected_keyword_argument"
                raise BindingUnsupported(reason, "incompatible")
            keywords[name] = kw.value
            bindings.keyword_targets[name] = arguments.kwarg.arg
            continue
        if name in bindings.origins:
            raise BindingUnsupported("multiple_values_for_argument", "incompatible")
        bindings.expressions[name] = kw.value
        bindings.origins[name] = ArgumentOrigin("keyword")
        bindings.keyword_targets[name] = name
    if arguments.kwarg:
        name = arguments.kwarg.arg
        bindings.expressions[name] = ast.Dict(keys=[ast.Constant(k) for k in keywords], values=list(keywords.values()))
        bindings.origins[name] = ArgumentOrigin("kwargs")
    start = len(names) - len(arguments.defaults)
    defaults = [*zip(names, [None]*start + arguments.defaults),
                *zip((p.arg for p in arguments.kwonlyargs), arguments.kw_defaults)]
    missing = []
    for name, expression in defaults:
        if name in bindings.origins:
            continue
        if expression is None:
            missing.append(name)
        else:
            bindings.expressions[name] = expression
            bindings.origins[name] = ArgumentOrigin("default")
    if missing:
        raise BindingUnsupported("missing_required_arguments", "incompatible", missing=missing)
    return bindings


def bind_arguments(arguments, call):
    """Bind argument shapes, leaving values and defaults unevaluated."""
    try:
        _arrange(arguments, call)
    except BindingUnsupported as exc:
        if exc.status == "unsupported":
            return {"binding": "unsupported", "reason": "ambiguous argument unpacking"}
        wording = "positional-only keyword" if exc.reason == "positional_only_keyword" else exc.reason.replace("_", " ")
        return {"binding": "incompatible", "reason": wording, "missing": list(exc.missing)}
    return {"binding": "compatible", "reason": "static argument shape binds", "missing": []}


def _scope_nodes(statements):
    pending = list(statements)
    while pending:
        node = pending.pop()
        yield node
        if not isinstance(node, (*DEFINITION, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            pending.extend(ast.iter_child_nodes(node))


def _scope_binds(statements, name, *, allowed=()):
    for node in _scope_nodes(statements):
        if node in allowed:
            continue
        if isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, (ast.Store, ast.Del)):
            return True
        if isinstance(node, (*DEFINITION, ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name == name:
            return True
        if isinstance(node, ast.MatchMapping) and node.rest == name:
            return True
        if isinstance(node, (ast.Import, ast.ImportFrom)) and any(
            alias.name == "*" or (alias.asname or alias.name.split(".")[0]) == name for alias in node.names
        ):
            return True
    return False


def _explicit_member_write(tree, owner, name):
    for node in _scope_nodes(tree.body):
        if (isinstance(node, ast.Attribute) and isinstance(node.ctx, (ast.Store, ast.Del))
                and isinstance(node.value, ast.Name) and node.value.id == owner and node.attr == name):
            return True
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in {"setattr", "delattr"} and len(node.args) >= 2
                and isinstance(node.args[0], ast.Name) and node.args[0].id == owner
                and isinstance(node.args[1], ast.Constant) and node.args[1].value == name):
            return True
    return False


def select_callable(source, symbol):
    """Select a direct synchronous runtime definition in already trusted source.

    The result describes an ordinary Python binding convention under a stable
    callable assumption. Import success, monkey patching, receiver validity and
    annotations remain outside this syntax check.
    """
    if len(source) > 200_000:
        raise BindingUnsupported("source_size_limit")
    try:
        return select_callable_from_tree(ast.parse(source), symbol)
    except BindingUnsupported:
        raise
    except (SyntaxError, ValueError, RecursionError):
        raise BindingUnsupported("bounded_syntax_unavailable") from None

def select_callable_from_tree(tree, symbol):
    """Reuse the same declaration checks with an already authenticated parse."""
    parts = symbol.split(".")
    if len(parts) not in (1, 2) or any(not part.isidentifier() for part in parts):
        raise BindingUnsupported("unsupported_operation_scope")
    if sum(1 for _ in ast.walk(tree)) > 25_000:
        raise BindingUnsupported("syntax_size_limit")
    runtime, declarations = definitions_by_name(tree)
    occurrences = runtime.get(symbol, ())
    if len(occurrences) != 1 or not isinstance(occurrences[0], ast.FunctionDef):
        raise BindingUnsupported("unestablished_runtime_definition")
    node = occurrences[0]
    methods = len(parts) == 2
    scope = tree.body
    mode = "function"
    if methods:
        class_nodes = runtime.get(parts[0], ())
        if len(class_nodes) != 1 or not isinstance(class_nodes[0], ast.ClassDef) or class_nodes[0] not in tree.body:
            raise BindingUnsupported("unestablished_class_definition")
        owner = class_nodes[0]
        ordinary_base = (
            not owner.bases or len(owner.bases) == 1 and isinstance(owner.bases[0], ast.Name)
            and owner.bases[0].id == "object" and not _scope_binds(tree.body, "object")
        )
        if not ordinary_base or owner.keywords or owner.decorator_list or _scope_binds(tree.body, owner.name, allowed=(owner,)):
            raise BindingUnsupported("dynamic_class_dispatch")
        scope = owner.body
        if any(
            _scope_binds(scope, name) or _explicit_member_write(tree, owner.name, name)
            for name in ("__getattribute__", "__getattr__", "__bases__")
        ):
            raise BindingUnsupported("dynamic_class_dispatch")
        if _explicit_member_write(tree, owner.name, node.name):
            raise BindingUnsupported("explicit_operation_rebinding")
        mode = "instance"
        if node.decorator_list:
            descriptor = node.decorator_list[0]
            if len(node.decorator_list) != 1 or not isinstance(descriptor, ast.Name) or descriptor.id not in {"staticmethod", "classmethod"}:
                raise BindingUnsupported("unsupported_runtime_decorator")
            if _scope_binds(scope, descriptor.id) or _scope_binds(tree.body, descriptor.id):
                raise BindingUnsupported("shadowed_method_decorator")
            mode = "static" if descriptor.id == "staticmethod" else "class"
    elif node.decorator_list:
        raise BindingUnsupported("unsupported_runtime_decorator")
    stubs = tuple(declarations.get(symbol, ()))
    for stub in stubs:
        separators = [d for d in stub.decorator_list if isinstance(d, ast.Name) and d.id in {"staticmethod", "classmethod"}]
        expected = "staticmethod" if mode == "static" else "classmethod" if mode == "class" else None
        if len(stub.decorator_list) != 1 and (
            len(stub.decorator_list) != 2 or len(separators) != 1 or separators[0].id != expected
        ):
            raise BindingUnsupported("unsupported_overload_decorator")
    if node not in scope or any(stub not in scope for stub in stubs):
        raise BindingUnsupported("non_direct_definition")
    if _scope_binds(scope, node.name, allowed=(node, *stubs)):
        raise BindingUnsupported("explicit_operation_rebinding")
    arguments = node.args
    parameters = [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs,
                  *(a for a in (arguments.vararg, arguments.kwarg) if a is not None)]
    if len({p.arg for p in parameters}) != len(parameters):
        raise BindingUnsupported("invalid_signature")
    return SelectedCallable(symbol, node, mode)


def _invocation_shape(target, call, assume_bound=False):
    if not isinstance(call, ast.Call) or len(call.args) + len(call.keywords) > 32:
        raise BindingUnsupported("unsupported_invocation_shape")
    syntactic_name = call.func
    if target.mode == "function":
        if not isinstance(syntactic_name, ast.Name) or syntactic_name.id != target.node.name:
            raise BindingUnsupported("unsupported_invocation_target")
    elif (
        not isinstance(syntactic_name, ast.Attribute)
        or not isinstance(syntactic_name.value, ast.Name)
        or syntactic_name.attr != target.node.name
    ):
        if not (assume_bound and isinstance(syntactic_name, ast.Name) and syntactic_name.id == target.node.name):
            raise BindingUnsupported("unestablished_bound_receiver")
    elif target.mode == "instance" and syntactic_name.value.id == target.symbol.split(".")[0]:
        raise BindingUnsupported("unestablished_bound_receiver")
    return _arrange(target.node.args, call, receiver=target.mode in {"instance", "class"})


def _literal(expression, depth=0):
    if depth > 6:
        raise BindingUnsupported("literal_depth_limit")
    if isinstance(expression, ast.Constant):
        value = expression.value
        if value is None or type(value) is bool:
            return value
        if type(value) is int and abs(value) <= 1_000_000:
            return value
        if type(value) is str and len(value) <= 256:
            return value
    elif isinstance(expression, ast.UnaryOp) and isinstance(expression.op, (ast.UAdd, ast.USub)):
        value = _literal(expression.operand, depth+1)
        if type(value) is int:
            return -value if isinstance(expression.op, ast.USub) else value
    elif isinstance(expression, (ast.List, ast.Tuple)) and len(expression.elts) <= 16:
        values = [_literal(v, depth+1) for v in expression.elts]
        return tuple(values) if isinstance(expression, ast.Tuple) else values
    elif isinstance(expression, ast.Dict) and len(expression.keys) <= 16:
        keys = [_literal(k, depth+1) for k in expression.keys]
        if all(type(k) is str for k in keys):
            return dict(zip(keys, (_literal(v, depth+1) for v in expression.values)))
    raise BindingUnsupported("unsupported_literal_value")


def _bounded_literal(expression):
    if sum(1 for _ in ast.walk(expression)) > 256:
        raise BindingUnsupported("literal_size_limit")
    return _literal(expression)


def bind_invocation(target, call):
    """Bind only explicit bounded literals. The implicit receiver stays unbound."""
    shape = _invocation_shape(target, call)
    values = {}
    for name, expression in shape.expressions.items():
        try:
            values[name] = _bounded_literal(expression)
        except BindingUnsupported:
            kind = shape.origins[name].kind
            raise BindingUnsupported("unsupported_default_value" if kind == "default" else "unsupported_argument_value") from None
    receiver = next((name for name, origin in shape.origins.items() if origin.kind == "receiver"), None)
    return InvocationBinding(values, shape.origins, receiver)


def source_bound_callable(observation, view, symbol):
    """Select a runtime operation wholly inside one authenticated directional capture."""
    path, side = observation.path, observation.revision_side
    if not view.authenticate(observation, (path,)):
        raise BindingUnsupported("unauthenticated_source")
    try:
        source = view.provider.read(view.snapshot, path, side)
        if (
            (source.path, source.side, source.snapshot_id, source.revision_sha)
            != (path, side, view.snapshot.id, observation.revision_sha)
            or source.content_sha256 != observation.file_sha256
            or hashlib.sha256(source.content).hexdigest() != source.content_sha256
        ):
            raise BindingUnsupported("unauthenticated_source")
        target = select_callable(source.content.decode("utf-8"), symbol)
    except (InputError, UnicodeError):
        raise BindingUnsupported("authenticated_source_unavailable") from None
    first, last = first_line(target.node), target.node.end_lineno
    if observation.start_line > first or observation.end_line < last:
        raise BindingUnsupported("incomplete_operation_source")
    evidence = {"observation_id": observation.id, "path": path, "side": side,
                "revision_sha": observation.revision_sha, "file_sha256": observation.file_sha256,
                "start_line": first, "end_line": last}
    return target, evidence


def _directional_shape(target, call, evidence, assume_bound):
    side = dict(source=evidence, mode=target.mode)
    try:
        shape = _invocation_shape(target, call, assume_bound=assume_bound)
    except BindingUnsupported as exc:
        if exc.status != "incompatible":
            raise
        return dict(side, binding=exc.status, reason=exc.reason, missing=list(exc.missing)), None
    return dict(side, binding="compatible", origins={name: origin.packet() for name,origin in shape.origins.items()},
                positional_targets=shape.positional_targets, keyword_targets=shape.keyword_targets), shape


def _opaque_arguments(call):
    rows = []
    arguments = [
        *((arg, {"kind": "positional", "position": pos}) for pos,arg in enumerate(call.args, 1)),
        *((kw.value, {"kind": "keyword", "keyword": kw.arg}) for kw in call.keywords),
    ]
    for expression, identity in arguments:
        try:
            _bounded_literal(expression)
        except BindingUnsupported:
            rows.append(identity)
    return rows


def compare_call_binding(before, after, symbol, call, *, view, assume_bound=False):
    """Derive conditional call-shape facts from exact BASE and HEAD captures.

    A caller-supplied expression is a hypothetical invocation, with no claim
    about real dispatch, public reachability, authority or program outcomes.
    """
    if view is None or (before.revision_side, after.revision_side) != ("base", "head") or before.path != after.path:
        return {"status": "unsupported", "reason": "invalid_directional_source"}
    try:
        if isinstance(call, str):
            if len(call) > 2_000:
                raise BindingUnsupported("invocation_size_limit")
            call = ast.parse(call, mode="eval").body
        old, new = (source_bound_callable(o, view, symbol) for o in (before,after))
        base, left = _directional_shape(old[0], call, old[1], assume_bound)
        head, right = _directional_shape(new[0], call, new[1], assume_bound)
    except BindingUnsupported as exc:
        return {"status": "unsupported", "reason": exc.reason}
    except (SyntaxError, ValueError, RecursionError):
        return {"status": "unsupported", "reason": "bounded_invocation_unavailable"}
    positional, keyword, omitted = [], [], []
    if left is None:
        consequence = "base_call_shape_incompatible"
    elif right is None:
        consequence = "head_call_shape_incompatible"
    else:
        positional = [{"position": i, "base": a, "head": b}
                      for i,(a,b) in enumerate(zip(left.positional_targets,right.positional_targets), 1) if a != b]
        keyword = [{"keyword": k, "base": a, "head": right.keyword_targets[k]}
                   for k,a in left.keyword_targets.items() if a != right.keyword_targets[k]]
        omitted = [name for name,origin in right.origins.items() if origin.kind == "default"
                   and left.origins.get(name, ArgumentOrigin("default")).kind in {"positional","keyword"}]
        consequence = "changed_parameter_binding" if positional or keyword else "supplied_parameter_binding_unchanged"
    return {"status": "conditional", "snapshot_id": view.snapshot.id, "symbol": symbol, "base": base, "head": head,
            "positional_rebindings": positional, "keyword_rebindings": keyword, "omitted_parameters": omitted,
            "opaque_arguments": _opaque_arguments(call), "consequence": consequence,
            "assumptions": ["operation_initialized_without_rebinding", "ordinary_selected_callable_dispatch",
                            "argument_expressions_successfully_evaluated", "reachability_and_contract_unproved"]}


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
