import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from legal_doc_reviewer import __version__
from legal_doc_reviewer.clauses import split_clauses

FIXTURE = Path(__file__).parent / "fixtures" / "sample_contract.txt"


def test_version():
    assert __version__ == "0.1.0"


def test_split_clauses_counts_headings():
    clauses = split_clauses(FIXTURE.read_text())
    headings = [h for h, _ in clauses]
    assert headings[0] == ""  # preamble
    assert headings[1].startswith("1. Services")
    assert headings[2].startswith("2. Payment")
    assert headings[3].startswith("3. Limitation of Liability")
    assert headings[4].startswith("4. Termination")
    assert len(clauses) == 5


def test_split_clauses_joins_wrapped_lines():
    clauses = split_clauses(FIXTURE.read_text())
    payment = clauses[2][1]
    assert "30 days of receipt" in payment
    assert "1.5% per month" in payment


def test_cli_review_lists_clauses():
    out = subprocess.run(
        [sys.executable, "-m", "legal_doc_reviewer.cli", "review",
         "--clauses", str(FIXTURE)],
        capture_output=True, text=True, cwd=Path(__file__).resolve().parents[1],
        env={"PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
    )
    assert out.returncode == 0, out.stderr
    assert "5 clause(s)" in out.stdout
    assert "Limitation of Liability" in out.stdout
