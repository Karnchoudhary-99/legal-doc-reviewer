"""Command-line interface: ``legal-doc-reviewer review <file>``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .clauses import split_clauses
from .ingest import UnsupportedFormatError, load_text, supported_suffixes
from .scoring import review_document

_SEVERITY_MARK = {"high": "!!", "medium": " !", "low": "  "}


def _cmd_review(path: Path, show_clauses: bool, as_json: bool) -> int:
    try:
        text = load_text(path)
    except UnsupportedFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    review = review_document(text)

    if as_json:
        print(
            json.dumps(
                {
                    "file": str(path),
                    "clauses": review.clauses_reviewed,
                    "counts": review.counts,
                    "findings": [
                        {
                            "rule": f.rule_id,
                            "title": f.title,
                            "category": f.category,
                            "severity": f.severity,
                            "clause": f.clause_index,
                            "clause_heading": f.clause_heading,
                            "excerpt": f.excerpt,
                            "explanation": f.explanation,
                            "suggestion": f.suggestion,
                        }
                        for f in review.findings
                    ],
                },
                indent=2,
            )
        )
        return 0

    print(f"{path}: {review.clauses_reviewed} clause(s), "
          f"{len(review.findings)} finding(s)")
    if review.counts:
        summary = ", ".join(
            f"{n} {sev}" for sev, n in sorted(review.counts.items())
        )
        print(f"  severity: {summary}")
    if show_clauses:
        for i, (heading, body) in enumerate(split_clauses(text), 1):
            title = heading or f"Clause {i}"
            preview = body if len(body) <= 120 else body[:117] + "..."
            print(f"  {i}. {title}\n     {preview}")
    for finding in review.findings:
        mark = _SEVERITY_MARK[finding.severity]
        heading = finding.clause_heading or f"Clause {finding.clause_index}"
        print(f"\n[{mark}] {finding.severity.upper()} — {finding.title} "
              f"(clause {finding.clause_index}: {heading})")
        print(f"    matched: {finding.excerpt!r}")
        print(f"    why: {finding.explanation}")
        print(f"    fix: {finding.suggestion}")
    if not review.findings:
        print("  No risky clauses found. (This is a pattern check, not "
              "legal advice.)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="legal-doc-reviewer",
        description="AI contract review flagging risky clauses.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    review = sub.add_parser(
        "review", help="Review a contract file (txt, PDF, or DOCX)."
    )
    review.add_argument("file", type=Path, help="Contract file.")
    review.add_argument(
        "--clauses", action="store_true",
        help="Also list every clause before the findings.",
    )
    review.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Print the review as JSON instead of text.",
    )
    args = parser.parse_args(argv)
    if args.command == "review":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_review(args.file, args.clauses, args.as_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
