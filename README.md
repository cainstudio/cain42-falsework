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

## Open core boundary

**Open (this repo):** detector engine, CLI, rules, CI examples.  
**Commercial/hosted (separate):** org dashboards, multi-repo policy gates, managed PR bot, trend reporting.

## License

Apache-2.0 © 2026 FIRME AI CORPORATION. See [LICENSE](LICENSE).
