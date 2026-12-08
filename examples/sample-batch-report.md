# Batch contract review: fixtures

Source folder: `tests/fixtures`
Contracts reviewed: **3** — skipped: **0** — findings: **9**

| Severity | Findings |
| -------- | -------: |
| medium | 6 |
| low | 3 |

## File: sample_contract.docx

Source: `tests/fixtures/sample_contract.docx`
Clauses reviewed: **5** — findings: **3** — risk: **9 (Low)**

## Clauses by category

| Category | Clauses |
| -------- | ------: |
| liability | 1 |
| termination | 1 |
| payment | 1 |
| general | 2 |

## Summary

| Severity | Findings |
| -------- | -------: |
| medium | 2 |
| low | 1 |

## Medium severity

### Steep late-payment interest (1%+/month) (clause 3: 2. Payment)

- **Rule:** `steep-late-interest` (payment)
- **Matched:** 'interest at 1.5% per month'
- **Why it matters:** Late-payment interest of 1% per month is 12% a year or more — expensive for a short delay, and it compounds the cost of any genuine invoice dispute.
- **Suggested rewrite:** Negotiate the rate down (for example 0.5% per month) and make clear it only applies to undisputed amounts.

### Termination for convenience (clause 5: 4. Termination)

- **Rule:** `termination-for-convenience` (termination)
- **Matched:** 'Termination Either party may terminate this agreement for convenience'
- **Why it matters:** Either side can walk away without a breach — the work, investment or pipeline built around the contract can be ended at will.
- **Suggested rewrite:** Limit termination for convenience to after an initial term, require longer notice, or add a wind-down / payment for work already done.

## Low severity

### All fees become immediately due on termination (clause 5: 4. Termination)

- **Rule:** `immediate-payment-on-termination` (termination)
- **Matched:** 'all unpaid fees become immediately due'
- **Why it matters:** Ending the contract accelerates every unpaid fee at once, even for work not yet delivered.
- **Suggested rewrite:** Limit acceleration to fees for work already delivered and accepted.

> This is a pattern-based review aid, not legal advice. Have a lawyer read the contract before signing.

## File: sample_contract.pdf

Source: `tests/fixtures/sample_contract.pdf`
Clauses reviewed: **5** — findings: **3** — risk: **9 (Low)**

## Clauses by category

| Category | Clauses |
| -------- | ------: |
| liability | 1 |
| termination | 1 |
| payment | 1 |
| general | 2 |

## Summary

| Severity | Findings |
| -------- | -------: |
| medium | 2 |
| low | 1 |

## Medium severity

### Steep late-payment interest (1%+/month) (clause 3: 2. Payment)

- **Rule:** `steep-late-interest` (payment)
- **Matched:** 'interest at 1.5% per month'
- **Why it matters:** Late-payment interest of 1% per month is 12% a year or more — expensive for a short delay, and it compounds the cost of any genuine invoice dispute.
- **Suggested rewrite:** Negotiate the rate down (for example 0.5% per month) and make clear it only applies to undisputed amounts.

### Termination for convenience (clause 5: 4. Termination)

- **Rule:** `termination-for-convenience` (termination)
- **Matched:** 'Termination Either party may terminate this agreement for convenience'
- **Why it matters:** Either side can walk away without a breach — the work, investment or pipeline built around the contract can be ended at will.
- **Suggested rewrite:** Limit termination for convenience to after an initial term, require longer notice, or add a wind-down / payment for work already done.

## Low severity

### All fees become immediately due on termination (clause 5: 4. Termination)

- **Rule:** `immediate-payment-on-termination` (termination)
- **Matched:** 'all unpaid fees become immediately due'
- **Why it matters:** Ending the contract accelerates every unpaid fee at once, even for work not yet delivered.
- **Suggested rewrite:** Limit acceleration to fees for work already delivered and accepted.

> This is a pattern-based review aid, not legal advice. Have a lawyer read the contract before signing.

## File: sample_contract.txt

Source: `tests/fixtures/sample_contract.txt`
Clauses reviewed: **5** — findings: **3** — risk: **9 (Low)**

## Clauses by category

| Category | Clauses |
| -------- | ------: |
| liability | 1 |
| termination | 1 |
| payment | 1 |
| general | 2 |

## Summary

| Severity | Findings |
| -------- | -------: |
| medium | 2 |
| low | 1 |

## Medium severity

### Steep late-payment interest (1%+/month) (clause 3: 2. Payment)

- **Rule:** `steep-late-interest` (payment)
- **Matched:** 'interest at 1.5% per month'
- **Why it matters:** Late-payment interest of 1% per month is 12% a year or more — expensive for a short delay, and it compounds the cost of any genuine invoice dispute.
- **Suggested rewrite:** Negotiate the rate down (for example 0.5% per month) and make clear it only applies to undisputed amounts.

### Termination for convenience (clause 5: 4. Termination)

- **Rule:** `termination-for-convenience` (termination)
- **Matched:** 'Termination Either party may terminate this agreement for convenience'
- **Why it matters:** Either side can walk away without a breach — the work, investment or pipeline built around the contract can be ended at will.
- **Suggested rewrite:** Limit termination for convenience to after an initial term, require longer notice, or add a wind-down / payment for work already done.

## Low severity

### All fees become immediately due on termination (clause 5: 4. Termination)

- **Rule:** `immediate-payment-on-termination` (termination)
- **Matched:** 'all unpaid fees become immediately due'
- **Why it matters:** Ending the contract accelerates every unpaid fee at once, even for work not yet delivered.
- **Suggested rewrite:** Limit acceleration to fees for work already delivered and accepted.

> This is a pattern-based review aid, not legal advice. Have a lawyer read the contract before signing.

> This is a pattern-based review aid, not legal advice. Have a lawyer read each contract before signing.
