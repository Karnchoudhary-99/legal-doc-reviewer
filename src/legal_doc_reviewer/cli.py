"""Command-line interface: ``legal-doc-reviewer review <file>``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .clauses import split_clauses


def _cmd_review(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    clauses = split_clauses(text)
    print(f"{path}: {len(clauses)} clause(s)")
    for i, (heading, body) in enumerate(clauses, 1):
        title = heading or f"Clause {i}"
        preview = body if len(body) <= 120 else body[:117] + "..."
        print(f"  {i}. {title}\n     {preview}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="legal-doc-reviewer",
        description="AI contract review flagging risky clauses.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    review = sub.add_parser("review", help="List the clauses of a contract file.")
    review.add_argument("file", type=Path, help="Contract file (plain text).")
    args = parser.parse_args(argv)
    if args.command == "review":
        if not args.file.is_file():
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        return _cmd_review(args.file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
