"""Batch review: review every supported contract in one folder.

Files are reviewed in sorted name order, non-recursively. Files whose
suffix is not a supported contract format are skipped (listed, not
reviewed); files that fail to load are reported and do not stop the rest
of the batch. The result is a :class:`BatchReview` with per-file reviews,
totals, and combined Markdown/JSON rendering for the whole folder.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .ingest import load_text, supported_suffixes
from .report import filter_findings, render_markdown, review_to_dict
from .rules import Rule
from .scoring import DocumentReview, review_document

__all__ = ["BatchReview", "FileReview", "review_directory"]


@dataclass(frozen=True)
class FileReview:
    """The review of one file inside a batch."""

    path: Path
    review: DocumentReview


@dataclass
class BatchReview:
    """The review of a whole folder of contracts."""

    directory: Path
    results: list[FileReview] = field(default_factory=list)
    skipped: list[Path] = field(default_factory=list)
    failed: list[Path] = field(default_factory=list)

    @property
    def files_reviewed(self) -> int:
        return len(self.results)

    @property
    def files_skipped(self) -> int:
        return len(self.skipped)

    @property
    def total_findings(self) -> int:
        return sum(len(r.review.findings) for r in self.results)

    @property
    def total_counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for result in self.results:
            for severity, n in result.review.counts.items():
                out[severity] = out.get(severity, 0) + n
        return out

    @property
    def combined(self) -> DocumentReview:
        """All findings across the batch as one review (for ``--fail-on``)."""
        findings = [f for r in self.results for f in r.review.findings]
        clauses = sum(r.review.clauses_reviewed for r in self.results)
        breakdown: dict[str, int] = {}
        for result in self.results:
            for category, n in result.review.category_breakdown.items():
                breakdown[category] = breakdown.get(category, 0) + n
        return DocumentReview(
            clauses_reviewed=clauses,
            findings=findings,
            category_breakdown=breakdown,
        )

    def filtered(self, min_severity: str) -> "BatchReview":
        """A copy keeping only findings at or above *min_severity*."""
        return BatchReview(
            directory=self.directory,
            results=[
                FileReview(
                    path=r.path,
                    review=filter_findings(r.review, min_severity),
                )
                for r in self.results
            ],
            skipped=list(self.skipped),
            failed=list(self.failed),
        )

    def render_markdown(self) -> str:
        """Combined Markdown report: one section per reviewed file."""
        lines = [f"# Batch contract review: {self.directory.name}", ""]
        lines.append(f"Source folder: `{self.directory}`")
        lines.append(
            f"Contracts reviewed: **{self.files_reviewed}** — "
            f"skipped: **{self.files_skipped}** — "
            f"findings: **{self.total_findings}**"
        )
        lines.append("")
        if self.total_counts:
            lines.append("| Severity | Findings |")
            lines.append("| -------- | -------: |")
            for severity in ("high", "medium", "low"):
                if severity in self.total_counts:
                    lines.append(f"| {severity} | {self.total_counts[severity]} |")
            lines.append("")
        for result in self.results:
            # render_markdown already starts with a "# Contract review" title;
            # demote it to a section so the batch report has one top title.
            section = render_markdown(result.review, result.path)
            section = section.replace("# Contract review:", "## File:", 1)
            lines.append(section.rstrip())
            lines.append("")
        if self.skipped:
            lines.append("## Skipped")
            lines.append("")
            for path in self.skipped:
                lines.append(f"- `{path.name}` (unsupported format)")
            lines.append("")
        lines.append(
            "> This is a pattern-based review aid, not legal advice. "
            "Have a lawyer read each contract before signing."
        )
        lines.append("")
        return "\n".join(lines)

    def render_html(self) -> str:
        """Combined HTML report: one section per reviewed file."""
        from .report import HTML_STYLE, render_html

        lines = [
            "<!DOCTYPE html>",
            "<html lang=\"en\"><head><meta charset=\"utf-8\">",
            f"<title>Batch contract review: {self.directory.name}</title>",
            f"<style>{HTML_STYLE}</style></head><body>",
            f"<h1>Batch contract review: {self.directory.name}</h1>",
            f"<p>Source folder: <code>{self.directory}</code></p>",
            f"<p>Contracts reviewed: <strong>{self.files_reviewed}</strong> — "
            f"skipped: <strong>{self.files_skipped}</strong> — "
            f"findings: <strong>{self.total_findings}</strong> — "
            f"risk: <strong>{self.combined.risk_score} "
            f"({self.combined.risk_band})</strong></p>",
        ]
        for result in self.results:
            # render_html is a full page; take its <body> content and
            # demote the file title to a section heading.
            page = render_html(result.review, result.path)
            body = page.split("<body>", 1)[1].rsplit("</body>", 1)[0]
            body = body.replace("<h1>", "<h2>", 1).replace("</h1>", "</h2>", 1)
            lines.append(body)
        if self.skipped:
            lines.append("<h2>Skipped</h2><ul>")
            for path in self.skipped:
                lines.append(f"<li><code>{path.name}</code> (unsupported format)</li>")
            lines.append("</ul>")
        lines.append(
            "<p class=\"disclaimer\">This is a pattern-based review aid, "
            "not legal advice. Have a lawyer read each contract before "
            "signing.</p>"
        )
        lines.append("</body></html>")
        return "\n".join(lines)

    def render_json(self) -> str:
        """Combined JSON report: one entry per reviewed file."""
        return json.dumps(
            {
                "directory": str(self.directory),
                "files_reviewed": self.files_reviewed,
                "files_skipped": self.files_skipped,
                "total_findings": self.total_findings,
                "counts": self.total_counts,
                "risk_score": self.combined.risk_score,
                "risk_band": self.combined.risk_band,
                "files": [
                    review_to_dict(result.review, result.path)
                    for result in self.results
                ],
                "skipped": [str(p) for p in self.skipped],
                "failed": [str(p) for p in self.failed],
            },
            indent=2,
        )


def review_directory(
    directory: str | Path, rules: list[Rule] | None = None
) -> BatchReview:
    """Review every supported contract file in *directory* (sorted, flat).

    Raises ``NotADirectoryError`` when *directory* is not a directory.
    Files that cannot be loaded (corrupt PDF/DOCX, unreadable text) land
    in ``failed`` and do not stop the batch.
    """
    directory = Path(directory)
    if not directory.is_dir():
        raise NotADirectoryError(f"no such directory: {directory}")
    batch = BatchReview(directory=directory)
    for path in sorted(directory.iterdir(), key=lambda p: p.name):
        if not path.is_file():
            continue
        if path.suffix.lower() not in supported_suffixes():
            batch.skipped.append(path)
            continue
        try:
            text = load_text(path)
        except (ValueError, OSError):
            batch.failed.append(path)
            continue
        batch.results.append(
            FileReview(path=path, review=review_document(text, rules=rules))
        )
    return batch
