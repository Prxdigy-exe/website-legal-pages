# US state comprehensive privacy laws

> **Legal research current as of 2026-08-15. Valid until 2027-02-15.**
> Past that date, verify before relying on a threshold — US state privacy law
> changes every legislative session. See `references/law/README.md`.

# US state comprehensive privacy laws

**Twenty states have comprehensive consumer privacy laws in effect during 2026.** Indiana,
Kentucky, and Rhode Island came online January 1, 2026, joining California, Virginia,
Colorado, Connecticut, Utah, Texas, Oregon, Montana, Iowa, Delaware, Nebraska, New
Hampshire, New Jersey, Tennessee, Minnesota, Maryland; with additional effective dates and
amendments landing mid-year (Connecticut, Arkansas, and Utah amendments on July 1).

**What they share** — draft to this common denominator and you cover most of them:

- A clear, accessible privacy notice listing categories of personal data collected,
  purposes of processing, categories shared, and how to exercise rights.
- Consumer rights: **access, delete, correct, portability**, plus opt-out of targeted
  advertising, sale, and certain profiling.
- **Opt-in consent for sensitive data** (this is the big divergence from CCPA's opt-out
  model — most states require affirmative consent before processing sensitive categories).
- An appeals process when a rights request is denied, with a stated response window
  (typically 45 days, extendable by 45).
- Data minimization and reasonable security.
- Enforcement by the state AG, generally with a cure period; civil penalties commonly
  **$7,500 per violation** (Indiana, Kentucky, Rhode Island fall in the $7,500–$10,000
  range).
- No private right of action, except California's narrow data-breach provision.

**Applicability thresholds** cluster around *either* processing the data of ~100,000 state
residents per year, *or* ~25,000 residents plus deriving significant revenue (often 25–50%)
from selling personal data. Maryland and a few others use lower numbers. A local restaurant
or contractor site rarely crosses these — see [the "we're too small" trap](#the-were-too-small-trap).

**2026 themes worth naming in a policy when relevant:** expanded sensitive-data definitions
(neural/biometric data), youth-specific protections, precise-geolocation restrictions,
universal opt-out mandates, and stricter consent-UX expectations (no dark patterns,
symmetrical accept/reject).

**Maryland is the outlier to watch** — its data minimization standard is stricter than the
"disclosed purposes" model used elsewhere, and it flatly prohibits selling sensitive data.
If a client has meaningful Maryland traffic, don't assume the common-denominator draft is
enough.

---

## Universal opt-out / Global Privacy Control

As of **January 1, 2026, twelve states require businesses to honor Global Privacy
Control** as a universal opt-out mechanism: California, Colorado, Connecticut, Delaware,
Maryland, Minnesota, Montana, Nebraska, New Hampshire, New Jersey, Oregon, and Texas.

GPC is an HTTP header (`Sec-GPC: 1`) and a JS property (`navigator.globalPrivacyControl`),
sent by Firefox, Brave, DuckDuckGo, and several extensions. When present from a resident of
a covered state, the site must treat it as a submitted opt-out of sale/sharing/targeted
advertising — automatically, with no further user action.

**In practice this means suppressing ad and analytics tags that constitute "sharing"**
(Meta Pixel, Google Ads conversion/remarketing, TikTok, LinkedIn Insight) when the signal
is set. A privacy policy that says "we honor GPC" while the pixel fires anyway is a
verifiable false statement — and California, Colorado, and Connecticut have run joint
automated enforcement sweeps looking for exactly this pattern. Put GPC handling in
`IMPLEMENTATION.md` as code work, and only claim it in the policy once it's done.

---
