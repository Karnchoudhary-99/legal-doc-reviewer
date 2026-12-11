# Insurance

Source: `tests/fixtures/insurance/low-minimum-limit.txt`

Insurance: **Insurance clause present**

Insurance clause(s): clause 3

- **Coverage types:** General liability, Professional liability, Cyber liability
- **Minimum limit:** 500,000
- **Certificate of insurance:** Yes
- **Client named as additional insured:** Yes
- **Waiver of subrogation:** Yes
- **Cancellation notice:** 30 days
- **Tail coverage:** 24 months after termination
- **Self-insurance allowed:** No

## Issues

- **[low_minimum_limit]** The smallest stated limit is 500,000, under 1,000,000, which a single serious claim can exhaust. (clause 3: 2. Insurance)
