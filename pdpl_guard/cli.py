"""pdpl-guard command line: scan or redact a file (or stdin)."""

from __future__ import annotations

import argparse
import json
import sys

from .detector import CONFIDENCE_RANK, detect
from .redactor import redact


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8") as f:
        return f.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pdpl-guard", description="Find and redact Saudi personal data in text.")
    sub = parser.add_subparsers(dest="action", required=True)

    for name, help_text in (("scan", "list personal data found in the input"), ("redact", "print the input with personal data replaced")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("path", nargs="?", default="-", help="file to read, or - for stdin (default)")
        p.add_argument("--min-confidence", choices=sorted(CONFIDENCE_RANK), default="medium")

    scan = sub.choices["scan"]
    scan.add_argument("--json", action="store_true", help="machine-readable output")
    scan.add_argument(
        "--fail-on-findings",
        action="store_true",
        help="exit with status 1 if anything is found (for CI / pre-commit checks on prompts and logs)",
    )

    args = parser.parse_args(argv)
    text = _read(args.path)

    if args.action == "redact":
        sys.stdout.write(redact(text, min_confidence=args.min_confidence).text)
        return 0

    findings = detect(text, min_confidence=args.min_confidence)
    if args.json:
        print(json.dumps([f.to_dict() for f in findings], ensure_ascii=False, indent=2))
    else:
        for f in findings:
            # Only the kind and position are printed, never the value, so scan
            # output is safe to paste into a ticket or CI log.
            print(f"{f.kind:<15} offset {f.start}-{f.end}  confidence={f.confidence}")
        print(f"{len(findings)} finding(s)", file=sys.stderr)
    return 1 if (args.fail_on_findings and findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
