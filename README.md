# legal-doc-reviewer

AI contract review flagging risky clauses — project #43 of the portfolio program.

Paste or point at a contract; the reviewer splits it into clauses, scores each
one against a rule library (liability caps, indemnity, termination, auto-renewal,
governing law, confidentiality, IP assignment, payment terms, …), and reports
the risky ones with a plain-language explanation and a suggested rewrite.

> **Status:** complete (2026-12-13). Self-review passed from a fresh clone:
> 1,115 pytest tests green, golden-set evaluation F1 1.000, example reports
> in `examples/`, MIT licensed.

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
- [x] Contract-version diff (`diff`): added/removed/changed clauses, findings delta, risk change
- [x] Obligation/deadline extraction (`obligations`): who owes what, by when
- [x] PII detection + redaction (`redact`): email, phone, SSN, card, IBAN → safe redacted copy + report
- [x] Deadline calendar export (`obligations --calendar`): dated obligations → all-day events, the rest → to-dos (.ics)
- [x] Automatic fixes (`fix`): suggested rewrites applied as a redline draft, with a fix report
- [x] Executive summary (`summarize`): one-page plain-language summary — parties, dates, economics, risk, obligations
- [x] Defined-terms check (`defined-terms`): which terms are defined, which capitalised terms are used but never defined, which definitions are never used
- [x] Cross-reference check (`xrefs`): section/clause/article references that resolve or dangle, external exhibit/schedule references, attached-but-unreferenced exhibits
- [x] Internal conflict check (`conflicts`): two clauses stating different values for the same thing — termination notice, renewal notice, liability cap, governing law, payment terms
- [x] Missing-clause check (`missing-clauses`): clauses the contract's type normally carries but the text does not — governing law and IP in the sample MSA
- [x] Signature check (`signatures`): which parties have a signed signature block, which left it blank — an unsigned draft reports no blocks, not missing parties
- [x] Renewal check (`renewal`): automatic vs by-agreement renewal, initial and renewal terms, the opt-out notice window — a window under 30 days, no stated way to stop it, or a renewal longer than the initial term is an open issue
- [x] Assignment check (`assignment`): freely permitted, consent required, or prohibited — who may assign, whether consent must be reasonable, affiliate carve-outs, change of control treated as an assignment
- [x] Force majeure check (`force-majeure`): which events count, the duty to give notice, the exit if the event drags on, the duty to mitigate — a clause covering only one event category, with no notice, no way out, or no mitigation duty is an open issue
- [x] Confidentiality check (`confidentiality`): mutual or one-way, the survival period, the carve-outs, the duty to return or destroy — a clause with no carve-outs, no survival after termination, or no return-or-destroy duty is an open issue
- [x] Payment terms check (`payment`): the due period, late-payment interest, invoicing terms, acceptance gating — a term over 60 days, no invoicing terms, or acceptance-gated payment with no deemed-acceptance deadline is an open issue
- [x] Termination check (`termination`): termination for convenience, termination for cause, the cure period, immediate termination — one-sided convenience, a cure period under 30 days, or immediate termination with no cure is an open issue
- [x] Liability cap check (`liability`): the cap in months of fees, the consequential-damages waiver, one-sidedness — unlimited liability, a cap of one month's fees or less, or a one-sided cap is an open issue
- [x] Governing law and disputes check (`disputes`): the governing law, the mechanism, the arbitration seat and rules, any jury waiver — arbitration with no seat or no rules, a jury waiver, or a disputes clause with no governing law is an open issue
- [x] Intellectual property check (`ip`): who owns the work product, the licence granted to the client, whether the provider's pre-existing IP is carved out — unclear ownership, the provider keeping the work product, no licence to use it, a licence with no right to modify, a licence that ends at termination, or an assignment with no background-IP carve-out is an open issue
- [x] Indemnity check (`indemnity`): who indemnifies whom, what the indemnity covers, whether it is capped, whether it carries a duty to defend, notice and cooperation — a one-sided indemnity, an uncapped indemnity, no duty to defend, third-party cover with no IP cover, no notice or cooperation, or a direction that never says which side indemnifies is an open issue
- [x] Warranty check (`warranty`): who warrants what, the warranty period, any disclaimer, the remedy for breach, the claim notice window — everything disclaimed as is, nothing promised, a period under 90 days, no remedy, an exclusive remedy with no refund, or a claim window under 15 days is an open issue
- [x] Data protection check (`data-protection`): controller/processor roles, documented-instructions limit, named security measures, sub-processor consent, breach notice window, data-subject assistance, return or deletion, transfers abroad — no instructions limit, no named security, unrestricted sub-processors, no or slow (over 72 hours) breach notice, no return or deletion, transfers without safeguards, or no assistance is an open issue
- [x] Insurance check (`insurance`): coverage types, minimum limits, certificate of insurance, additional insured, cancellation notice, tail coverage, self-insurance — no types named, no or low (under 1,000,000) minimum limit, no certificate, client not an additional insured, no or short (under 30 days) cancellation notice, self-insurance in lieu of cover, or claims-made cover with no post-termination tail is an open issue
- [x] Notices check (`notices`): writing requirement, delivery methods, notice addresses, deemed receipt, email confirmation, address-change mechanism — oral notices, no writing requirement, no methods, no addresses, no deemed-receipt rule, deemed received when sent, email with no confirmation, email ruled invalid, no way to update an address, or fax as the only method is an open issue
- [x] Non-solicitation check (`non-solicitation`): direction, who is off limits, duration, hiring coverage, carve-outs — one-sided, direction unclear, no duration, over 24 months, no general-advertising carve-out, a hiring ban with no unsolicited route, or every employee covered is an open issue
- [x] Audit rights check (`audit-rights`): scope, notice period, frequency cap, business-hours limit, auditor confidentiality, cost allocation and underpayment threshold, lookback — no or short (under 5 days) notice, no frequency limit, no confidentiality, the audited party paying, a threshold over 10%, no or long (over 3 years) lookback, or unbounded premises/systems access is an open issue
- [x] Service levels check (`service-levels`): availability commitment, measurement period, service credits and cap, sole-remedy wording, claim window, excluded downtime, chronic-failure exit, reporting — no commitment, under 99%, target-only wording, no measurement period, no credits, a cap of 10% or less, credits as sole remedy, a claim window under 30 days, no chronic-failure exit, or no reporting is an open issue
- [x] Subcontracting check (`subcontracting`): permission (prohibited, consent, notice-only, unrestricted), notice period, approved list, objection right, flow-down, retained liability, affiliate carve-out — unrestricted subcontracting, permission unstated, notice under 30 days, no flow-down, liability not retained or disclaimed, no objection right, no approved list, or a blanket affiliate carve-out is an open issue
- [x] Exit assistance check (`exit-assistance`): assistance offered on expiry/termination, period, fees, data return in a usable format, certified deletion, successor cooperation, withholding pending payment, discretionary termination, knowledge transfer — no assistance offered, a period under 90 days, premium/then-current or unstated fees, no usable data return, deletion not certified, no successor cooperation, data withheld pending payment, assistance terminable at the provider's discretion, or no knowledge transfer is an open issue
- [x] Publicity check (`publicity`): consent to use name/logo/trademarks, covered channels (marketing materials, press releases, customer lists, case studies), approval of materials, revocation, removal duty and period, endorsement, one-sided use, disclosure of the deal — use without consent, consent unstated, no approval of materials, deemed consent or approval, no revocation, no or slow (over 30 days) removal, use surviving termination, implied endorsement, one-sided publicity, or disclosure of the existence/terms is an open issue
- [x] General provisions check (`general-provisions`): entire agreement, severability, no-waiver protection, written-amendment requirement, counterparts and electronic signatures, third-party beneficiaries, headings, construction, cumulative remedies, order of precedence — no entire agreement, no severability, court reformation, no waiver protection, no signed-writing requirement, oral or unilateral amendment, third-party beneficiaries granted or unstated, no counterparts, electronic signatures rejected, headings part of the agreement, construction against one party, exclusive remedies, provider terms prevailing, or no order of precedence is an open issue
- [x] Change control check (`change-control`): written change requests, impact assessment with the effect on fees and timetable, approval before work starts, rejection right, emergency route, response period — no written request, no impact assessment, no fee or timetable impact stated, work before approval or proceeding without a signed change order, deemed approval, oral changes, unilateral scope change, no rejection right, an assessment fee, no or slow (over 15 days) response, or no emergency route is an open issue
- [x] Compliance check (`compliance`): compliance with applicable laws, anti-bribery, sanctions/export controls, modern slavery, environmental compliance, flow-down to subcontractors/personnel, duty to report breaches with reporting period, termination/suspension for breach, training/records/audit cooperation — no compliance-with-laws duty, no anti-bribery, sanctions or modern-slavery undertaking, no flow-down, no duty to report breaches, no termination/suspension right, a one-sided duty, disclaimed responsibility, or compliance limited to laws at signing is an open issue
- [x] Full review (`full-review`): every check in one report — verdict, before-signing checklist, risk findings, obligations, defined terms, cross-references, internal conflicts, missing clauses, signatures, renewal, assignment, personal data
- [x] Contract-type detection: title match, then body signals, "Unknown" instead of guessing; `--contract-type` override on `summarize` and `full-review`
- [x] Config file: `.legal-doc-reviewer.toml` or `[tool.legal-doc-reviewer]` in `pyproject.toml` for `rules` / `fail_on` / `min_severity` / `contract_type` defaults; flags win over config

## Quickstart

```bash
pip install -e .
legal-doc-reviewer review tests/fixtures/sample_contract.txt
legal-doc-reviewer review contract.pdf --json
legal-doc-reviewer review contract.docx --report-md review.md --report-json review.json --report-html review.html
legal-doc-reviewer review-dir contracts/ --fail-on high
legal-doc-reviewer review contract.txt --rules examples/custom-rules.json
legal-doc-reviewer diff contract-v1.txt contract-v2.txt --fail-on medium
legal-doc-reviewer obligations contract.txt
legal-doc-reviewer fix contract.txt --report-md fix-report.md
legal-doc-reviewer summarize contract.txt --report-md summary.md
legal-doc-reviewer defined-terms contract.txt --report-md defined-terms.md
legal-doc-reviewer xrefs contract.txt --report-md xrefs.md
legal-doc-reviewer conflicts tests/fixtures/conflicts/sample-conflict-contract.txt --report-md conflicts.md
legal-doc-reviewer missing-clauses contract.txt --report-md missing-clauses.md
legal-doc-reviewer signatures contract.txt --report-md signatures.md
legal-doc-reviewer renewal contract.txt --report-md renewal.md
legal-doc-reviewer assignment contract.txt --report-md assignment.md
legal-doc-reviewer force-majeure contract.txt --report-md force-majeure.md
legal-doc-reviewer confidentiality contract.txt --report-md confidentiality.md
legal-doc-reviewer payment contract.txt --report-md payment.md
legal-doc-reviewer termination contract.txt --report-md termination.md
legal-doc-reviewer liability contract.txt --report-md liability.md
legal-doc-reviewer disputes contract.txt --report-md disputes.md
legal-doc-reviewer ip contract.txt --report-md ip.md
legal-doc-reviewer indemnity contract.txt --report-md indemnity.md
legal-doc-reviewer warranty contract.txt --report-md warranty.md
legal-doc-reviewer data-protection contract.txt --report-md data-protection.md
legal-doc-reviewer insurance contract.txt --report-md insurance.md
legal-doc-reviewer notices contract.txt --report-md notices.md
legal-doc-reviewer non-solicitation contract.txt --report-md non-solicitation.md
legal-doc-reviewer audit-rights contract.txt --report-md audit-rights.md
legal-doc-reviewer service-levels contract.txt --report-md service-levels.md
legal-doc-reviewer subcontracting contract.txt --report-md subcontracting.md
legal-doc-reviewer exit-assistance contract.txt --report-md exit-assistance.md
legal-doc-reviewer publicity contract.txt --report-md publicity.md
legal-doc-reviewer general-provisions contract.txt --report-md general-provisions.md
legal-doc-reviewer change-control contract.txt --report-md change-control.md
legal-doc-reviewer compliance contract.txt --report-md compliance.md
legal-doc-reviewer full-review contract.txt --report-md full-review.md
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

## Diffing two versions

`diff <old> <new>` compares two versions of the same contract, clause by
clause: clauses are paired by heading (renumbering still matches) and then
by body similarity for reworded clauses, and each pair is reported as
added, removed, changed, or unchanged. The diff also reports the findings
delta — which risks the new version introduced and which it resolved —
and the risk-score change, so a fix in one clause and a new risk in
another never cancel each other out in the report. `--fail-on` exits 1
when the new version introduces a finding at or above the severity, which
makes it a redline gate for CI. `--json` / `--report-md` / `--report-json`
write machine-readable output; `--rules` applies custom rules to both
versions.

```bash
legal-doc-reviewer diff tests/fixtures/sample_contract.txt examples/sample_contract_v2.txt
```

The redline in `examples/` lowers the late-payment interest from 1.5% to
0.5% per month (the steep-interest finding disappears) but adds an
auto-renewal clause (a new medium finding) — net risk change +0, with one
risk resolved and one introduced. The generated report is
`examples/sample-diff.md`.

## Applying fixes (redline draft)

`fix <file>` rewrites the risky clauses with their suggested safer
wording and writes a revised draft — the original file is never
modified (default output `<name>.fixed.txt` next to the source).
The rewrite is surgical: only the risky phrase in each clause
changes, so untouched clauses come out byte-for-byte identical.
The command then re-reviews the draft and reports the before/after
risk, so a fix that did not clear a finding — or introduced a new
one — shows up instead of being hidden.

```bash
legal-doc-reviewer fix contract.txt --report-md fix-report.md
legal-doc-reviewer fix contract.txt --fail-on high  # CI gate: exit 1 if a high finding survives
```

12 of the 14 built-in rules carry an automatic fix. Two do not,
because a safe rewrite needs a judgment call: broad IP assignment
(which IP is pre-existing vs a deliverable) and non-compete (which
competitors, what period). Those are listed in the report under
"Still needs a human". Custom rules from `--rules` can carry fixes
too (`fix_pattern` + `fix_replacement` in the JSON). The sample
contract fixes cleanly, 3 findings → 0, risk 9 → 0 — see
`examples/sample-fixed-contract.txt` and
`examples/sample-fix-report.md`.

## Obligations and deadlines

`obligations <file>` lists who owes what, by when: each clause is scanned
for an obligating verb (`shall`, `must`, `agrees to`, `will`) together
with a deadline — `within N days`, `by` / `no later than` / `on or before`
a calendar date (month-name or ISO dates, normalised to ISO), `at least
N days before <event>`, or a recurring cadence (monthly / quarterly /
annually). Results are sorted by deadline: absolute dates first, then
relative day counts, then recurring, then undated obligations. Permissions
(`may …`) and prohibitions (`shall not …`, `Neither party shall …`) are
not obligations, and a notice period (`on 90 days' written notice`) is
not a deadline. `--json` / `--report-md` / `--report-json` write
machine-readable output; the generated example is
`examples/sample-obligations.md` (the sample contract: Acme pays within
30 days, Beta provides the services with no deadline stated).

**Calendar export.** `obligations <file> --calendar deadlines.ics`
writes an iCalendar file (RFC 5545, CRLF): obligations with an absolute
date become all-day events on that date; relative (`within 30 days`),
recurring (`every month`) and undated obligations become to-dos with
the deadline as written — no date is ever invented, and no DUE is set
without an anchor. UIDs are stable hashes, so re-exporting the same
contract updates the items instead of duplicating them. The generated
example is `examples/sample-deadlines.ics` (from
`examples/sample-dated-contract.txt`: one event, two to-dos).

## Executive summary

`summarize <file>` prints a one-page plain-language picture of the
contract: the parties, effective date, term, payment terms, liability
cap and governing law, then the risk score and band with the top
findings, and how many obligations the contract creates (and how many
of them have a deadline). `--json` / `--report-md` / `--report-json`
write it out; `--rules` applies custom rules to the risk rollup.

Everything is extracted, never invented: a field the contract does
not state is shown as "Not stated", so a summary of a sparse contract
is honest about its gaps. Dates are parsed from month names and ISO
form; ambiguous numeric dates such as 01/02/2027 are not guessed at.
The generated example is `examples/sample-summary.md` (the sample
contract: Acme Corp and Beta Ltd, pay within 30 days, cap is the fees
paid in the prior twelve months, risk 9 Low, 2 obligations).

```bash
legal-doc-reviewer summarize contract.txt
legal-doc-reviewer summarize contract.txt --json
```

## Defined terms

`defined-terms <file>` checks the contract's vocabulary: which terms
are defined (`"Services" means …`, `hereinafter referred to as
"Acme"`, `Acme Corp ("Acme")`), which capitalised terms are used but
never defined, and which definitions are never used again. Uses are
counted in clause bodies only — headings are capitalised by
convention, the preamble names the parties, and a sentence-initial
capital is ordinary English — so none of those raise false alarms.
Jurisdiction names are proper nouns, not defined terms, so "Delaware"
in a governing-law clause is never flagged as undefined.
`--json` / `--report-md` / `--report-json` write the report; the
generated example is `examples/sample-defined-terms.md` (the sample
contract: nothing defined, "Statement of Work" used but never defined).

```bash
legal-doc-reviewer defined-terms contract.txt
legal-doc-reviewer defined-terms contract.txt --json
```

## Cross-references

`xrefs <file>` checks the contract's internal pointers: section,
clause and paragraph references resolve against the numbered clause
headings (so "Section 3" resolves when a heading numbered 3 exists,
and "Clause 4.1" dangles when no 4.1 exists), article references
understand Roman numerals ("Article IV" and "Article 4" are the same
target), and plural lists ("Sections 1, 2 and 9") expand to individual
references. A reference to a section that does not exist is flagged
as dangling, with the citing clause and the sentence it appears in —
usually a leftover from a template or a renumbering that missed a
spot. Exhibits, schedules, annexes and appendices live outside the
contract body, so references to them are listed for a human to verify
the attachment, never flagged as dangling; an exhibit that has a
heading in the document but is never referenced is flagged as
unreferenced. `--json` / `--report-md` / `--report-json` write the
report; the generated example is `examples/sample-xrefs.md` (the
fixture contract: "Section 9" and "Clause 4.1" dangle, "Exhibit B"
is attached but never referenced).

```bash
legal-doc-reviewer xrefs contract.txt
legal-doc-reviewer xrefs contract.txt --json
```

## Internal conflicts

`conflicts <file>` checks whether the contract contradicts itself:
one clause says termination needs 30 days' notice and another says
90; the liability cap is $10,000 in one clause and $50,000 in
another; the governing law is Delaware in one place and California
in another. It extracts the comparable value each clause states for
five concepts — termination notice, renewal notice, liability cap,
governing law, payment terms — and flags a concept when two clauses
state different values for it. The same value restated is consistent,
not a conflict. Termination and renewal notice are different
concepts, and a "per claim" cap is a different cap from an
"aggregate" cap, so none of those raise false alarms. `--json` /
`--report-md` / `--report-json` write the report; the generated
example is `examples/sample-conflicts.md` (the fixture contract:
4 conflicts — notice 30 vs 90 days, caps $25,000 vs $100,000,
Delaware vs California, net 30 vs 14 days).

```bash
legal-doc-reviewer conflicts contract.txt
legal-doc-reviewer conflicts contract.txt --json
```

## Missing clauses

`missing-clauses <file>` checks what the contract does *not* say.
For its detected type (or `--contract-type` when you know better),
it lists the clauses that type normally carries — confidentiality,
term, return of materials and exclusions for an NDA; scope, payment,
liability cap, termination, governing law and IP for a master
services agreement — and reports which are present (with the clause
that covers each) and which are missing (with one line on why each
matters). A missing clause is an open issue in the full review: a
contract that never states its governing law is not ready to sign.
When the type is unknown the check says so instead of guessing which
clauses to expect. `--json` / `--report-md` / `--report-json` write
the report; the generated example is
`examples/sample-missing-clauses.md` (the sample contract: 4 present,
2 missing — governing law and intellectual property).

```bash
legal-doc-reviewer missing-clauses contract.txt
legal-doc-reviewer missing-clauses contract.txt --json
```

## Signatures

`signatures <file>` checks the execution section — the part after
"IN WITNESS WHEREOF", or the signature blocks at the end of the
document when there is no witness line — and reports which parties
have a signed block and which do not. A block counts as signed when
its signature line carries a name (`By: /s/ Alice Chen`,
`Signature: Alice Chen`); a block whose signature line is blank
(`By: ______`) is unsigned even when the Name: line is filled in —
a name is not a signature. A contract with no signature block at
all is an unsigned draft, the normal state of a document under
review, so the check reports that it found no blocks instead of
flagging every party as missing. Once at least one block exists the
document is in execution, and every party without a signed block is
an open issue in the full review. A block that matches no party in
the contract is reported as unmatched, not flagged — the check
cannot know whether that signer was authorised. `--json` /
`--report-md` / `--report-json` write the report; the generated
example is `examples/sample-signatures.md` (the partial fixture:
Acme signed, Beta's block left blank).

```bash
legal-doc-reviewer signatures contract.txt
legal-doc-reviewer signatures contract.txt --json
```

## Renewal

`renewal <file>` checks the renewal terms — whether the contract
renews automatically or only by fresh agreement, how long the
initial term and each renewal term are, and how many days' notice
the opt-out window gives. Three things are flagged as open issues
in the full review: an auto-renewal with less than 30 days to opt
out (easy to miss — 30 days is the floor a reviewer should ask
for), an auto-renewal that never says how to stop it, and a
renewal term longer than the initial term (the commitment grows on
every renewal). An auto-renewal with no stated renewal length is
flagged too. Number words are understood ("ninety (90) days",
"one (1) year"), and durations are reported as written with the
clause they came from. A contract with no renewal clause reports
that instead of guessing, and a bare mention of renewal in an
unrelated clause ("fees due on renewal survive termination") does
not count as a renewal clause. `--json` / `--report-md` /
`--report-json` write the report; the generated example is
`examples/sample-renewal.md` (auto-renewal, 12-month initial term,
successive one-year terms, only 10 days to opt out).

```bash
legal-doc-reviewer renewal contract.txt
legal-doc-reviewer renewal contract.txt --json
```

## Assignment

`assignment <file>` checks the assignment terms — whether either
party may assign the agreement freely, assignment needs the other
party's consent, or assignment is prohibited outright. Four things
are flagged as open issues in the full review: only one party may
assign freely while the other may not (one-sided); consent is
required but nothing says it must not be unreasonably withheld, so
consent can be refused for any reason; assignment is prohibited
with no carve-out for an affiliate or a successor in a sale; and a
change of control counts as an assignment needing consent, so
acquiring either party trips the clause. An assignment of
intellectual property (\"Contractor hereby assigns all right, title
and interest in the Work Product\") is about owning the deliverable,
not the contract, and never counts as an assignment clause — nor
does assigning tasks to a subcontractor. A contract with no
assignment clause reports that instead of guessing. `--json` /
`--report-md` / `--report-json` write the report; the generated
example is `examples/sample-assignment.md` (consent required, no
reasonableness qualifier).

```bash
legal-doc-reviewer assignment contract.txt
legal-doc-reviewer assignment contract.txt --json
```

## Full review

`full-review <file>` runs every check in one pass — risk rules,
executive summary, obligations, defined terms, cross-references,
internal conflicts, missing clauses, signatures, renewal, assignment,
exit assistance, publicity, general provisions, change control, compliance and personal data — and prints a single report
with a sign-off verdict: "Ready to sign" only when there are no
high-severity findings, no dangling references, no undefined terms,
no internal conflicts, no missing clauses, no party left unsigned
once signing has started, no renewal trap, no assignment trap, no exit assistance trap, no
publicity trap, no general provisions trap, no change control trap, no compliance trap and no personal data left in the text; a high
finding means "Do not sign yet", anything else open means "Review
before signing". The before-signing checklist lists every open issue,
worst first, and each section says explicitly when it found nothing,
so silence never looks like a check that did not run. `--json` /
`--report-md` / `--report-json` / `--report-html` write the report;
`--rules` applies custom rules to the risk rollup; `--fail-on` exits
1 when a finding at or above the level exists. The generated examples
are `examples/sample-full-review.md` and
`examples/sample-full-review.html` (the sample contract: verdict
"Review before signing", 5 open issues).

```bash
legal-doc-reviewer full-review contract.txt
legal-doc-reviewer full-review contract.txt --report-html full-review.html --fail-on high
```

## Config file

A team reviews contracts the same way every time, so the flags you
always pass can live in a config file instead: `.legal-doc-reviewer.toml`
in the working directory, or the `[tool.legal-doc-reviewer]` table of
`pyproject.toml`. It sets defaults for `rules`, `fail_on`,
`min_severity` and `contract_type`, used by `review`, `review-dir`,
`summarize` and `full-review`. An explicit `--config PATH` beats
discovery, and a flag on the command line beats the config file.
Unknown keys and invalid values fail loudly instead of silently
changing what a review checks. See `examples/example-config.toml`.

```toml
fail_on = "high"
contract_type = "msa"
```

## Redaction (personal data)

`redact <file>` writes a redacted plain-text copy (default
`<name>.redacted.txt`) with personal data replaced by placeholders —
`[REDACTED EMAIL]`, `[REDACTED PHONE]`, `[REDACTED SSN]`,
`[REDACTED CARD]`, `[REDACTED IBAN]` — and prints a per-kind summary.
`--json` prints the findings as JSON; `--report-md` writes a Markdown
redaction report whose values are masked (first + last character only),
so the report itself is safe to share.

Detected: email addresses, 10-digit phone numbers, SSNs (invalid SSA
groups rejected), credit-card numbers (Luhn-checked, so a random
16-digit invoice number is not flagged), and IBANs (mod-97 checked).
A date is never reported as a phone number, and a card number is never
double-reported as a phone number. The redacted copy is always plain
text, even for PDF/DOCX input. Always eyeball the redacted copy before
sharing it — detection is pattern-based, not a legal determination.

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
- **Executive summary** — one-page plain-language summary (parties,
  effective date, term, payment terms, liability cap, governing law)
  plus risk rollup and obligation counts; unstated fields are shown
  as "Not stated", never guessed.
- **Defined-terms check** — finds definitions (`"Services" means …`,
  `hereinafter referred to as "Acme"`, `Acme Corp ("Acme")`), then
  flags capitalised terms used but never defined ("Statement of Work"
  in the sample contract) and definitions never used again. Headings,
  the preamble and sentence-initial capitals are not counted as uses,
  so party names and ordinary English do not raise false alarms — and
  neither do jurisdiction names ("Delaware", "California", "New
  York"), which are proper nouns, not terms the contract should have
  defined.
- **Cross-reference check** — section/clause/paragraph references
  resolve against the numbered headings, article references
  understand Roman numerals, and plural lists expand to individual
  references; dangling references are flagged with the citing clause
  and sentence. Exhibit/schedule references are listed as external
  (verify the attachment) rather than dangling, and an exhibit with a
  heading but no reference is flagged as unreferenced.
- **Internal conflicts** — the comparable value each clause states
  for termination notice, renewal notice, liability cap, governing
  law and payment terms, with a conflict flagged when two clauses
  state different values for the same concept. Number words
  ("thirty (30) days"), money scales ("$1.5 million") and place
  names ("the State of Delaware") are normalised for comparison, and
  every value is reported as written with its clause and sentence.
  Guards: termination vs renewal notice are different concepts, caps
  are only compared within the same qualifier (per-claim vs
  aggregate), and a restated value is consistent, never flagged.
  Conflicts block "Ready to sign" in the full review.
- **Missing clauses** — for the contract's type, which expected
  clauses are present (with the covering clause named) and which are
  missing (with one line on why each matters): an NDA is checked for
  confidentiality, term, return of materials and exclusions; an MSA
  for scope, payment, liability cap, termination, governing law and
  IP. A missing clause is an open issue in the full review and
  blocks "Ready to sign". When the type is unknown the check says
  so instead of guessing. A "Term" clause about duration never
  counts as a termination clause.
- **Execution / signatures** — the part after "IN WITNESS WHEREOF"
  (or the signature blocks at the end, when there is no witness
  line): which parties have a signed block, which left it blank
  ("By: ______" is unsigned even with a Name: line filled in), and
  which have no block at all. A contract with no blocks is an
  unsigned draft, not a defect — the check says so instead of
  flagging every party. Once one party has signed, every party
  without a signed block is an open issue in the full review.
  Signer names and titles are not defined terms: the defined-terms
  check cuts the text at the start of the execution section, so
  "Alice Chen" and "Chief Executive Officer" are never reported as
  undefined terms.
- **Renewal / auto-renewal** — whether the contract renews
  automatically or only by fresh agreement, the initial term and
  each renewal term as written, and the opt-out notice window in
  days. Flagged as open issues: a window under 30 days, an
  auto-renewal with no stated way to stop it, a renewal term
  longer than the initial term, and an auto-renewal with no stated
  renewal length. Number words and hyphenated durations ("one-year")
  are understood; a bare mention of renewal in an unrelated clause
  does not count as a renewal clause, and a contract with no renewal
  clause says so instead of guessing.
- **Assignment / change of control** — whether the agreement may be
  assigned freely, only with the other party's consent, or not at
  all; who may assign freely (either party or one side only);
  whether consent must not be unreasonably withheld; affiliate and
  successor carve-outs; and a change of control that counts as an
  assignment needing consent. Flagged as open issues: one-sided
  free assignment, consent with no reasonableness qualifier, a
  prohibition with no carve-out, and a change-of-control consent
  trip. Guards: assigning intellectual property or delegating tasks
  to a subcontractor is not assigning the contract, and a contract
  with no assignment clause says so instead of guessing.
- **Force majeure** — which events count (natural disaster, pandemic,
  war, government action, other), whether the affected party must
  give notice and within how many days, whether either party may
  terminate if the event drags on and after how long, and whether
  the affected party must mitigate and resume performing. Flagged
  as open issues: a definition covering fewer than two event
  categories, no notice requirement, no termination right, and no
  mitigation duty. Guards: a passing mention of force majeure in
  an unrelated clause does not count as a force majeure clause, and
  a contract with no force majeure clause says so instead of
  guessing.
- **Confidentiality** — whether the duty is mutual or one-way,
  how long the obligations survive after termination or
  disclosure, which carve-outs the clause carries (public domain,
  independently developed, legally required disclosure, prior
  knowledge), and whether the material must be returned or
  destroyed when the contract ends. Flagged as open issues: no
  carve-outs at all, obligations that end at termination with no
  survival period, and no return-or-destroy duty. Guards: a
  passing mention of confidentiality in an unrelated clause does
  not count as a confidentiality clause, and a contract with no
  confidentiality clause says so instead of guessing.
- **Payment terms** — the due period in days, the late-payment
  interest rate as written, whether the clause says how the fees
  are invoiced, whether payment waits on acceptance and whether a
  deemed-acceptance deadline stops the customer stalling it, and
  the currency. Flagged as open issues: a term over 60 days, no
  invoicing terms, and acceptance-gated payment with no
  deemed-acceptance deadline. Late interest is reported, not
  assumed — a contract that says nothing about it is not flagged
  for it. Guards: a passing mention of payment in an unrelated
  clause does not count as a payment clause, and a contract with
  no payment clause says so instead of guessing.
- **Termination** — who may terminate for convenience (either
  party or one side only) and on how much notice, whether the
  contract may be terminated for breach, how long the breaching
  party gets to cure it, and whether a breach ends the contract
  immediately. Flagged as open issues: one-sided termination for
  convenience, a cure period under 30 days, and immediate
  termination with no chance to cure. Guards: a breach
  termination "on 30 days' written notice" counts those 30 days
  as the cure window, a passing mention of termination in an
  unrelated clause does not count as a termination clause, and a
  contract with no termination clause says so instead of guessing.
- **Liability cap** — whether liability is capped at all, the cap
  in months of fees as written, whether indirect and
  consequential damages are waived, and whether the cap binds one
  side or both. Flagged as open issues: unlimited liability, a
  cap of one month's fees or less, and a one-sided cap. Guards: a
  cap stated as a fixed sum or a multiple of fees with no period
  is reported as written rather than converted to months, a
  passing mention of liability in an unrelated clause does not
  count as a liability clause, and a contract with no liability
  clause says so instead of guessing.
- **Governing law and disputes** — the governing law as written,
  the mechanism (arbitration, mediation, litigation or unstated),
  the arbitration seat and the rules named (ICC, AAA, JAMS, LCIA,
  SIAC, UNCITRAL), and whether the right to a jury trial is
  waived. Flagged as open issues: arbitration with no seat,
  arbitration with no rules, a jury waiver, and a disputes clause
  with no governing law. Guards: a passing mention of a dispute
  in an unrelated clause does not count as a disputes clause, and
  a contract with no disputes clause says so instead of guessing.
- **Intellectual property** — who owns the work product (the
  client, the provider, jointly, or unstated), the licence
  granted to the client (exclusive, non-exclusive, or none —
  and whether it is perpetual, sublicensable, and allows
  modification), and whether the provider's pre-existing
  intellectual property is carved out of any assignment.
  Flagged as open issues: ownership never stated, the provider
  keeping the deliverables the client paid to have built, the
  provider keeping ownership and granting no licence at all, a
  licence with no right to modify or adapt, a licence that ends
  when the agreement ends, and an assignment to the client with
  no carve-out for the provider's pre-existing tools, libraries
  and know-how. Guards: a passing mention of intellectual
  property in an unrelated clause does not count as an IP clause;
  licence questions only matter when the provider keeps the
  work — a client who owns the deliverables needs no permission
  to use them; and a contract with no IP clause says so instead
  of guessing.
- **Indemnity** — who indemnifies whom (each party, one side
  only, or never stated), what the indemnity covers (third-party
  claims, infringement of intellectual property, breach of the
  agreement, negligence or wilful misconduct), whether it is
  capped at the liability cap, at a fixed sum, explicitly
  uncapped, or unstated, and whether it carries a duty to
  defend, a duty to give notice of a claim, and a duty to
  cooperate in the defence. Flagged as open issues: a one-sided
  indemnity, an uncapped indemnity, no duty to defend,
  third-party cover with no IP cover, no notice or cooperation,
  and a direction that never says which side indemnifies.
  Guards: a passing mention of indemnity in an unrelated clause
  does not count as an indemnity clause; IP cover only matters
  when third-party claims are in scope; an unstated cap is
  reported, not flagged; and a contract with no indemnity clause
  says so instead of guessing.
- **Warranty** — who warrants (each party, one side only, or
  nobody), what is expressly promised (professional services,
  conformance to the specifications, non-infringement,
  compliance with applicable law, freedom from malware,
  authority to enter into the agreement), the warranty period
  as written, the disclaimer (all warranties, only the implied
  ones, or none), the remedy for breach and whether it is the
  sole remedy, and the claim notice window after discovery.
  Flagged as open issues: everything disclaimed as is, no
  express warranty at all, a period under 90 days, a promise
  with no remedy, an exclusive repair-or-replace remedy with
  no refund, and a claim window under 15 days. Guards: a
  passing mention of warranty in an unrelated clause (or
  "breach of warranty" inside an indemnity) does not count as
  a warranty clause; disclaiming the implied warranties beside
  express ones is normal and not flagged; an unstated period
  is reported, not guessed; and a contract with no warranty
  clause says so instead of guessing.
- **Data protection** — the parties' roles (joint
  controllers, client as controller and provider as
  processor, or unstated), whether processing is limited to
  the controller's documented instructions, the security
  measures named (encryption, access controls,
  pseudonymisation, backups, regular testing), the
  sub-processor terms (prior written consent, notice with a
  right to object, unrestricted, or unstated), the breach
  notice duty and its window in hours, help with data-subject
  requests, return or deletion at the end, transfers abroad
  and their safeguards, and any audit right. Flagged as open
  issues: a processor with no instructions limit, no security
  measures named, unrestricted sub-processors, no breach
  notice, a breach window over 72 hours, no return or
  deletion, transfers with no safeguards named, and no
  data-subject assistance. Guards: a passing mention of data
  protection in an unrelated clause (or a link to a privacy
  policy) does not count as a data protection clause; joint
  controllers need no instructions limit; "without undue
  delay" with no number is a duty with no stated window, not
  a slow one; and a contract with no data protection clause
  says so instead of guessing.
- **Notices** — whether notices must be in writing, the
  delivery methods permitted (personal delivery, courier,
  registered mail, post, email, fax, portal), whether notice
  addresses are stated, the deemed-receipt rule, whether
  email receipt is pinned down by a confirmation requirement,
  and how a party updates its address. Flagged as open
  issues: oral notices allowed, no writing requirement, no
  delivery methods, no notice addresses, no deemed-receipt
  rule, a notice deemed received when sent whether or not it
  arrives, email permitted with no confirmation, email
  expressly ruled invalid, no address-change mechanism, and
  fax as the only method. Guards: a termination clause that
  merely sets a notice period is not a notices clause, and
  negations are read as negations ("notice by email shall not
  be valid" does not list email as a method); a contract with
  no notices clause says so instead of guessing.
- **Non-solicitation** — who the restriction binds (mutual,
  one-way, or unclear), who is off limits (employees,
  contractors, customers, suppliers), the duration as written
  and in months, whether it bars hiring itself or only
  soliciting, whether indirect solicitation is covered, and
  the carve-outs preserved (general advertising, search
  firms, unsolicited applications, former employees, prior
  consent). Flagged as open issues: one-sided, direction
  unclear, no duration stated, a duration over 24 months,
  people covered with no general-advertising carve-out, a
  hiring ban with no unsolicited route, and every employee
  covered with no involvement limit. Guards: soliciting
  feedback or bids is not this clause, a bare non-compete
  is not either, a search-firm restriction is not a
  carve-out, and a contract with no non-solicitation clause
  says so instead of guessing.
- **Audit rights** — what the audit may reach (books and
  records, systems, premises, personnel, subcontractors),
  the notice period as written, how often audits may run,
  whether access is confined to business hours, whether
  the auditor is bound by confidentiality, whether an
  independent auditor is required, who bears the cost and
  the underpayment threshold that shifts it, and how far
  back the audit may reach. Flagged as open issues: no
  notice period stated (a promise of "reasonable notice"
  is a duty with no period, not a number), notice under
  five days, no frequency limit ("at any time" makes it
  explicit), no confidentiality, the audited party bearing
  the cost of every audit, an underpayment threshold over
  ten percent, no lookback limit, a lookback over three
  years, and premises or systems access with no
  business-hours limit. Guards: audited financial
  statements a party prepares about itself are not this
  clause, auditing the processing of personal data belongs
  to the data protection check, and a contract with no
  audit clause says so instead of guessing.
- **Service levels** — the availability commitment as
  written, whether it is a commitment or only a target,
  the measurement period, the service credits a failure
  earns and the cap on them, whether credits are the
  sole remedy, the claim window before a credit is
  forfeited, the downtime excluded from measurement,
  the chronic-failure termination right, and whether
  the provider must report achieved availability.
  Flagged as open issues: no availability percentage,
  a commitment under 99%, target-only wording, no
  measurement period, no service credits, a credit cap
  of ten percent or less, credits as the sole and
  exclusive remedy, a claim window under thirty days,
  no chronic-failure exit, and no reporting. Guards:
  goods or staff being "available" is not an SLA, a
  service-credit percentage is never read as the
  availability commitment, and a contract with no
  service level clause says so instead of guessing.
- **Subcontracting** — whether subcontracting is
  prohibited, needs the customer's prior consent, needs
  only notice, or is unrestricted, the notice period
  before an appointment, whether subcontractors are
  limited to an approved list, the customer's objection
  right, flow-down of obligations no less protective
  than the provider's own, whether the provider remains
  liable for its subcontractors, and any blanket
  affiliate carve-out. Flagged as open issues:
  unrestricted subcontracting without consent,
  permission never stated, a notice period under thirty
  days, no flow-down, liability not retained or
  expressly disclaimed, no objection right, no approved
  list, and affiliates usable without consent or
  notice. Guards: assigning tasks to subcontractors is
  delegation, not this clause, engaging a sub-processor
  for personal data belongs to the data protection
  check, an outright prohibition carries no safeguard
  issues, and a contract with no subcontracting clause
  says so instead of guessing.
- **Exit assistance** — whether the provider commits to
  helping the customer migrate away on expiry or
  termination, how long that help lasts, what it costs,
  whether customer data is returned or exported in a
  usable format, whether deletion of remaining copies
  is certified, cooperation with a successor provider,
  whether data may be withheld pending payment, whether
  assistance can be ended at the provider's discretion,
  and knowledge transfer or documentation handover.
  Flagged as open issues: no exit assistance offered, an
  assistance period under ninety days, premium or
  then-current fees, fees never stated, no data return
  in a usable format, deletion not certified, no
  cooperation with a successor, data withheld pending
  payment, assistance terminable at the provider's
  discretion or only while fees are paid, and no
  knowledge transfer. Guards: a mere mention of
  termination is not an exit clause — exit, transition,
  migration or handover wording must tie to expiry or
  termination, or a heading must name it — and a
  contract with no exit clause says so instead of
  guessing; silence is reported, not flagged.
- **Publicity** — whether use of the other party's
  name, logo or trademarks in publicity needs prior
  consent, which channels are covered (marketing
  materials, press releases, customer lists, case
  studies), approval of the actual materials,
  withdrawal of consent, the removal duty and its
  period, endorsement or testimonials, one-sided use,
  and disclosure of the deal itself. Flagged as open
  issues: use without consent, consent requirement
  unstated, no prior approval of materials, deemed
  consent, deemed approval, no revocation right, no
  removal duty, removal over thirty days, use
  surviving termination, implied endorsement,
  one-sided publicity, and disclosure of the existence
  or terms. Guards: a name on an invoice, "publicly
  available information", and a logo licence solely to
  provide the services are not a publicity clause,
  negations read as negations, an outright prohibition
  carries no safeguard issues, and a contract with no
  publicity clause says so instead of guessing;
  silence is reported, not flagged.
- **General provisions** — the boilerplate that decides
  what the signed document is: entire agreement,
  severability, no-waiver protection, amendment only in
  signed writing, counterparts and electronic
  signatures, third-party beneficiaries, headings,
  construction, cumulative remedies, and which document
  wins a conflict. Flagged as open issues: no entire
  agreement, no severability, a court rewriting an
  invalid provision, no waiver protection, no
  signed-writing requirement, oral amendment, unilateral
  amendment by posting terms, third-party beneficiaries
  granted or unstated, no counterparts, electronic
  signatures rejected, headings part of the agreement,
  construction against one party, exclusive remedies,
  the provider's standard terms prevailing over the
  signed agreement, and no order of precedence. Guards:
  severance pay, a jury waiver, a waiver of subrogation
  and a sole remedy for one breach are not general
  provisions, negations read as negations, and a
  contract with no general provisions says so instead of
  guessing; silence is reported, not flagged.
- **Change control** — `change-control <file>` reports whether
  changes to the scope must be requested in writing, whether the
  provider must assess the impact and state the effect on the fees
  and on the timetable, whether work waits for a signed change
  order, whether the customer may reject a proposed change,
  whether there is an emergency route, and the response period as
  written. Flagged as open issues: no written request, no impact
  assessment, no fee or timetable impact stated, no approval
  before work starts, proceeding before a change order is signed,
  deemed approval from silence, oral changes, a unilateral scope
  change, no rejection right, a fee for assessing a change
  request, no response period, a response period over 15 days,
  and no emergency route. Guards: a change of control, a change
  in law and a written-amendment requirement are not change
  control, negations read as negations, an urgent emergency
  change is not proceeding without approval, and a contract with
  no change control clause says so instead of guessing; silence
  is reported, not flagged.
- **Compliance** — `compliance <file>` reports whether each party
  must comply with applicable laws, whether there are anti-bribery,
  sanctions/export-controls and modern-slavery undertakings,
  whether environmental compliance is stated, whether the duty
  flows down to subcontractors and personnel, whether suspected
  breaches must be reported (and the reporting period as written),
  whether there is a right to terminate or suspend for a breach,
  and whether training, records or audit cooperation is stated.
  Flagged as open issues: no compliance-with-laws duty, no
  anti-bribery undertaking, no sanctions undertaking, no
  modern-slavery undertaking, no flow-down, no duty to report
  breaches, no termination or suspension right for a breach, a
  one-sided duty, a party disclaiming responsibility for legal
  compliance, and compliance limited to the laws in effect at
  signing. Guards: a governing-law clause alone is not compliance,
  GDPR or data-protection compliance alone belongs to the data
  protection check, "comply with instructions" does not count,
  negations read as negations ("shall not offer bribes" is a
  safeguard), and a contract with no compliance clause says so
  instead of guessing; silence is reported, not flagged.
- **Full review** — one report that runs every check over the same
  text (risk, summary, obligations, defined terms, cross-references,
  internal conflicts, missing clauses, signatures, renewal, assignment,
  force majeure, confidentiality, payment, termination, liability, disputes, intellectual property, indemnity, warranty, data protection, insurance, notices, non-solicitation, audit rights, service levels, subcontracting, exit assistance, publicity, general provisions, change control, compliance, personal data) and ends with a verdict: "Ready to sign" only when
  there are no high-severity findings, no dangling references, no
  undefined terms, no internal conflicts, no missing clauses, no
  party left unsigned once signing has started, no renewal trap, no
  assignment trap, no force majeure trap, no confidentiality trap, no payment trap, no termination trap, no liability trap, no disputes trap, no IP trap, no indemnity trap, no warranty trap, no data protection trap, no insurance trap, no notices trap, no non-solicitation trap, no audit rights trap, no service level trap, no subcontracting trap, no exit assistance trap, no publicity trap, no general provisions trap, no change control trap, no compliance trap and no personal data left in
  the text; a high
  finding means "Do not sign yet", anything else open means "Review
  before signing". The before-signing checklist lists every open
  issue, worst first; each section says explicitly when it found
  nothing, so silence never looks like a check that did not run. A
  clauses-by-category table shows where the risk is concentrated
  (the sample contract: both medium findings sit in termination). The
  generated example is `examples/sample-full-review.md` (the sample
  contract: verdict "Review before signing", 5 open issues).
- **Contract-type detection** — the summary and the full review name
  the kind of contract up front (NDA, Master Services Agreement,
  Services Agreement, Employment, Lease, SaaS Subscription). The
  title is decisive when it names the type; otherwise body signals
  are scored and a type wins only above a threshold, so a sparse or
  unfamiliar document is reported as "Unknown" instead of guessed.
  `--contract-type` on `summarize` and `full-review` states the type
  explicitly when the user knows better than the heuristic.
