"""Call graph of Python source and the set of symbols a change can reach.

Names are resolved through local scopes, `from m import f`, `import m`, `self.method()`
and `Class.method()`. A call that cannot be resolved to a definition in the project is ignored.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Set, Tuple


@dataclass
class ModuleInfo:
    name: str
    defs: Set[str] = field(default_factory=set)
    calls: List[tuple] = field(default_factory=list)  # (caller, scope, kind, a, b)
    from_imports: Dict[str, Tuple[str, str]] = field(default_factory=dict)  # alias -> (module, name)
    mod_imports: Dict[str, str] = field(default_factory=dict)  # alias -> module
    broken: bool = False

    def imported_names(self) -> Set[str]:
        out = set(self.mod_imports.values())
        for module, name in self.from_imports.values():
            out.add(module)
            out.add(f"{module}.{name}")
        return out


class _Visitor(ast.NodeVisitor):
    def __init__(self, info: ModuleInfo) -> None:
        self.info = info
        self.scope: List[Tuple[str, str]] = []  # (name, "f" or "c")

    def _qual(self, upto: int = None) -> str:
        names = [n for n, _ in self.scope][: upto if upto is not None else len(self.scope)]
        return ".".join([self.info.name] + names)

    def _define(self, node, kind: str) -> None:
        self.scope.append((node.name, kind))
        self.info.defs.add(self._qual())
        for stmt in node.body:
            self.visit(stmt)
        self.scope.pop()

    def visit_FunctionDef(self, node) -> None:
        self._define(node, "f")

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node) -> None:
        self._define(node, "c")

    def visit_Import(self, node) -> None:
        for a in node.names:
            if a.asname:
                self.info.mod_imports[a.asname] = a.name
            else:
                top = a.name.split(".")[0]
                self.info.mod_imports[top] = top

    def visit_ImportFrom(self, node) -> None:
        if node.level == 0 and node.module:
            for a in node.names:
                self.info.from_imports[a.asname or a.name] = (node.module, a.name)

    def visit_Call(self, node) -> None:
        f = node.func
        caller = self._qual() if self.scope else f"{self.info.name}.<module>"
        scope = tuple(self.scope)
        if isinstance(f, ast.Name):
            self.info.calls.append((caller, scope, "name", f.id, ""))
        elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
            if f.value.id == "self":
                for i in range(len(self.scope) - 1, -1, -1):
                    if self.scope[i][1] == "c":
                        self.info.calls.append((caller, scope, "self", self._qual(i + 1), f.attr))
                        break
            else:
                self.info.calls.append((caller, scope, "attr", f.value.id, f.attr))
        self.generic_visit(node)


def parse_module(name: str, source: str) -> ModuleInfo:
    info = ModuleInfo(name)
    try:
        tree = ast.parse(source)
    except SyntaxError:
        info.broken = True
        return info
    _Visitor(info).visit(tree)
    return info


def _resolve_name(info: ModuleInfo, scope: tuple, name: str, defs: Set[str]):
    names = [n for n, _ in scope]
    for depth in range(len(scope), -1, -1):
        if depth > 0 and scope[depth - 1][1] == "c" and depth != len(scope):
            continue  # a class body is not visible from the methods inside it
        cand = ".".join([info.name] + names[:depth] + [name])
        if cand in defs:
            return cand
    if name in info.from_imports:
        module, imported = info.from_imports[name]
        cand = f"{module}.{imported}"
        if cand in defs:
            return cand
    return None


def _resolve_attr(info: ModuleInfo, base: str, attr: str, defs: Set[str]):
    if base in info.mod_imports:
        cand = f"{info.mod_imports[base]}.{attr}"
    elif base in info.from_imports:
        module, imported = info.from_imports[base]
        cand = f"{module}.{imported}.{attr}"
    else:
        cand = f"{info.name}.{base}.{attr}"
    return cand if cand in defs else None


def resolve(info: ModuleInfo, defs: Set[str]) -> Set[Tuple[str, str]]:
    edges = set()
    for caller, scope, kind, a, b in info.calls:
        if kind == "name":
            target = _resolve_name(info, scope, a, defs)
        elif kind == "self":
            target = f"{a}.{b}" if f"{a}.{b}" in defs else None
        else:
            target = _resolve_attr(info, a, b, defs)
        if target is not None:
            edges.add((caller, target))
    return edges


class Graph:
    def __init__(self) -> None:
        self.mods: Dict[str, ModuleInfo] = {}
        self._defs: Set[str] = set()
        self._edges: Dict[str, Set[Tuple[str, str]]] = {}

    @classmethod
    def build(cls, sources: Dict[str, str]) -> "Graph":
        g = cls()
        for name, src in sources.items():
            g.mods[name] = parse_module(name, src)
        g._defs = set().union(*(m.defs for m in g.mods.values())) if g.mods else set()
        g._edges = {n: resolve(m, g._defs) for n, m in g.mods.items()}
        return g

    def update(self, name: str, source: str) -> None:
        """Re-reads one module and re-resolves only it and the modules that import it."""
        if name in self.mods:
            self._defs -= self.mods[name].defs
        self.mods[name] = parse_module(name, source)
        self._defs |= self.mods[name].defs
        for other, info in self.mods.items():
            if other == name or name in info.imported_names():
                self._edges[other] = resolve(info, self._defs)

    def edges(self) -> Set[Tuple[str, str]]:
        return set().union(*self._edges.values()) if self._edges else set()

    def impact(self, changed: Iterable[str]) -> Set[str]:
        """The changed symbols and everything that calls them, directly or not."""
        callers: Dict[str, Set[str]] = {}
        for caller, callee in self.edges():
            callers.setdefault(callee, set()).add(caller)
        seen, stack = set(changed), list(changed)
        while stack:
            for c in callers.get(stack.pop(), ()):
                if c not in seen:
                    seen.add(c)
                    stack.append(c)
        return seen
