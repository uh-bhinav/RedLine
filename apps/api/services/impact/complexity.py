"""
Cyclomatic complexity.

Python: exact McCabe-style count per function from the AST
(1 + decision points), nested functions measured separately.
TypeScript/JavaScript: a token-based approximation over comment- and
string-free text (branches, loops, case labels, catch, &&, ||, ??, ternaries).
It is deliberately the same heuristic for base and head, so *deltas* are
meaningful even where absolute values are approximate.
"""
import ast
import re
from dataclasses import dataclass, field

from apps.api.services.impact.sources import language_of, strip_js_comments


@dataclass
class FileComplexity:
    total: int = 0
    max_function: int = 0
    functions: dict = field(default_factory=dict)  # qualified name -> cc (Python only)
    loc: int = 0


_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def _decisions(node: ast.AST) -> int:
    count = 0
    stack = list(ast.iter_child_nodes(node))
    while stack:
        n = stack.pop()
        if isinstance(n, _SCOPES):
            continue  # measured on its own
        if isinstance(n, (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler)):
            count += 1
        elif isinstance(n, ast.BoolOp):
            count += len(n.values) - 1
        elif isinstance(n, ast.comprehension):
            count += 1 + len(n.ifs)
        elif hasattr(ast, "match_case") and isinstance(n, getattr(ast, "match_case")):
            count += 1
        stack.extend(ast.iter_child_nodes(n))
    return count


def python_complexity(source: str) -> FileComplexity:
    result = FileComplexity(loc=_loc(source, "#"))
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return result

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = f"{prefix}{child.name}"
                cc = 1 + _decisions(child)
                result.functions[name] = cc
                visit(child, name + ".")
            elif isinstance(child, ast.ClassDef):
                visit(child, f"{prefix}{child.name}.")
            else:  # e.g. functions defined under `if TYPE_CHECKING:` or try/except
                visit(child, prefix)

    visit(tree, "")
    module_cc = _decisions(tree)
    result.total = module_cc + sum(result.functions.values())
    result.max_function = max(result.functions.values(), default=0)
    return result


_TS_BRANCH = re.compile(r"\b(?:if|for|while|case|catch)\b|&&|\|\||\?\?(?!=)|\?(?=\s)(?![?.:])")
_TS_FUNC = re.compile(r"\bfunction\b|=>")


def ts_complexity(source: str) -> FileComplexity:
    code = strip_js_comments(source, blank_strings=True)
    branches = len(_TS_BRANCH.findall(code))
    functions = len(_TS_FUNC.findall(code))
    return FileComplexity(total=branches + max(functions, 1), max_function=0, loc=_loc(source, "//"))


def _loc(source: str, comment: str) -> int:
    return sum(1 for line in source.splitlines() if line.strip() and not line.strip().startswith(comment))


def complexity_of(path: str, source: str) -> FileComplexity:
    lang = language_of(path)
    if lang == "python":
        return python_complexity(source)
    if lang in ("typescript", "javascript"):
        return ts_complexity(source)
    return FileComplexity()
