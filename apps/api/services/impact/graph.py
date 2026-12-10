"""
Module dependency graph.

Nodes are repository files; an edge A -> B means "A imports B". The reverse
graph answers the blast-radius question: everything that (transitively)
imports a changed file can observe the change.
"""
from collections import deque
from dataclasses import dataclass, field

from apps.api.services.impact.sources import (
    PythonResolver,
    TsResolver,
    language_of,
    python_imports,
    ts_imports,
)


@dataclass
class BrokenImport:
    file: str
    spec: str
    line: int


@dataclass
class DepGraph:
    nodes: set = field(default_factory=set)
    forward: dict = field(default_factory=dict)  # node -> set(imported nodes)
    reverse: dict = field(default_factory=dict)  # node -> set(importers)
    unresolved: list = field(default_factory=list)  # BrokenImport candidates
    parse_errors: int = 0

    def add_edge(self, src: str, dst: str) -> None:
        if src == dst:
            return
        self.forward.setdefault(src, set()).add(dst)
        self.reverse.setdefault(dst, set()).add(src)

    def edges(self) -> set:
        return {(s, d) for s, ds in self.forward.items() for d in ds}

    def dependents(self, starts, max_depth: int | None = None) -> dict:
        """Reverse BFS. -> {node: (depth, via)} for every node that transitively
        imports any start node (start nodes themselves excluded). `via` is the
        node one step closer to the change, so a path can be reconstructed."""
        seen: dict = {}
        start_set = set(starts)
        queue = deque((s, 0) for s in sorted(start_set))
        visited = set(start_set)
        while queue:
            node, depth = queue.popleft()
            if max_depth is not None and depth >= max_depth:
                continue
            for importer in sorted(self.reverse.get(node, ())):
                if importer in visited:
                    continue
                visited.add(importer)
                seen[importer] = (depth + 1, node)
                queue.append((importer, depth + 1))
        return seen

    def cycles(self) -> list:
        """Strongly connected components with more than one node (Tarjan,
        iterative so deep graphs can't hit the recursion limit)."""
        index: dict = {}
        low: dict = {}
        on_stack: set = set()
        stack: list = []
        result: list = []
        counter = 0
        for root in sorted(self.nodes):
            if root in index:
                continue
            work = [(root, iter(sorted(self.forward.get(root, ()))))]
            index[root] = low[root] = counter
            counter += 1
            stack.append(root)
            on_stack.add(root)
            while work:
                node, children = work[-1]
                advanced = False
                for child in children:
                    if child not in index:
                        index[child] = low[child] = counter
                        counter += 1
                        stack.append(child)
                        on_stack.add(child)
                        work.append((child, iter(sorted(self.forward.get(child, ())))))
                        advanced = True
                        break
                    if child in on_stack:
                        low[node] = min(low[node], index[child])
                if advanced:
                    continue
                work.pop()
                if work:
                    parent = work[-1][0]
                    low[parent] = min(low[parent], low[node])
                if low[node] == index[node]:
                    comp = []
                    while True:
                        w = stack.pop()
                        on_stack.discard(w)
                        comp.append(w)
                        if w == node:
                            break
                    if len(comp) > 1:
                        result.append(sorted(comp))
        return sorted(result)


def build_graph(sources: dict, all_paths: set, tsconfigs: dict, parse_cache: dict | None = None) -> DepGraph:
    """sources: path -> (blob sha, text) for every analysable source file.
    all_paths: every path in the tree (resolution needs non-source files too,
    e.g. pyproject.toml to find source roots). parse_cache: blob sha -> parsed
    imports, shared between the base and head graphs so unchanged files are
    parsed once."""
    cache = parse_cache if parse_cache is not None else {}
    graph = DepGraph(nodes=set(sources))
    py = PythonResolver(all_paths)
    ts = TsResolver(all_paths, tsconfigs)
    for path in sorted(sources):
        blob, text = sources[path]
        lang = language_of(path)
        key = (blob, lang)
        if key not in cache:
            if lang == "python":
                cache[key] = python_imports(text)
            else:
                cache[key] = (ts_imports(text), True)
        imports, ok = cache[key]
        if not ok:
            graph.parse_errors += 1
        if lang == "python":
            for imp in imports:
                targets, internal = py.resolve(path, imp)
                for t in targets:
                    if t in graph.nodes:
                        graph.add_edge(path, t)
                if not targets and internal:
                    dots = "." * imp.level
                    graph.unresolved.append(BrokenImport(path, f"{dots}{imp.module}", imp.lineno))
        else:
            for spec, line in imports:
                targets, internal = ts.resolve(path, spec)
                for t in targets:
                    if t in graph.nodes:
                        graph.add_edge(path, t)
                if not targets and internal:
                    graph.unresolved.append(BrokenImport(path, spec, line))
    return graph
