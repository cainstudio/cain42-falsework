from __future__ import annotations

import ast
import warnings
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


@dataclass
class Finding:
    path: str
    line: int
    test_name: str
    rule: str
    severity: str  # high|medium|low
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# Only these may be calculated: no names, no calls, no arithmetic, so nothing of the scanned file is run.
CONSTANT_PARTS = (ast.Constant, ast.Tuple, ast.List, ast.Set, ast.Dict, ast.UnaryOp, ast.BoolOp, ast.Compare,
                  ast.unaryop, ast.boolop, ast.cmpop, ast.expr_context)
UNITTEST = {"assertEqual": ast.Eq, "assertEquals": ast.Eq, "assertNotEqual": ast.NotEq, "assertIs": ast.Is, "assertIsNot": ast.IsNot,
            "assertGreater": ast.Gt, "assertGreaterEqual": ast.GtE, "assertLess": ast.Lt, "assertLessEqual": ast.LtE,
            "assertIn": ast.In, "assertNotIn": ast.NotIn}


def _constant_truth(node: ast.expr) -> bool | None:
    """True or False if the expression consists of constants only, otherwise None."""
    if not all(isinstance(n, CONSTANT_PARTS) for n in ast.walk(node)):
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")       # "is" with a literal
            return bool(eval(compile(ast.fix_missing_locations(ast.Expression(node)), "<constants>", "eval"), {"__builtins__": {}}))
    except Exception:                             # for example 'a' > 1: such a test fails, it does not always pass
        return None


def _is_tautological_assert(node: ast.Assert) -> bool:
    return _constant_truth(node.test) is True


def _is_tautological_call(node: ast.AST) -> bool:
    """self.assertTrue(True), self.assertEqual(1, 1), self.assertGreater(2, 1) and the like."""
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
        return False
    name = node.func.attr
    if name in {"assertTrue", "assertFalse"} and node.args:
        return _constant_truth(node.args[0]) is (name == "assertTrue")
    if name in {"assertIsNone", "assertIsNotNone"} and node.args:
        return _constant_truth(ast.Compare(node.args[0], [ast.Is()], [ast.Constant(None)])) is (name == "assertIsNone")
    if name in UNITTEST and len(node.args) >= 2:
        return _constant_truth(ast.Compare(node.args[0], [UNITTEST[name]()], [node.args[1]])) is True
    return False


def _compares_with_itself(node: ast.AST) -> bool:
    """assert f() == f(): true for wrong results too."""
    if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare) and len(node.test.ops) == 1:
        if isinstance(node.test.ops[0], (ast.Eq, ast.Is, ast.LtE, ast.GtE)):
            return ast.dump(node.test.left) == ast.dump(node.test.comparators[0]) and not isinstance(node.test.left, ast.Constant)
    return False


def _names(node: ast.AST | None) -> set[str]:
    return {n.id if isinstance(n, ast.Name) else n.attr for n in ast.walk(node) if isinstance(n, (ast.Name, ast.Attribute))} if node else set()


def _always_skipped(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """@skip, or a skip call as a direct statement of the test. skipif and a skip inside an if are not reported."""
    if any("skip" in _names(d) for d in node.decorator_list):
        return True
    return any(isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and _names(s.value.func) & {"skip", "skipTest"} for s in node.body)


def _is_empty_body(stmts: list[ast.stmt]) -> bool:
    if not stmts:
        return True
    real = [s for s in stmts if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))]
    if not real:
        return True
    if len(real) == 1:
        s = real[0]
        if isinstance(s, ast.Pass):
            return True
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and s.value.value is Ellipsis:
            return True
    return False


def _has_meaningful_assert(node: ast.AST) -> bool:
    for n in ast.walk(node):
        if isinstance(n, ast.Assert):
            if not _is_tautological_assert(n):
                return True
        if isinstance(n, ast.Call):
            func = n.func
            # self.assertSomething / self.fail
            if isinstance(func, ast.Attribute):
                name = func.attr
                if _is_tautological_call(n):
                    continue
                if name.startswith("assert") or name in {"fail", "failUnless", "failIf"}:
                    return True
                # pytest.raises(...) used as call (rare) counts
                if isinstance(func.value, ast.Name) and func.value.id == "pytest" and name in {"raises", "fail", "warns", "deprecated_call"}:
                    return True
            if isinstance(func, ast.Name) and func.id in {"fail"}:
                return True
        if isinstance(n, ast.With):
            for item in n.items:
                ctx = item.context_expr
                if isinstance(ctx, ast.Call):
                    f = ctx.func
                    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "pytest" and f.attr in {"raises", "warns", "deprecated_call"}:
                        return True
                    if isinstance(f, ast.Attribute) and f.attr.startswith("assert"):
                        return True
        if isinstance(n, ast.Raise):
            # bare raise or raise inside test can be meaningful; but avoid counting swallowed cases
            return True
    return False


def _has_tautological_assert(node: ast.AST) -> bool:
    for n in ast.walk(node):
        if (isinstance(n, ast.Assert) and _is_tautological_assert(n)) or _is_tautological_call(n):
            return True
    return False


def _has_swallows_exception(node: ast.AST) -> bool:
    for n in ast.walk(node):
        if isinstance(n, ast.ExceptHandler):
            body = [s for s in n.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))]
            if len(body) == 1 and isinstance(body[0], ast.Pass):
                # except ...: pass
                if n.type is None or _names(n.type) & {"Exception", "BaseException", "AssertionError"}:
                    return True
    return False


def _is_test_func(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    return node.name.startswith("test_") or node.name.startswith("test")


def analyze_source(source: str, path: str = "<memory>") -> list[Finding]:
    findings: list[Finding] = []
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError as e:
        return [Finding(path=path, line=e.lineno or 1, test_name="<parse>", rule="syntax_error", severity="medium", message=f"Could not parse file: {e.msg}")]

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_test_func(node):
            name = node.name
            line = node.lineno
            if _is_empty_body(node.body):
                findings.append(Finding(path, line, name, "empty_test", "high", "Test body is empty or pass-only; it cannot fail."))
                continue
            has_meaningful = _has_meaningful_assert(node)
            has_taut = _has_tautological_assert(node)
            if not has_meaningful and has_taut:
                findings.append(Finding(path, line, name, "tautological_assert", "high", "Test contains only tautological assertions (always true)."))
            elif not has_meaningful:
                findings.append(Finding(path, line, name, "no_assertion", "high", "Test has no meaningful assertion/expected-failure check."))
            if any(_compares_with_itself(n) for n in ast.walk(node)):
                findings.append(Finding(path, line, name, "self_comparison", "medium", "An expression is compared with itself; a wrong result passes too."))
            if _always_skipped(node):
                findings.append(Finding(path, line, name, "always_skipped", "medium", "Test is always skipped; it never checks anything."))
            if _has_swallows_exception(node):
                findings.append(Finding(path, line, name, "swallowed_exception", "medium", "Test swallows broad exceptions with pass; failures may be hidden."))
    return findings


def analyze_file(path: str | Path) -> list[Finding]:
    p = Path(path)
    try:
        source = p.read_text(encoding="utf-8")
    except Exception as e:
        return [Finding(path=str(p), line=1, test_name="<read>", rule="read_error", severity="medium", message=str(e))]
    return analyze_source(source, path=str(p))


def discover_test_files(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_file() and p.suffix == ".py":
            out.append(p)
        elif p.is_dir():
            for f in sorted(p.rglob("*.py")):
                name = f.name
                if name.startswith("test_") or name.endswith("_test.py"):
                    out.append(f)
    # dedupe
    seen = set()
    uniq = []
    for p in out:
        rp = str(p.resolve())
        if rp not in seen:
            seen.add(rp)
            uniq.append(p)
    return uniq
