import pytest

from apps.api.services.impact.sources import (
    PythonResolver,
    TsResolver,
    is_generated,
    is_test_file,
    language_of,
    parse_jsonc,
    python_imports,
    strip_js_comments,
    ts_imports,
)

pytestmark = pytest.mark.unit


# -- Python -------------------------------------------------------------------
def test_python_imports_all_forms():
    src = "import os\nimport a.b as ab\nfrom pkg import x, y\nfrom . import sib\nfrom ..up import thing\n"
    imports, ok = python_imports(src)
    assert ok
    got = [(i.module, i.names, i.level) for i in imports]
    assert ("os", [], 0) in got
    assert ("a.b", [], 0) in got
    assert ("pkg", ["x", "y"], 0) in got
    assert ("", ["sib"], 1) in got
    assert ("up", ["thing"], 2) in got


def test_python_imports_syntax_error_is_reported_not_raised():
    imports, ok = python_imports("def broken(:\n")
    assert imports == [] and ok is False


def _py(paths):
    return PythonResolver(set(paths))


def test_python_resolves_module_package_and_submodule():
    r = _py(["app/__init__.py", "app/core.py", "app/models/__init__.py", "app/models/user.py"])
    imports, _ = python_imports("import app.core\nfrom app.models import user\nfrom app.models import User\n")
    resolved = [r.resolve("main.py", i)[0] for i in imports]
    assert resolved[0] == ["app/core.py"]
    assert resolved[1] == ["app/models/user.py"]  # submodule import
    assert resolved[2] == ["app/models/__init__.py"]  # symbol -> package __init__


def test_python_relative_imports():
    r = _py(["pkg/__init__.py", "pkg/a.py", "pkg/sub/__init__.py", "pkg/sub/b.py", "pkg/c.py"])
    imports, _ = python_imports("from . import b\nfrom .. import c\nfrom ..a import thing\n")
    resolved = [r.resolve("pkg/sub/b.py", i)[0] for i in imports]
    assert resolved == [["pkg/sub/b.py"], ["pkg/c.py"], ["pkg/a.py"]]


def test_python_src_layout_root_detected():
    r = _py(["project/pyproject.toml", "project/src/lib1/__init__.py", "project/src/lib1/util.py", "project/src/main.py"])
    imports, _ = python_imports("from lib1.util import f\n")
    assert r.resolve("project/src/main.py", imports[0])[0] == ["project/src/lib1/util.py"]


def test_python_stdlib_and_third_party_are_external():
    r = _py(["app/__init__.py", "app/x.py"])
    for src in ("import json", "import requests", "from collections import Counter"):
        imports, _ = python_imports(src)
        targets, internal = r.resolve("app/x.py", imports[0])
        assert targets == [] and internal is False


def test_python_unresolved_internal_import_is_flagged():
    r = _py(["app/__init__.py", "app/x.py"])
    imports, _ = python_imports("from app.gone import thing")
    targets, internal = r.resolve("app/x.py", imports[0])
    assert targets == [] and internal is True


# -- TypeScript / JavaScript ---------------------------------------------------
def test_strip_comments_keeps_strings():
    src = 'const u = "http://x.y"; // trailing\n/* block\n */ let s = \'//not\';'
    out = strip_js_comments(src)
    assert '"http://x.y"' in out and "'//not'" in out
    assert "trailing" not in out and "block" not in out
    assert out.count("\n") == src.count("\n")  # line numbers preserved


def test_ts_imports_cover_syntax_variants():
    src = """
import React from "react";
import { a,
  b as c } from './multi';
import type { T } from "./types";
import * as ns from '../ns';
import './side-effect.css';
export { x } from "./reexport";
export * from './star';
const m = require("./cjs");
const lazy = () => import('./lazy');
// import nope from './commented';
/* import nope2 from './commented2'; */
"""
    specs = [s for s, _ in ts_imports(src)]
    for expected in ("react", "./multi", "./types", "../ns", "./side-effect.css", "./reexport", "./star", "./cjs", "./lazy"):
        assert expected in specs, expected
    assert "./commented" not in specs and "./commented2" not in specs


def test_ts_import_line_numbers():
    found = dict(ts_imports("\n\nimport x from './x';\n"))
    assert found["./x"] == 3


def test_parse_jsonc_handles_comments_and_trailing_commas():
    data = parse_jsonc('{\n // c\n "a": [1, 2,], /* b */ "url": "http://x",\n}')
    assert data == {"a": [1, 2], "url": "http://x"}


def test_ts_resolver_relative_index_and_js_extension_mapping():
    files = {"web/src/a.ts", "web/src/lib/index.ts", "web/src/esm.ts", "web/src/comp.tsx"}
    r = TsResolver(files, {})
    assert r.resolve("web/src/a.ts", "./lib") == (["web/src/lib/index.ts"], True)
    assert r.resolve("web/src/a.ts", "./esm.js") == (["web/src/esm.ts"], True)
    assert r.resolve("web/src/a.ts", "./comp") == (["web/src/comp.tsx"], True)
    assert r.resolve("web/src/a.ts", "react") == ([], False)


def test_ts_resolver_alias_via_references():
    files = {"web/src/lib/api.ts", "web/src/pages/Home.tsx"}
    configs = {
        "web/tsconfig.json": '{ "files": [], "references": [{ "path": "./tsconfig.app.json" }] }',
        "web/tsconfig.app.json": '{ // vite\n "compilerOptions": { "baseUrl": ".", "paths": { "@/*": ["./src/*"], }, }, }',
    }
    r = TsResolver(files, configs)
    assert r.resolve("web/src/pages/Home.tsx", "@/lib/api") == (["web/src/lib/api.ts"], True)
    assert r.resolve("web/src/pages/Home.tsx", "@/lib/missing") == ([], True)  # alias hit, file gone -> broken


def test_ts_resolver_never_escapes_repo():
    r = TsResolver({"a.ts"}, {})
    assert r.resolve("a.ts", "../../etc/passwd") == ([], True)


# -- classification --------------------------------------------------------------
@pytest.mark.parametrize("path,expected", [
    ("app/x.py", "python"), ("web/a.tsx", "typescript"), ("web/a.mjs", "javascript"),
    ("types/x.d.ts", None), ("README.md", None),
])
def test_language_of(path, expected):
    assert language_of(path) == expected


@pytest.mark.parametrize("path,expected", [
    ("tests/test_x.py", True), ("pkg/x_test.py", True), ("web/a.test.tsx", True), ("web/__tests__/a.ts", True),
    ("app/conftest.py", True), ("app/testing_utils.py", False), ("app/x.py", False), ("docs/tests.md", False),
])
def test_is_test_file(path, expected):
    assert is_test_file(path) is expected


def test_is_generated():
    assert is_generated("package-lock.json")
    assert is_generated("src/api-types.ts", b"/**\n * This file was auto-generated by openapi-typescript.\n")
    assert not is_generated("src/app.ts", b"export const x = 1;\n")
