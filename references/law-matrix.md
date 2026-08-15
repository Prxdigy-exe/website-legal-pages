# Law Applicability Matrix

Current as of **August 2026**. This is a drafting aid, not legal advice, and the US state
landscape changes every legislative session — when a client's exposure is material, verify
the specific statute before relying on a threshold below.

**Contents**
1. [How to use this](#how-to-use-this)
2. [US state comprehensive privacy laws](#us-state-comprehensive-privacy-laws)
3. [California specifics (CCPA/CPRA + CalOPPA)](#california-specifics)
4. [Universal opt-out / Global Privacy Control](#universal-opt-out--global-privacy-control)
5. [GDPR and UK GDPR](#gdpr-and-uk-gdpr)
6. [Sectoral US laws](#sectoral-us-laws)
7. [Marketing: email, SMS, calls](#marketing-email-sms-calls)
8. [Subscriptions and auto-renewal](#subscriptions-and-auto-renewal)
9. [Accessibility: ADA, Section 508, EAA](#accessibility-ada-section-508-eaa)
10. [The "we're too small" trap](#the-were-too-small-trap)

---

## How to use this

Work through the fact pattern from intake and the scan, and produce a short list of
triggered obligations before drafting. Write that list down — it becomes your justification
for every non-obvious clause, and it's what you hand a client's lawyer for review.

The questions that determine almost everything:

1. Where is the business established, and where are its customers?
2. Does the site collect *any* personal data (a contact form counts; an IP address in
   analytics counts)?
3. Does it use third-party advertising or analytics tools that receive visitor data?
   → In California/Colorado/Connecticut terms this is usually a "sale" or "share" even
   with no money changing hands. This single fact triggers more obligations than any
   other, and small-business sites almost always have it via Meta Pixel or Google Ads.
4. Does it process sensitive data (health, precise geolocation, biometrics, race/religion,
   sexual orientation, immigration status, government ID, financial account, and in a
   growing number of states neural data)?
5. Does it knowingly serve children/teens?
6. Does it take payment, bookings, or subscriptions?
7. Is it in a regulated sector (health, finance, insurance, legal, education, cannabis,
   firearms, alcohol)?

---

## US state comprehensive privacy laws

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

## California specifics

### CCPA/CPRA applicability

A for-profit business doing business in California is covered if it meets **any one** of:

- Annual gross revenue over **~$26.625 million** (inflation-adjusted for 2025–26; the
  figure moves — check the current CPPA number), **or**
- Buys, sells, or shares the personal information of **100,000+** California consumers or
  households annually, **or**
- Derives **50%+** of annual revenue from selling or sharing personal information.

### Required privacy policy content

- Categories of personal information collected in the preceding 12 months, and the
  categories of **sensitive** personal information.
- The **sources** of that information.
- The **business or commercial purpose** for collecting, selling, or sharing.
- Categories of **third parties** to whom it is disclosed.
- **Retention period** for each category, or the criteria used to determine it.
- The consumer's rights (know, delete, correct, opt out of sale/sharing, limit use of
  sensitive PI, non-discrimination) and at least two designated request methods.
- Whether the business sells or shares PI, and whether it does so for minors under 16.
- Date last updated. Must be reviewed and updated at least every 12 months.

### Notice at Collection

Given **at or before** the point of collection, at the point of collection — not only
buried in the policy. Lists categories collected, purposes, whether sold/shared, and
retention. A conspicuous link to the full policy at the collection point can satisfy it,
but the link has to actually be at the form.

If the business sells or shares: a **"Do Not Sell or Share My Personal Information"** link
in the footer, and either a "Limit the Use of My Sensitive Personal Information" link or a
combined "Your Privacy Choices" link with the official icon.

Clarifying regulations effective **January 1, 2026** tightened transparency expectations —
if a client is genuinely CCPA-covered, route the final draft past counsel.

### CalOPPA

Older, broader, and frequently forgotten: **any commercial website collecting personally
identifiable information from California residents** must conspicuously post a privacy
policy. No revenue threshold. It must describe the categories collected, third parties
shared with, the review/change process, how changes are notified, an effective date, and
**how the site responds to Do Not Track signals**. This is why "we're too small for CCPA"
never means "we don't need a policy."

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

## GDPR and UK GDPR

Triggered by offering goods or services to, or monitoring the behavior of, people in the
EU/EEA (or UK) — regardless of where the business is. "Monitoring" includes analytics and
ad pixels on a site that EU visitors use. A small US business with an EU customer base, an
EU-targeted ad campaign, or shipping to Europe is in scope; incidental EU traffic to a
purely local business generally is not, and it is fine to say so in your notes rather than
bolting a full GDPR annex onto a plumber's website.

### Article 13 — what must be disclosed at collection

Provide **at the time data is obtained**:

1. Identity and contact details of the controller (and representative, if any).
2. Contact details of the DPO, where one exists.
3. Purposes of processing.
4. **Legal basis** for each purpose (consent, contract, legal obligation, vital interests,
   public task, legitimate interests).
5. Where legitimate interests is the basis — the specific interests pursued.
6. Recipients or categories of recipients.
7. Any transfer to a third country, and the safeguard relied on (adequacy decision, SCCs)
   plus how to obtain a copy.
8. **Retention period, or the criteria used to determine it.**
9. Data subject rights: access, rectification, erasure, restriction, objection,
   portability.
10. Right to withdraw consent at any time, without affecting prior lawfulness.
11. Right to lodge a complaint with a supervisory authority.
12. Whether provision is a statutory/contractual requirement and the consequences of not
    providing it; and the existence of automated decision-making/profiling with meaningful
    information about the logic and consequences.

Article 14 adds source-of-data disclosure when the data wasn't collected from the person.

Fines reach €20M or 4% of global annual turnover — cite this sparingly and accurately;
small businesses are not the enforcement target, and overstating it damages credibility.

### Cookies

Consent for non-essential cookies comes from the ePrivacy Directive as implemented
nationally, not GDPR itself, and it requires **prior** consent — the tags must not fire
before the user agrees. Reject must be as easy as accept.

---

## Sectoral US laws

| Sector | Law | What it changes in the documents |
|---|---|---|
| Healthcare, dental, therapy, medspa | **HIPAA** | A website privacy policy is **not** a HIPAA Notice of Privacy Practices. They're separate documents with different scopes. The site policy must say web-form data isn't PHI-protected and tell users not to send health details through it. Check whether the client is a covered entity or a business associate. |
| Banking, lending, insurance, tax prep, financial advice | **GLBA** | Requires its own privacy notice (the "FACTS / What does X do with your personal information?" model notice). Add licensing disclosures and a not-investment-advice clause. |
| Schools, tutoring, edtech | **FERPA**, state student-privacy laws | Restrictions on directory information and on advertising to students. |
| Anything knowingly serving under-13s | **COPPA** | Verifiable parental consent, a separate children's privacy section, restrictions on behavioral ads. Most small business sites should simply state the site isn't directed to children under 13 and that they don't knowingly collect from them — and then actually not. |
| Video content with identifiable viewing records | **VPPA** | A live litigation area around video pixels (Meta Pixel + embedded video). If the scan finds a video embed plus an ad pixel, flag it. |
| Biometrics (face/fingerprint), incl. photo tagging, time clocks | **BIPA** (IL), TX, WA | Written policy, retention schedule, and consent before capture. Illinois has a private right of action — this is a genuine small-business exposure, not a theoretical one. |
| Cannabis, alcohol, firearms, adult | State-specific | Age gates, shipping restrictions, ad restrictions. |

---

## Marketing: email, SMS, calls

**CAN-SPAM** (email): accurate headers and subject lines, identify the message as an ad
where applicable, include a valid physical postal address, a working opt-out honored within
10 business days. No opt-in required federally.

**TCPA** (SMS and calls): prior express written consent for marketing texts and autodialed
calls. The FCC's "one-to-one consent" rule was vacated by the Eleventh Circuit in January
2025 and formally eliminated later that year, so as of 2026 a single opt-in can federally
cover multiple sellers — but drafting to seller-specific consent remains the safer posture
given state statutes and common-law exposure, and it costs nothing.

A compliant web-form opt-in shows: **business name; that the user agrees to receive
marketing texts; message frequency ("up to 4 msgs/month"); "Msg & data rates may apply";
STOP to opt out; HELP for help; a link to terms and privacy policy; and a statement that
consent is not a condition of purchase.** No pre-checked boxes. Keep the consent record.
Many state mini-TCPAs (FL, OK, WA) add their own hooks.

---

## Subscriptions and auto-renewal

The FTC's "Click-to-Cancel" Negative Option Rule was **vacated in its entirety by the
Eighth Circuit in July 2025**. In March 2026 the FTC opened a new ANPRM to rebuild it. So
as of August 2026 there is no operative federal click-to-cancel rule — but:

- **ROSCA** enforcement continues, and the FTC is actively bringing negative-option cases.
- **California's amended ARL (AB 2863) took effect July 1, 2025** and imports most of the
  same requirements for California consumers: clear and conspicuous disclosure of terms
  before consent, affirmative consent to the auto-renewal feature specifically, an
  easy online cancellation path, and renewal reminders.
- Other states (NY, VA, CO, and more) have their own ARL statutes.

Practical drafting: build subscription terms to the vacated rule's four pillars anyway —
conspicuous material-term disclosure, separate affirmative consent to auto-renewal, simple
online cancellation, no misrepresentation. It satisfies California, survives whatever the
FTC re-adopts, and reduces chargebacks.

---

## Accessibility: ADA, Section 508, EAA

**ADA Title III** (private businesses open to the public) has **no** DOJ web regulation.
Courts have converged on **WCAG 2.1 Level AA** as the practical benchmark, and that is what
settlement agreements specify. Applies to businesses of all sizes — there is no small
business exemption for Title III web claims.

**ADA Title II** (state/local government) *does* have a rule: DOJ's April 2024 final rule
requires WCAG 2.1 AA. An April 2026 interim final rule extended deadlines by a year —
entities serving 50,000+ now have until **April 26, 2027**; smaller entities and special
districts until **April 26, 2028**. Relevant if the client is a municipality, library,
school district, transit agency, or a contractor building for one.

**Exposure is litigation, not fines.** Over 5,000 federal and state web accessibility
lawsuits were filed in 2025; roughly 77% targeted e-commerce, and businesses under $25M in
revenue made up the majority of defendants. Demand letters vastly outnumber filed suits.
Never describe ADA web exposure as a government fine — it isn't, and saying so destroys
your credibility with anyone who checks.

**Overlay widgets do not fix this.** They don't change the underlying HTML that assistive
technology reads; in 2025, 1,416 businesses that had installed an overlay were sued anyway.
If the scan detects accessiBe, UserWay, AudioEye, EqualWeb, or similar, say plainly that it
is not a remediation and may itself be cited.

**Section 508** applies to federal agencies and their contractors/vendors — it's why a
VPAT/ACR gets requested. If the client sells to government, mention it.

**European Accessibility Act** became enforceable **June 28, 2025** for a broad set of
consumer products and services sold into the EU — e-commerce, banking, transport,
e-books, telecoms. The technical standard is **EN 301 549**, which tracks WCAG; WCAG 2.1
AA remains the operative harmonized benchmark, with WCAG 2.2 AA referenced and worth
targeting. Microenterprises (<10 employees and ≤€2M turnover) providing *services* are
exempt from the services obligations — a genuinely important carve-out for the small
businesses this skill mostly serves, though it does not extend to products.

---

## The "we're too small" trap

The most common error in this space is telling a small business it has no obligations
because it falls under CCPA's revenue threshold. Correct that with these four points:

1. **CalOPPA has no threshold.** Collect PII from a Californian, post a policy.
2. **Vendor contracts impose it downstream.** Google Analytics, Meta, Stripe, Shopify,
   Mailchimp, and every ad network require by contract that you post a compliant privacy
   notice and obtain necessary consents. Violating that is a breach with the vendor and, in
   ad platforms' case, grounds for account termination.
3. **App stores, payment processors, and insurers require them.** So do most B2B
   procurement reviews.
4. **UDAP applies to everyone.** State unfair-and-deceptive-practices statutes reach any
   business whose stated privacy practices don't match reality — which is precisely the
   risk created by a copy-pasted policy.

And for accessibility: **Title III has no size threshold at all.** Small businesses are the
majority of defendants, not an exception to the trend.
