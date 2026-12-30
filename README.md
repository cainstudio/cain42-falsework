# CAIN-42 FALSEWORK (Open Core)

**Deterministic detector for fake or always-pass tests.**

FALSEWORK scans Python test files and flags patterns that make tests look green without actually verifying behavior.

This is **Open Core #3** in the CAIN-42 open-core series by FIRME AI CORPORATION.

## Why this exists

AI coding agents can produce tests that pass but prove nothing: `assert True`, empty tests, no assertions, or swallowed exceptions. FALSEWORK catches those patterns before they reach CI.

## 60-second quickstart

```bash
git clone https://github.com/cainstudio/cain42-falsework.git
cd cain42-falsework
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
```

Scan tests:

```bash
falsework scan tests/
```

Example output:

```text
FALSEWORK scan: 1 test file(s) scanned
[HIGH] tests/test_bad.py:1 test_fake_pass - tautological_assert: Test contains only tautological assertions (always true).
[HIGH] tests/test_bad.py:4 test_empty - empty_test: Test body is empty or pass-only; it cannot fail.
[HIGH] tests/test_bad.py:12 test_no_assert - no_assertion: Test has no meaningful assertion/expected-failure check.
Result: FAIL
```

Exit code: `0` = pass, `1` = findings at/above threshold.

## What it detects (v0.1, Python)

| Rule | Severity | Example |
|---|---:|---|
| `empty_test` | high | `def test_x(): pass` |
| `tautological_assert` | high | `assert True`, `assert 1 == 1` |
| `no_assertion` | high | test runs code but never asserts / expects failure |
| `swallowed_exception` | medium | `except Exception: pass` hiding failures |

## CLI

```bash
falsework scan .                     # scan current dir for test_*.py / *_test.py
falsework scan tests/ --json         # JSON output
falsework scan tests/ --fail-on high # fail on high only (default)
falsework scan tests/ --fail-on none # report only
```

## GitHub Action

```yaml
name: falsework
on: [pull_request]
jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install git+https://github.com/cainstudio/cain42-falsework.git
      - run: falsework scan .
```

## Limits (v0.1)

- **Python only** (AST/static heuristic). JS/TS next.
- Static analysis cannot prove a test is good; it catches obvious fake/empty patterns.
- A clean result is not proof of correctness.
- Some tests may use helper assertions; review findings in context.

## Role, tests and limits

- **Role:** finds tests that cannot fail. It works on its own; the CAIN-42 engine does not depend on it.
- **Tests:** 50. Run `pip install -e . pytest && pytest`.
- **Fixed after the Scan 16 audit:** the scanner crashed on any assertion comparing two constants, such as `assert 1 == 1`, because the code named `ast.LessEq` and `ast.GreaterEq`, which do not exist in Python. The whole scan ended in a traceback. It now reports those assertions, with tests. **This README then said that assertions comparing two constants are reported. That was too much:** the Scan 17 audit showed that `assert 2 > 1` and `assert 1 != 2` were not.
- **Changed after the Scan 17 audit:** an assertion made only of constants is now calculated, with every comparison, chains, `not`, `and`, `or`, and the matching `self.assert...` calls, and reported when it is always true. Constant expressions with arithmetic, f-strings or calls, such as `assert 1 + 1 == 2`, are still missed.
- **It misses, tried on 28 December 2026:** `assert f() or True`, `assert (f(), "msg")`, `assert len([]) >= 0`, an assertion after `return` or `pytest.skip()` and an assertion under `if False:`: 6 of the 12 fake tests we tried (7 before the repair below). Found while preparing Scan 15: it also misses `except Exception: return` around the assertion. A clean scan therefore does not mean that the tests are good.
- **Added after the Scan 15 audit:** `self.assertTrue(True)`, always-skipped tests, `assert f() == f()` (so also `assert x == x`) and `except AssertionError: pass` are now reported. The last three are medium: add `--fail-on medium` to fail on them.

**Independent checks: none.** All tests are our own. What FIRME AI claims about CAIN-42, with evidence and failures, is kept in one place: [status](https://github.com/cainstudio/cain-42-public-evidence/blob/main/README.md). This repository holds no result of the CAIN-42 research.

## Open core boundary

**Open (this repo):** detector engine, CLI, rules, CI examples.  
**Commercial/hosted (separate):** org dashboards, multi-repo policy gates, managed PR bot, trend reporting.

## License

Apache-2.0 © 2026 FIRME AI CORPORATION. See [LICENSE](LICENSE).
