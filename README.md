# legal-doc-reviewer

AI contract review flagging risky clauses — project #43 of the portfolio program.

Paste or point at a contract; the reviewer splits it into clauses, scores each
one against a rule library (liability caps, indemnity, termination, auto-renewal,
governing law, confidentiality, IP assignment, payment terms, …), and reports
the risky ones with a plain-language explanation and a suggested rewrite.

> **Status:** in progress (reports + batch review done, 2026-12-08).
> Repo stays private until 100% complete + checklist-verified, then public.

## Roadmap

- [x] Project scaffold (src layout, README roadmap, license, gitignore, CI)
- [x] Clause splitter + `review` CLI (clause inventory of a document)
- [x] Plain-text / PDF / DOCX ingestion
- [x] Risk rule library (liability, indemnity, termination, renewal, …)
- [x] Clause scoring + explanations + suggested rewrites
- [x] Severity report (Markdown + JSON) + CLI flags
- [x] Batch review of a folder of contracts
- [x] Golden-set evaluation (precision/recall per rule)

## Quickstart

```bash
pip install -e .
legal-doc-reviewer review tests/fixtures/sample_contract.txt
legal-doc-reviewer review contract.pdf --json
legal-doc-reviewer review contract.docx --report-md review.md --report-json review.json
legal-doc-reviewer review-dir contracts/ --fail-on high
```

## Reports and flags

`review` accepts:

| Flag | Effect |
| ---- | ------ |
| `--report-md PATH` | Also write the review as a Markdown report |
| `--report-json PATH` | Also write the review as a JSON report |
| `--min-severity {high,medium,low}` | Show only findings at or above this severity |
| `--fail-on {high,medium,low}` | Exit 1 if any finding at or above this severity exists (CI gate) |

Exit codes: `0` review done (or `--fail-on` not tripped), `1` `--fail-on`
tripped, `2` usage/input error. Example reports live in `examples/`:
`sample-report.md` (one contract) and `sample-batch-report.md` /
`sample-batch-report.json` (a folder).

## Batch review

`review-dir <folder>` reviews every supported contract in a folder
(non-recursive, sorted by name) and prints a per-file table with clause
and per-severity counts. Unsupported files are skipped and listed; a file
that cannot be loaded is reported and does not stop the rest of the batch.
`--report-md` / `--report-json` write one combined report for the whole
folder; `--min-severity` and `--fail-on` apply to the combined result.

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

## Golden-set evaluation

`src/legal_doc_reviewer/golden.py` holds 28 labelled clause snippets —
one risky and one benign near-miss per rule. `legal-doc-reviewer evaluate`
scores the rule library against them and prints per-rule precision /
recall / F1 plus micro-averaged totals:

```bash
legal-doc-reviewer evaluate            # exits 1 if F1 < 0.8
legal-doc-reviewer evaluate --min-f1 0.9 --report-md eval.md
```

Current baseline (see `examples/golden-set-evaluation.md`): **28/28 exact
matches, F1 1.000**. CI runs the same gate on every push, so a rule change
that breaks a golden case fails the build.

## Depth (post-roadmap hardening)

Reserved for the pace-rule window: more rules, edge cases, evaluation
golden-set, report polish.
