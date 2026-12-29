"""Source-only receiver clues for caller selection."""

import ast

from core.intelligence.python_symbols import FUNCTION, definitions_by_name


def _rebound(tree, name, *, exclude=None):
    for statement in tree.body:
        if statement is exclude:
            continue
        for node in ast.walk(statement):
            if isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, (ast.Store, ast.Del)):
                return True
            if isinstance(node, ast.alias) and (node.asname or node.name.split('.')[0]) == name:
                return True
    return False


def _fixture_operation(tree, path, name):
    from core.review.context_selection import _imports

    if not (path.rsplit('/', 1)[-1].startswith('test_') or '/tests/' in '/' + path):
        return None
    fixtures = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    if len(fixtures) != 1 or _rebound(tree, name, exclude=fixtures[0]):
        return None
    imports = _imports(tree, path)
    for item in fixtures[0].decorator_list:
        if isinstance(item, ast.Call):
            if any(keyword.arg in {None, 'name'} for keyword in item.keywords):
                continue
            item = item.func
        if (isinstance(item, ast.Name) and imports.get(item.id) == ('pytest', 'fixture')
                or isinstance(item, ast.Attribute) and item.attr == 'fixture'
                and isinstance(item.value, ast.Name) and imports.get(item.value.id) == ('pytest', '')):
            return fixtures[0]
    return None


def receiver_hint(call, scope, tree, path, target_path, symbol, *, refers, shadowed):
    """Return a scoped hint for a matching member call or method reference."""
    expression = call.func
    if not isinstance(expression, ast.Attribute) or not isinstance(scope, FUNCTION):
        return None
    class_name, separator, member = symbol.rpartition('.')
    if not separator or member != expression.attr:
        return None

    def matches_constructor(node, function):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            return False
        return not shadowed(function, node.func.id) and refers(
            node.func.id, path, tree, target_path, class_name
        )

    receiver = expression.value
    if (isinstance(receiver, ast.Call) and isinstance(receiver.func, ast.Name)
            and receiver.func.id == 'super' and not receiver.args and not receiver.keywords
            and not shadowed(scope, 'super')):
        from core.review.context_selection import _call_name

        owners = [owner for owner in tree.body if isinstance(owner, ast.ClassDef) and scope in owner.body]
        if (len(owners) == 1 and len(owners[0].bases) == 1 and not scope.decorator_list
                and not owners[0].decorator_list and not owners[0].keywords
                and not _rebound(tree, 'super')
                and not any(isinstance(item, FUNCTION) and item.name == 'super' for item in tree.body)
                and refers(_call_name(owners[0].bases[0]), path, tree, target_path, class_name)):
            return 'superclass_member', 'plausible_navigation_lead'
    if matches_constructor(receiver, scope):
        return 'inline_constructor', 'supported_source_relationship'
    if isinstance(receiver, ast.Name):
        arguments = (*scope.args.posonlyargs, *scope.args.args, *scope.args.kwonlyargs)
        annotation = next((arg.annotation for arg in arguments if arg.arg == receiver.id), None)
        if isinstance(annotation, ast.Name) and refers(annotation.id, path, tree, target_path, class_name):
            if not any(isinstance(node, ast.Name) and node.id == receiver.id
                       and isinstance(node.ctx, (ast.Store, ast.Del)) for node in ast.walk(scope)):
                return 'annotated_receiver', 'plausible_navigation_lead'
        if any(arg.arg == receiver.id for arg in arguments):
            fixture = _fixture_operation(tree, path, receiver.id)
            if (fixture is not None and len(fixture.body) == 1 and isinstance(fixture.body[0], ast.Return)
                    and matches_constructor(fixture.body[0].value, fixture)):
                return 'fixture_receiver', 'plausible_navigation_lead'
        factories = [
            node for node in scope.body if isinstance(node, ast.Assign)
            and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == receiver.id and node.lineno < call.lineno
            and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)
        ]
        writes = [node for node in ast.walk(scope) if isinstance(node, ast.Name)
                  and node.id == receiver.id and isinstance(node.ctx, (ast.Store, ast.Del))]
        if len(factories) == len(writes) == 1:
            name = factories[0].value.func.id
            definitions, _ = definitions_by_name(tree)
            candidates = definitions.get(name, ())
            if len(candidates) == 1 and not shadowed(scope, name):
                factory = candidates[0]
                if (isinstance(factory, ast.FunctionDef) and factory in tree.body
                        and not _rebound(tree, name, exclude=factory)
                        and not factory.decorator_list and len(factory.body) == 1
                        and isinstance(factory.body[0], ast.Return)
                        and matches_constructor(factory.body[0].value, factory)):
                    return 'local_factory_receiver', 'plausible_navigation_lead'
        # A local alias to an attribute can provide useful context for injected
        # receivers. It carries no source-level type or dispatch identity.
        if len(writes) == 1:
            assignment = next((node for node in scope.body if isinstance(node, ast.Assign)
                               and node.targets == writes and isinstance(node.value, ast.Attribute)
                               and node.lineno < call.lineno), None)
            if assignment is not None:
                root = assignment.value.value
                if (isinstance(root, ast.Name) and any(arg.arg == root.id for arg in arguments)
                        and not any(isinstance(node, ast.Name) and node.id == root.id
                                    and isinstance(node.ctx, (ast.Store, ast.Del)) for node in ast.walk(scope))
                        and _fixture_operation(tree, path, root.id) is not None):
                    return 'fixture_attribute_alias_receiver', 'ambiguous'
                return 'attribute_alias_receiver', 'ambiguous'
        return None
    if not isinstance(receiver, ast.Attribute) or not isinstance(receiver.value, ast.Name):
        return None
    owners = [node for node in tree.body if isinstance(node, ast.ClassDef) and scope in node.body]
    if len(owners) != 1 or scope.decorator_list:
        return None
    owner = owners[0]
    params = (*scope.args.posonlyargs, *scope.args.args)
    if (not params or params[0].arg != receiver.value.id or owner.decorator_list or owner.keywords
            or sum(isinstance(node, ast.ClassDef) and node.name == owner.name for node in tree.body) != 1):
        return None
    initializers = [node for node in owner.body
                    if isinstance(node, ast.FunctionDef) and node.name == '__init__']
    if len(initializers) != 1 or initializers[0].decorator_list:
        return None
    init = initializers[0]
    init_args = (*init.args.posonlyargs, *init.args.args)
    if not init_args:
        return None
    for operation, name in ((scope, params[0].arg), (init, init_args[0].arg)):
        if any((isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, (ast.Store, ast.Del)))
               or (isinstance(node, ast.alias) and (node.asname or node.name.split('.')[0]) == name)
               for node in ast.walk(operation)):
            return None
    writes = [node for node in ast.walk(owner) if isinstance(node, ast.Attribute)
              and node.attr == receiver.attr and isinstance(node.ctx, (ast.Store, ast.Del))]
    if len(writes) != 1:
        return None
    assignment = next((node for node in init.body if isinstance(node, ast.Assign)
                       and node.targets == writes), None)
    if assignment and isinstance(writes[0].value, ast.Name) and writes[0].value.id == init_args[0].arg:
        if matches_constructor(assignment.value, init):
            return 'constructor_attribute_receiver', 'plausible_navigation_lead'
    return None
