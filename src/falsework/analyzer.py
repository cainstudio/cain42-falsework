from __future__ import annotations

import ast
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


TAUTOLOGICAL_ASSERTS = {
    (True,),
    (1,),
    ("ok",),
}


def _is_tautological_assert(node: ast.Assert) -> bool:
    t = node.test
    if isinstance(t, ast.Constant):
        return bool(t.value) is True and t.value not in (False, 0, None, "")
    if isinstance(t, ast.Compare) and isinstance(t.left, ast.Constant) and len(t.ops) == 1 and len(t.comparators) == 1:
        op = t.ops[0]
        right = t.comparators[0]
        if isinstance(right, ast.Constant):
            if isinstance(op, (ast.Eq, ast.Is, ast.LessEq, ast.GreaterEq)) and t.left.value == right.value:
                return True
    return False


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
        if isinstance(n, ast.Assert) and _is_tautological_assert(n):
            return True
    return False


def _has_swallows_exception(node: ast.AST) -> bool:
    for n in ast.walk(node):
        if isinstance(n, ast.ExceptHandler):
            body = [s for s in n.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))]
            if len(body) == 1 and isinstance(body[0], ast.Pass):
                # except ...: pass
                if n.type is None or (isinstance(n.type, ast.Name) and n.type.id in {"Exception", "BaseException"}):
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
