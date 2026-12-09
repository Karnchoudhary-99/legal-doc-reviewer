# Fix report: sample_contract.txt

Source: `tests/fixtures/sample_contract.txt`
Findings: **3** → **0** — risk: **9 (Low)** → **0 (Low)**
Applied: **3** fix(es), skipped: **0**

## Applied fixes

### Steep late-payment interest (1%+/month) (clause 3: 2. Payment)

- **Rule:** `steep-late-interest` (medium)
- **Before:** 'interest at 1.5% per month'
- **After:** 'interest at 0.5% per month'

### Termination for convenience (clause 5: 4. Termination)

- **Rule:** `termination-for-convenience` (medium)
- **Before:** 'Termination Either party may terminate this agreement for convenience'
- **After:** 'terminate this agreement for material breach that is not cured within 30 days'

### All fees become immediately due on termination (clause 5: 4. Termination)

- **Rule:** `immediate-payment-on-termination` (low)
- **Before:** 'all unpaid fees become immediately due'
- **After:** 'fees for work already delivered and accepted remain payable on their normal due dates'

> This is a pattern-based review aid, not legal advice. The revised text below is a draft: have a lawyer read it before using it.
