"""Inspect and bind Python fragments without executing model-supplied code.

The signature and lexical reference checks follow study/fp/composition.py.
Detection of unresolved calls follows Code as Policies' FunctionParser.
"""
from __future__ import annotations

import ast
import builtins
import inspect
import symtable

from .core import function_node


def header_name(header):
    if not isinstance(header, str) or not header.rstrip().endswith(":"):
        raise ValueError("Expected a Python def header")
    fn = function_node(header + "\n    pass")
    if len(fn.body) != 1 or not isinstance(fn.body[0], ast.Pass):
        raise ValueError("Interface contains a function body")
    return fn.name


def _signature(args):
    # Build a signature from the AST. Defaults and annotations are never evaluated.
    p = inspect.Parameter
    params = []
    required = len(args.posonlyargs) + len(args.args) - len(args.defaults)
    for i, arg in enumerate([*args.posonlyargs, *args.args]):
        kind = p.POSITIONAL_ONLY if i < len(args.posonlyargs) else p.POSITIONAL_OR_KEYWORD
        params.append(p(arg.arg, kind, default=p.empty if i < required else None))
    if args.vararg:
        params.append(p(args.vararg.arg, p.VAR_POSITIONAL))
    for arg, default in zip(args.kwonlyargs, args.kw_defaults):
        params.append(p(arg.arg, p.KEYWORD_ONLY, default=p.empty if default is None else None))
    if args.kwarg:
        params.append(p(args.kwarg.arg, p.VAR_KEYWORD))
    return inspect.Signature(params)


def _bound(table):
    return {s.get_name() for s in table.get_symbols()
            if s.is_imported() or s.is_assigned() or s.is_parameter()}


def _imports(module):
    """Name -> import form. The host never imports the requested modules."""
    for stmt in module.body:
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            for alias in stmt.names:
                if alias.name == "*":
                    raise ValueError("Cannot statically resolve wildcard imports")
                binding = alias.asname or alias.name.split(".")[0]
                yield binding, (getattr(stmt, "module", None), alias.name)


class Functions:
    """One namespace per build. A module sees only its own declared imports."""

    def __init__(self, preamble):
        self.preamble = preamble
        self.fixed = _bound(symtable.symtable(preamble, "<preamble>", "exec"))
        self.imports = dict(_imports(ast.parse(preamble)))
        self.signatures = {}
        self.calls = {}
        self.local = {}

    def inspect(self, name, source):
        tree = ast.parse(source)
        fn, = (n for n in tree.body if isinstance(n, ast.FunctionDef))
        if fn.name != name:
            raise ValueError("Incorrect module name")
        self.signatures[name] = _signature(fn.args)
        for target, origin in _imports(tree):
            if self.imports.setdefault(target, origin) != origin:
                raise ValueError(f"Conflicting module import: {target}")
        # Lexical scope distinguishes local definitions, parameters, built-ins,
        # and imports from references to separately generated functions.
        table = symtable.symtable(source, "<module>", "exec")
        known = self.fixed | _bound(table) | set(vars(builtins))
        refs, local, scopes = set(), set(), list(table.get_children())
        while scopes:
            scope = scopes.pop()
            scopes.extend(scope.get_children())
            local.update(_bound(scope))
            refs.update(s.get_name() for s in scope.get_symbols() if s.is_global() and s.is_referenced())
        self.local[name] = local
        unknown = refs - known
        if unknown & local:
            raise ValueError("Ambiguous helper scope")
        if any(isinstance(n, ast.Global) for n in ast.walk(fn)):
            raise ValueError("Cannot mutate module bindings via global declarations")
        sites, calls = {}, {}
        lines = source.splitlines()
        statements = [n for stmt in fn.body for n in ast.walk(stmt)]
        assignments = {n.value: n for n in statements if isinstance(n, (ast.Assign, ast.AnnAssign))}
        named = [n for n in statements if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Name) and n.func.id in unknown]
        for call in sorted(named, key=lambda n: (n.lineno, n.col_offset)):
            target = call.func.id
            if any(isinstance(x, ast.Starred) for x in call.args) or any(k.arg is None for k in call.keywords):
                raise ValueError("Dynamic unpacking across module boundaries")
            calls.setdefault(target, []).append(call)
            site = ast.unparse(assignments.get(call, call))
            previous = lines[call.lineno - 2].strip() if call.lineno > 1 else ""
            if previous.startswith("#"):
                site = previous + "\n" + site
            sites.setdefault(target, []).append(site)
        # Explicit callbacks may bind a named dependency from a fixed plan.
        # Never guess a new dependency contract from an arbitrary free variable.
        self.calls[name] = calls
        return sites, unknown

    def bind(self, declarations, order, implementations):
        for name in order:
            if name in self.imports or name in self.fixed or (name != order[-1] and name in vars(builtins)):
                raise ValueError(f"Module shadows existing binding: {name}")
            if set(declarations[name]) & self.local[name]:
                raise ValueError(f"Local definition shadows dependency of {name}")
            for target, calls in self.calls[name].items():
                signature = self.signatures[target]
                for call in calls:
                    try:
                        signature.bind(*call.args, **{kw.arg: kw.value for kw in call.keywords})
                    except TypeError as exc:
                        raise ValueError(f"Incompatible call {name} -> {target}") from exc
        parts = [self.preamble.rstrip()] if self.preamble.strip() else []
        parts.extend(implementations[name] for name in order)
        source = "\n\n".join(parts)
        compile(source, "<assembled>", "exec", dont_inherit=True)
        return source
