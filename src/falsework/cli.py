from __future__ import annotations

import argparse
import json
from pathlib import Path

from .analyzer import analyze_file, discover_test_files

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3}


def cmd_scan(args: argparse.Namespace) -> int:
    files = discover_test_files(args.paths)
    findings = []
    for f in files:
        findings.extend(analyze_file(f))

    threshold = SEVERITY_RANK[args.fail_on]
    failing = [f for f in findings if SEVERITY_RANK.get(f.severity, 0) >= threshold]

    if args.json:
        print(json.dumps({
            "ok": len(failing) == 0,
            "files_scanned": len(files),
            "findings": [f.to_dict() for f in findings],
            "failing_count": len(failing),
            "fail_on": args.fail_on,
        }, ensure_ascii=False, indent=2))
    else:
        print(f"FALSEWORK scan: {len(files)} test file(s) scanned")
        if not findings:
            print("No fake/always-pass patterns found.")
        else:
            for f in findings:
                print(f"[{f.severity.upper()}] {f.path}:{f.line} {f.test_name} - {f.rule}: {f.message}")
            print(f"\nFindings: {len(findings)} (failing threshold '{args.fail_on}': {len(failing)})")
        print("Result:", "PASS" if len(failing) == 0 else "FAIL")

    return 0 if len(failing) == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="falsework", description="CAIN-42 FALSEWORK: detect fake or always-pass tests.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="Scan test files for fake/always-pass patterns")
    s.add_argument("paths", nargs="*", default=["."], help="Files or directories to scan (default: .)")
    s.add_argument("--json", action="store_true", help="JSON output")
    s.add_argument("--fail-on", choices=["high", "medium", "low", "none"], default="high", help="Fail threshold (default: high)")
    s.set_defaults(func=cmd_scan)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.fail_on == "none":
        args.fail_on = "high"  # still report, but treat as no-fail threshold via special handling
        # handle none by setting threshold above high
        files = discover_test_files(args.paths)
        findings = []
        for f in files:
            findings.extend(analyze_file(f))
        if args.json:
            print(json.dumps({"ok": True, "files_scanned": len(files), "findings": [f.to_dict() for f in findings], "failing_count": 0, "fail_on": "none"}, ensure_ascii=False, indent=2))
        else:
            print(f"FALSEWORK scan: {len(files)} test file(s) scanned")
            for f in findings:
                print(f"[{f.severity.upper()}] {f.path}:{f.line} {f.test_name} - {f.rule}: {f.message}")
            print("Result: PASS (fail-on=none)")
        return 0
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
