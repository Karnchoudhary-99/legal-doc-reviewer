# legal-doc-reviewer

AI contract review flagging risky clauses — project #43 of the portfolio program.

Paste or point at a contract; the reviewer splits it into clauses, scores each
one against a rule library (liability caps, indemnity, termination, auto-renewal,
governing law, confidentiality, IP assignment, payment terms, …), and reports
the risky ones with a plain-language explanation and a suggested rewrite.

> **Status:** in progress (scaffold, 2026-12-08). Repo stays private until
> 100% complete + checklist-verified, then public.

## Roadmap

- [x] Project scaffold (src layout, README roadmap, license, gitignore, CI)
- [x] Clause splitter + `review` CLI (clause inventory of a document)
- [ ] Plain-text / PDF / DOCX ingestion
- [ ] Risk rule library (liability, indemnity, termination, renewal, …)
- [ ] Clause scoring + explanations + suggested rewrites
- [ ] Severity report (Markdown + JSON) + CLI flags
- [ ] Batch review of a folder of contracts
- [ ] Golden-set evaluation (precision/recall per rule)

## Quickstart

```bash
pip install -e .
legal-doc-reviewer review tests/fixtures/sample_contract.txt
```

## Depth (post-roadmap hardening)

Reserved for the pace-rule window: more rules, edge cases, evaluation
golden-set, report polish.
