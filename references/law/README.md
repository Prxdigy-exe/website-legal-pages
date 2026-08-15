# Which laws actually apply

> **Legal research current as of 2026-08-15. Valid until 2027-02-15.**
> This is a drafting aid, not legal advice. US state privacy law changes every
> legislative session — past the valid-until date, verify any threshold before relying
> on it. If you are reading this after that date, say so in your handoff.

Answer these seven questions from the intake and the scan, then read **only** the files the
answers point to. Loading all of them costs about 4,200 tokens to find the ~900 that apply
to a given business.

## The seven questions

1. **Where is the business, and where are its customers?**
   US customers → `us-state-privacy.md`. California customers → also `us-california.md`.
   EU/UK customers, or EU-targeted advertising → `eu-uk.md`.

2. **Does the site collect any personal data?** A contact form counts. An IP address in
   analytics counts. If yes, `us-state-privacy.md` and `small-business-myths.md` are
   mandatory reading — "we're too small" is the most common and most costly error here.

3. **Does it run third-party advertising or analytics?** In California, Colorado and
   Connecticut terms this is usually a "sale" or "share" even with no money changing hands.
   **This single fact triggers more obligations than any other**, and small-business sites
   almost always have it via Meta Pixel or Google Ads. → `us-state-privacy.md`,
   `us-california.md`.

4. **Does it process sensitive data?** Health, precise geolocation, biometrics,
   race/religion, sexual orientation, immigration status, government ID, financial account,
   and in a growing number of states neural data. → `us-sectoral.md`, plus the opt-in
   consent rules in `us-state-privacy.md`.

5. **Does it knowingly serve children or teens?** → `us-sectoral.md` (COPPA). Escalate to
   counsel; this is not a section to draft confidently.

6. **Does it email, text, call, or auto-renew anything?** → `us-marketing.md`.

7. **Is it in a regulated sector?** Health, finance, insurance, legal, education, cannabis,
   firearms, alcohol. → `us-sectoral.md` and the matching profile in
   `references/industries/`.

Accessibility applies to every site regardless of the answers above → `accessibility-law.md`.

## The files

| File | Read when | Covers |
|---|---|---|
| `us-state-privacy.md` | Any US visitors | The 20 state comprehensive privacy laws in effect in 2026, common-denominator obligations, applicability thresholds, and Global Privacy Control (required in 12 states) |
| `us-california.md` | Any California visitors | CCPA/CPRA thresholds and required disclosures, Notice at Collection, "Do Not Sell or Share", and CalOPPA — which has **no** revenue threshold |
| `eu-uk.md` | EU/EEA/UK visitors or targeting | GDPR/UK GDPR triggers, the Article 13 twelve-item disclosure checklist, cookie consent under ePrivacy |
| `us-sectoral.md` | Regulated sector, sensitive data, or children | HIPAA, GLBA, FERPA, COPPA, VPPA, BIPA — and the boundary between a website privacy policy and a sector notice |
| `us-marketing.md` | Email, SMS, calls, or subscriptions | CAN-SPAM, TCPA opt-in language, and the auto-renewal picture after the FTC rule was vacated |
| `accessibility-law.md` | Always | ADA Titles II and III, the WCAG 2.1 AA benchmark, Section 508, the European Accessibility Act, and why overlays are not a remedy |
| `small-business-myths.md` | Any small business | The four reasons "we're under the CCPA threshold" does not mean "we have no obligations" |

## Write down what you concluded

Before drafting, list the triggered obligations. That list becomes your justification for
every non-obvious clause and it is what you hand a client's lawyer for review. A document
whose author cannot say why a section is in it is a document nobody can maintain.

## Keeping this current

Each file carries its own research date and a valid-until date six months out. When you
refresh one:

1. Update both dates in that file.
2. Note what changed in `CHANGELOG.md` under a "Legal currency" heading.
3. Cite the statute, regulator guidance, or named decision for anything you change.

Contributions adding a jurisdiction are welcome — see `CONTRIBUTING.md`. Canada (PIPEDA and
Quebec Law 25), Australia, Brazil (LGPD) and India (DPDPA) are the largest gaps.
