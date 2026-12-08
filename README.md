# legal-doc-reviewer

AI contract review flagging risky clauses — project #43 of the portfolio program.

Paste or point at a contract; the reviewer splits it into clauses, scores each
one against a rule library (liability caps, indemnity, termination, auto-renewal,
governing law, confidentiality, IP assignment, payment terms, …), and reports
the risky ones with a plain-language explanation and a suggested rewrite.

> **Status:** in progress (ingestion + rule library done, 2026-12-08).
> Repo stays private until 100% complete + checklist-verified, then public.

## Roadmap

- [x] Project scaffold (src layout, README roadmap, license, gitignore, CI)
- [x] Clause splitter + `review` CLI (clause inventory of a document)
- [x] Plain-text / PDF / DOCX ingestion
- [x] Risk rule library (liability, indemnity, termination, renewal, …)
- [x] Clause scoring + explanations + suggested rewrites
- [ ] Severity report (Markdown + JSON) + CLI flags
- [ ] Batch review of a folder of contracts
- [ ] Golden-set evaluation (precision/recall per rule)

## Quickstart

```bash
pip install -e .
legal-doc-reviewer review tests/fixtures/sample_contract.txt
legal-doc-reviewer review contract.pdf --json
```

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

## Depth (post-roadmap hardening)

Reserved for the pace-rule window: more rules, edge cases, evaluation
golden-set, report polish.
