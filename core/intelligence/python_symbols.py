"""Syntactic Python definition identities for navigation, never dispatch proof."""
import ast
from collections import defaultdict

FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)
DEFINITION = (*FUNCTION, ast.ClassDef)


def first_line(node):
    return min([node.lineno, *(d.lineno for d in node.decorator_list)])


def overloads(tree):
    """Recognize imported, unshadowed typing markers on declaration stubs only."""
    aliases = {}
    bindings = defaultdict(list)
    for item in ast.walk(tree):
        if isinstance(item, (ast.ImportFrom, ast.Import)):
            for alias in item.names:
                name = alias.asname or alias.name.split('.')[0]
                bindings[name].append(item)
                if item not in tree.body:
                    continue
                if isinstance(item, ast.ImportFrom):
                    if alias.name == '*':
                        return set()
                    if not item.level and item.module in ('typing', 'typing_extensions') and alias.name == 'overload':
                        aliases[name] = name
                elif alias.name in ('typing', 'typing_extensions'):
                    aliases[name + '.overload'] = name
        elif isinstance(item, ast.Name) and isinstance(item.ctx, (ast.Store, ast.Del)):
            bindings[item.id].append(item)
        elif isinstance(item, DEFINITION):
            bindings[item.name].append(item)
        elif isinstance(item, ast.arg):
            bindings[item.arg].append(item)
        elif isinstance(item, ast.ExceptHandler) and item.name:
            bindings[item.name].append(item)
    declarations = set()
    for node in ast.walk(tree):
        if not isinstance(node, FUNCTION) or len(node.body) != 1:
            continue
        body = node.body[0]
        if not (isinstance(body, ast.Pass) or isinstance(body, ast.Expr)
                and isinstance(body.value, ast.Constant) and body.value.value is Ellipsis):
            continue
        for decorator in node.decorator_list:
            key = decorator.id if isinstance(decorator, ast.Name) else (
                decorator.value.id + '.' + decorator.attr if isinstance(decorator, ast.Attribute)
                and isinstance(decorator.value, ast.Name) else '')
            root = aliases.get(key)
            if root and len(bindings[root]) == 1 and bindings[root][0].lineno < node.lineno:
                declarations.add(node)
    return declarations


def definitions_by_name(tree):
    """Keep exact lexical scope, recording declarations separately from bodies."""
    stubs = overloads(tree)
    runtime, declarations = defaultdict(list), defaultdict(list)

    def walk(parent, prefix):
        for child in ast.iter_child_nodes(parent):
            if isinstance(child, DEFINITION):
                name = prefix + child.name
                (declarations if child in stubs else runtime)[name].append(child)
                walk(child, name + '.')
            else:
                walk(child, prefix)
    walk(tree, '')
    for name, nodes in declarations.items():
        # A declaration after the implementation replaces its runtime binding.
        if runtime.get(name) and nodes[-1].lineno > runtime[name][-1].lineno:
            runtime[name] = []
    return runtime, declarations
