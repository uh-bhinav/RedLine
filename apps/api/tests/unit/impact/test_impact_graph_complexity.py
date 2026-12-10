import pytest

from apps.api.services.impact.complexity import python_complexity, ts_complexity
from apps.api.services.impact.graph import DepGraph, build_graph

pytestmark = pytest.mark.unit


def _graph(edges):
    g = DepGraph()
    for s, d in edges:
        g.nodes |= {s, d}
        g.add_edge(s, d)
    return g


def test_dependents_depth_and_via():
    # api -> service -> core ; test -> service ; other -> api
    g = _graph([("api", "service"), ("service", "core"), ("test", "service"), ("other", "api")])
    deps = g.dependents(["core"])
    assert deps == {"service": (1, "core"), "api": (2, "service"), "test": (2, "service"), "other": (3, "api")}
    assert g.dependents(["core"], max_depth=1) == {"service": (1, "core")}


def test_dependents_excludes_start_nodes_and_terminates_on_cycles():
    g = _graph([("a", "b"), ("b", "a"), ("c", "a")])
    assert g.dependents(["a"]) == {"b": (1, "a"), "c": (1, "a")}


def test_cycles_found_and_dag_has_none():
    g = _graph([("a", "b"), ("b", "c"), ("c", "a"), ("c", "d"), ("x", "y"), ("y", "x")])
    assert g.cycles() == [["a", "b", "c"], ["x", "y"]]
    assert _graph([("a", "b"), ("b", "c"), ("a", "c")]).cycles() == []


def test_cycles_deep_chain_no_recursion_error():
    edges = [(f"n{i}", f"n{i + 1}") for i in range(5000)] + [("n5000", "n0")]
    assert len(_graph(edges).cycles()[0]) == 5001


def test_build_graph_mixed_languages_and_broken_imports():
    sources = {
        "app/__init__.py": ("b0", ""),
        "app/core.py": ("b1", "X = 1\n"),
        "app/svc.py": ("b2", "from app.core import X\nfrom app.gone import Y\n"),
        "web/src/a.ts": ("b3", "import { b } from './b';\nimport { z } from './missing';\nimport React from 'react';\n"),
        "web/src/b.ts": ("b4", "export const b = 1;\n"),
    }
    g = build_graph(sources, set(sources), {})
    assert g.forward["app/svc.py"] == {"app/core.py"}
    assert g.forward["web/src/a.ts"] == {"web/src/b.ts"}
    broken = {(b.file, b.spec) for b in g.unresolved}
    assert broken == {("app/svc.py", "app.gone"), ("web/src/a.ts", "./missing")}


def test_parse_cache_shared_between_builds():
    cache = {}
    sources = {"m.py": ("blob1", "import os\n")}
    build_graph(sources, set(sources), {}, cache)
    assert ("blob1", "python") in cache


# -- complexity ----------------------------------------------------------------
def test_python_complexity_counts_decisions():
    src = '''
def simple():
    return 1

def branchy(x, items):
    if x > 1 and x < 10:
        pass
    elif x == 0 or x == -1 or x == -2:
        pass
    for i in items:
        while i:
            i -= 1
    try:
        pass
    except ValueError:
        pass
    return [y for y in items if y]

class K:
    def m(self, a):
        return a if a else None
'''
    c = python_complexity(src)
    assert c.functions["simple"] == 1
    # if(1) + and(1) + elif(1) + or-chain(2) + for(1) + while(1) + except(1) + comprehension(1 for + 1 if)
    assert c.functions["branchy"] == 1 + 1 + 1 + 1 + 2 + 1 + 1 + 1 + 2
    assert c.functions["K.m"] == 2
    assert c.max_function == c.functions["branchy"]
    assert c.total == sum(c.functions.values())


def test_python_nested_functions_measured_separately():
    c = python_complexity("def outer():\n    def inner(x):\n        if x:\n            return 1\n    return inner\n")
    assert c.functions == {"outer": 1, "outer.inner": 2}


def test_python_complexity_tolerates_syntax_errors():
    assert python_complexity("def (:").total == 0


def test_ts_complexity_ignores_strings_comments_and_optional_chaining():
    base = ts_complexity("function f(a) { return a; }")
    noisy = ts_complexity('function f(a) { const s = "if (x && y)"; /* if || */ return a?.b ?? 0; }')
    branchy = ts_complexity("function f(a) { if (a && b) { return c ? 1 : 2; } for (;;) {} }")
    assert noisy.total == base.total + 1  # only the ?? counts
    assert branchy.total == base.total + 4  # if, &&, ternary, for


def test_reexported_symbol_resolves_to_defining_module_not_package_hub():
    sources = {
        "flaskish/__init__.py": ("i", "from .app import App as App\nfrom .helpers import url_for\nfrom . import cli\n"),
        "flaskish/app.py": ("a", "class App: ...\n"),
        "flaskish/helpers.py": ("h", "def url_for(): ...\n"),
        "flaskish/cli.py": ("c", "def main(): ...\n"),
        "user.py": ("u", "from flaskish import App\n"),
        "user2.py": ("u2", "import flaskish\n"),
    }
    g = build_graph(sources, set(sources), {})
    assert g.forward["user.py"] == {"flaskish/app.py"}  # not the whole package
    assert g.forward["user2.py"] == {"flaskish/__init__.py"}  # plain module import still hits __init__
    assert "user.py" not in g.dependents(["flaskish/helpers.py"])
    assert "user2.py" in g.dependents(["flaskish/helpers.py"])
    # editing the package __init__ (its re-exports) does affect importers that go through it ...
    assert g.dependents(["flaskish/__init__.py"])["user.py"] == (1, "flaskish/__init__.py")
    # ... but a change behind the re-export never fans out via the hub
    assert set(g.dependents(["flaskish/app.py"])) == {"user.py", "flaskish/__init__.py", "user2.py"}  # user2 imports the package itself


def test_from_import_mixing_submodule_and_symbol_keeps_both():
    sources = {
        "pkg/__init__.py": ("i", "VERSION = 1\n"),
        "pkg/sub.py": ("s", ""),
        "m.py": ("m", "from pkg import sub, VERSION\n"),
    }
    g = build_graph(sources, set(sources), {})
    assert g.forward["m.py"] == {"pkg/sub.py", "pkg/__init__.py"}
