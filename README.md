# legal-doc-reviewer

AI contract review flagging risky clauses — project #43 of the portfolio program.

Paste or point at a contract; the reviewer splits it into clauses, scores each
one against a rule library (liability caps, indemnity, termination, auto-renewal,
governing law, confidentiality, IP assignment, payment terms, …), and reports
the risky ones with a plain-language explanation and a suggested rewrite.

> **Status:** roadmap complete (2026-12-08); depth hardening in progress.
> Repo stays private until the pace window opens (~2026-12-13), then
> self-review checklist + public flip.

## Roadmap

- [x] Project scaffold (src layout, README roadmap, license, gitignore, CI)
- [x] Clause splitter + `review` CLI (clause inventory of a document)
- [x] Plain-text / PDF / DOCX ingestion
- [x] Risk rule library (liability, indemnity, termination, renewal, …)
- [x] Clause scoring + explanations + suggested rewrites
- [x] Severity report (Markdown + JSON) + CLI flags
- [x] Batch review of a folder of contracts
- [x] Golden-set evaluation (precision/recall per rule)
- [x] Negation-safe rules (exclusions), risk score + band, clause categories
- [x] Custom rules from a JSON file, HTML reports

## Quickstart

```bash
pip install -e .
legal-doc-reviewer review tests/fixtures/sample_contract.txt
legal-doc-reviewer review contract.pdf --json
legal-doc-reviewer review contract.docx --report-md review.md --report-json review.json --report-html review.html
legal-doc-reviewer review-dir contracts/ --fail-on high
legal-doc-reviewer review contract.txt --rules examples/custom-rules.json
```

## Reports and flags

`review` accepts:

| Flag | Effect |
| ---- | ------ |
| `--report-md PATH` | Also write the review as a Markdown report |
| `--report-json PATH` | Also write the review as a JSON report |
| `--report-html PATH` | Also write the review as a standalone HTML report |
| `--rules PATH` | Also apply user-defined rules from a JSON file |
| `--min-severity {high,medium,low}` | Show only findings at or above this severity |
| `--fail-on {high,medium,low}` | Exit 1 if any finding at or above this severity exists (CI gate) |

The text header prints the document **risk score and band** (0–100;
high findings count 10, medium 4, low 1; bands Low 0–9, Moderate 10–24,
High 25–49, Critical 50+) plus a **clause breakdown by category**
(liability, indemnity, termination, payment, confidentiality, IP,
general). Reports carry the same numbers. Example reports live in
`examples/`: `sample-report.md` (one contract) and
`sample-batch-report.md` / `sample-batch-report.json` (a folder).

## Batch review

`review-dir <folder>` reviews every supported contract in a folder
(non-recursive, sorted by name) and prints a per-file table with clause
and per-severity counts. Unsupported files are skipped and listed; a file
that cannot be loaded is reported and does not stop the rest of the batch.
`--report-md` / `--report-json` / `--report-html` write one combined report
for the whole folder; `--min-severity` and `--fail-on` apply to the combined
result.

## Supported formats

| Format | How it is read |
| ------ | -------------- |
| `.txt`, `.md` | Read directly as UTF-8 |
| `.pdf` | Text extracted with `pypdf` |
| `.docx` | Paragraphs read from `word/document.xml` (stdlib only, no extra dependency) |

Any other suffix is rejected with a clear error.

## Risk rules

14 rules across liability, indemnity, termination, payment,
confidentiality, IP and general terms. Each finding reports the matched
excerpt, a plain-language explanation, and a suggested rewrite.

| Rule | Severity |
| ---- | -------- |
| Unlimited liability | high |
| Uncapped indemnity | high |
| Broad IP assignment (all work product) | high |
| Unilateral amendment without notice | high |
| Very low liability cap | medium |
| One-sided indemnity at the indemnifier's sole cost | medium |
| Termination for convenience | medium |
| Very short termination notice (14 days or less) | medium |
| Auto-renewal | medium |
| Steep late-payment interest (1%+/month) | medium |
| Non-compete restriction | medium |
| All fees immediately due on termination | low |
| Very long payment terms (90+ days) | low |
| Perpetual confidentiality obligation | low |

Nothing here is legal advice — the output is a review aid. Every rule
has a risky/benign test pair in `tests/test_rules.py`, so an over-greedy
pattern fails loudly.

**Negation guard.** A rule may carry `exclusions` — regexes for the
negated wording of the same risk ("shall not automatically renew",
"nothing creates unlimited liability"). When an exclusion matches, the
rule does not fire even if a pattern matched: the clause is explicitly
saying the risky thing does *not* apply. The golden set has a benign
near-miss for every exclusion.

## Custom rules

Add house rules without touching the built-in library — for example
"no arbitration in California" or "payment terms must be net 30".
`examples/custom-rules.json` shows the format:

```json
{
  "rules": [
    {
      "id": "no-arbitration-ca",
      "title": "Arbitration in California",
      "category": "general",
      "severity": "medium",
      "patterns": ["arbitrat\\w+.{0,60}california"],
      "exclusions": ["arbitration is optional"],
      "explanation": "Why this matters.",
      "suggestion": "What to ask for instead."
    }
  ]
}
```

Run with `review --rules examples/custom-rules.json` (or
`review-dir --rules ...`). The file is validated up front: unknown
severity, a bad regex, a duplicate id, or an id colliding with a
built-in rule is a hard error naming the rule, and the CLI exits 2.

## Golden-set evaluation

`src/legal_doc_reviewer/golden.py` holds 33 labelled clause snippets —
one risky and one benign near-miss per rule, plus 5 negated near-misses
that must stay quiet. `legal-doc-reviewer evaluate` scores the rule
library against them and prints per-rule precision / recall / F1 plus
micro-averaged totals:

```bash
legal-doc-reviewer evaluate            # exits 1 if F1 < 0.8
legal-doc-reviewer evaluate --min-f1 0.9 --report-md eval.md
```

Current baseline (see `examples/golden-set-evaluation.md`): **33/33 exact
matches, F1 1.000**. CI runs the same gate on every push, so a rule change
that breaks a golden case fails the build.

## Depth (post-roadmap hardening)

Pace-rule window work, beyond the roadmap:

- **Negation-safe rules** — exclusions suppress a rule when the clause
  negates the risk; 5 golden near-misses prove it.
- **Risk score + band** — weighted 0–100 score (high 10 / medium 4 /
  low 1) with Low/Moderate/High/Critical bands, in CLI output and every
  report format. Sample contract: 9 (Low).
- **Clause categories** — each clause is classified by heading, then
  body keywords (liability, indemnity, termination, payment,
  confidentiality, IP, general); the breakdown is reported per document
  and per batch.
- **Custom rules** — team-defined rules from a JSON file, validated up
  front, run alongside the built-ins.
- **HTML reports** — standalone, dependency-free HTML with the same
  content as the Markdown/JSON reports; contract text is escaped.
