# Full Review: sample_contract.txt

Source: `tests/fixtures/sample_contract.txt`

**Verdict: Review before signing** — 5 open issue(s)

Risk score: **9 (Low)** across 5 clauses

## At a glance

- **Parties:** Acme Corp, Beta Ltd
- **Contract type:** Master Services Agreement (high confidence)
- **Effective date:** Not stated
- **Term:** Not stated
- **Payment terms:** Acme shall pay all undisputed invoices within 30 days of receipt.
- **Liability cap:** Each party's total liability shall not exceed the fees paid in the twelve months before the claim.
- **Governing law:** Not stated

## Before signing

- [ ] [medium] Steep late-payment interest (1%+/month) (clause 3: 2. Payment)
- [ ] [medium] Termination for convenience (clause 5: 4. Termination)
- [ ] [undefined] "Statement of Work" is used 1 time(s) but never defined
- [ ] [missing] Governing law clause is missing — Without it a dispute leaves the parties arguing about which state's law even applies.
- [ ] [missing] Intellectual property clause is missing — Without it nobody owns the work product — or both sides think they do.

## Risk findings

- **Findings:** 0 high, 2 medium, 1 low

- **[medium] Steep late-payment interest (1%+/month)** (clause 3: 2. Payment)
  - Excerpt: "interest at 1.5% per month"
  - Why it matters: Late-payment interest of 1% per month is 12% a year or more — expensive for a short delay, and it compounds the cost of any genuine invoice dispute.
  - Suggested rewrite: Negotiate the rate down (for example 0.5% per month) and make clear it only applies to undisputed amounts.
- **[medium] Termination for convenience** (clause 5: 4. Termination)
  - Excerpt: "Termination Either party may terminate this agreement for convenience"
  - Why it matters: Either side can walk away without a breach — the work, investment or pipeline built around the contract can be ended at will.
  - Suggested rewrite: Limit termination for convenience to after an initial term, require longer notice, or add a wind-down / payment for work already done.
- **[low] All fees become immediately due on termination** (clause 5: 4. Termination)
  - Excerpt: "all unpaid fees become immediately due"
  - Why it matters: Ending the contract accelerates every unpaid fee at once, even for work not yet delivered.
  - Suggested rewrite: Limit acceleration to fees for work already delivered and accepted.

## Clauses by category

| Category | Clauses | Findings |
| -------- | ------- | -------- |
| general | 2 | 0 |
| payment | 1 | 1 |
| liability | 1 | 0 |
| termination | 1 | 2 |

## Obligations

Obligations: **2**

| Due | Actor | Clause | Obligation |
| --- | ----- | ------ | ---------- |
| within 30 days | Acme | 3: 2. Payment | Acme shall pay all undisputed invoices within 30 days of receipt. |
| no deadline | Beta | 2: 1. Services | Beta shall provide the consulting services described in each Statement of Work. |

## Defined terms

### Used but never defined

- **"Statement of Work"** — used 1 time(s), first in clause 2: 1. Services

## Cross-references

No cross-references found.

## Internal conflicts

Checked: Termination notice period (1 value(s)), Payment terms (1 value(s)).

No internal conflicts found.

## Missing clauses

Expected clauses: **6** (4 present, 2 missing)

- **Scope of services** — clause 2: 1. Services
- **Payment terms** — clause 3: 2. Payment
- **Liability cap** — clause 4: 3. Limitation of Liability
- **Termination** — clause 5: 4. Termination

- **Governing law** — Without it a dispute leaves the parties arguing about which state's law even applies.
- **Intellectual property** — Without it nobody owns the work product — or both sides think they do.

## Signatures

No signature blocks found — the contract appears unsigned. That is the normal state of a draft under review, so no party is reported as missing a signature.

## Renewal

Renewal: **No renewal**

No renewal clause found — the contract does not renew.

## Assignment

Assignment: **No assignment clause**

No assignment clause found — the contract leaves assignment to the background law.

## Force majeure

Force majeure: **No force majeure clause**

No force majeure clause found — the contract leaves force majeure to the background law.

## Confidentiality

Confidentiality: **No confidentiality clause**

No confidentiality clause found — the contract leaves confidentiality to a separate NDA.

## Payment terms

Payment terms: **Payment clause present**

- **Payment term:** 30 days
- **Late-payment interest:** 1.5%
- **Invoicing terms:** Yes
- **Acceptance-gated:** No
- **Currency:** Not stated

No payment issues — nothing here traps the reader.

## Termination

Termination: **Termination clause present**

- **Termination for convenience:** Either party
- **Convenience notice period:** 90 days
- **Termination for cause:** No
- **Cure period:** Not stated
- **Immediate termination:** No

No termination issues — nothing here traps the reader.

## Liability

Liability: **Liability capped**

- **Cap:** 12 months of fees
- **Cap basis:** fees paid in the twelve months
- **Consequential damages waived:** Yes
- **One-sided cap:** No

No liability issues — nothing here traps the reader.

## Governing law and disputes

Disputes: **No disputes clause**

No disputes clause found — the contract leaves disputes to the background law.

## Intellectual property

Intellectual property: **No IP clause**

No intellectual property clause found — the contract leaves IP to the background law.

## Indemnity

Indemnity: **No indemnity clause**

No indemnity clause found — the contract leaves indemnity to the background law.

## Warranty

Warranty: **No warranty clause**

No warranty clause found — the contract leaves warranties to the background law.

## Data protection

Data protection: **No data protection clause**

No data protection clause found — the contract does not deal with personal data.

## Insurance

Insurance: **No insurance clause**

No insurance clause found — the contract does not require any party to carry insurance.

## Notices

Notices: **No notices clause**

No notices clause found — the contract does not say how notices under it must be given.

## Non-solicitation

Non-solicitation: **No non-solicitation clause**

No non-solicitation clause found — the contract does not restrict either party from soliciting the other party's people or customers.

## Audit rights

Audit rights: **No audit clause**

No audit clause found — the contract grants neither party a right to audit the other's books or records.

## Service levels

Service levels: **No service level clause**

No service level clause found — the contract promises no availability and no service level.

## Subcontracting

Subcontracting: **No subcontracting clause**

No subcontracting clause found — the contract never says who else may do the work.

## Exit assistance

Exit assistance: **No exit assistance clause**

No exit assistance clause found — the contract never says what help the customer gets leaving.

## Publicity

Publicity: **No publicity clause**

No publicity clause found — the contract never says whether either party may use the other's name or logo in marketing.

## General Provisions

General provisions: **No general provisions**

No general provisions found — the contract carries no entire-agreement, severability, waiver, amendment or counterparts wording.

## Change Control

Change control: **No change control**

No change control clause found — the contract carries no change request, change order or change control wording.

## Compliance

Compliance: **No compliance**

No compliance clause found — the contract carries no compliance-with-laws, anti-bribery, sanctions or modern-slavery wording.

## Personal data

No personal data found in the contract text.

This is a pattern-based review aid, not legal advice. Have a lawyer read the contract before signing.
