# Drafting the Privacy Policy

**Contents**
1. [The architecture leaders converge on](#the-architecture-leaders-converge-on)
2. [Standard section order](#standard-section-order)
3. [Building the data table from scan output](#building-the-data-table-from-scan-output)
4. [Vendor → purpose → disclosure lookup](#vendor--purpose--disclosure-lookup)
5. [Section-by-section drafting notes](#section-by-section-drafting-notes)
6. [Cookie policy: separate or embedded?](#cookie-policy-separate-or-embedded)
7. [Compliance checklists](#compliance-checklists)
8. [Failure modes](#failure-modes)

---

## The architecture leaders converge on

Fetch one or two current leader policies from the client's vertical (see
`industries.md`) and read them for *structure*, never for text. What the best ones do,
consistently:

**Segment by the reader's relationship, not by data type.** Stripe's policy is organized
around who you are — End Users, End Customers, Representatives, Visitors — with a parallel
"what we collect / how we use and share" pair under each. This is the single most useful
pattern to steal for a business with multiple audiences (a restaurant with diners, catering
clients, and job applicants; a contractor with homeowners, subcontractors, and vendors). A
reader finds their own situation in one jump instead of parsing a merged list.

**Put jurisdiction-specific material in annexes at the end.** Stripe has one section with a
sub-block per country. This keeps the main body readable for the 95% of readers who don't
need the CCPA appendix, without shortchanging the ones who do. Do the same: a "State
privacy rights" and, if warranted, an "EEA/UK" annex.

**Use tables for anything enumerable.** Categories of data, third-party recipients,
cookies, retention. Prose lists of eleven data categories are unreadable and unverifiable;
a table is both. GLBA's model notice is a table for exactly this reason.

**Give real contact routes, more than one.** A dedicated privacy email, a postal address, a
request form. CCPA requires two methods for a covered business, and a policy with a single
unmonitored `info@` is a broken promise waiting to be cited.

**Cross-link a separate cookie policy** when the tracking is substantial, and keep the
privacy policy's cookie section short with a pointer.

**Layer it.** A short summary near the top ("the short version") with the full text below.
Some regulators encourage layered notices, and it dramatically improves whether anyone
reads it.

---

## Standard section order

Adapt, don't follow blindly — but this order is well-tested and matches what regulators
expect to find:

```
1.  Who we are and how to reach us
2.  The short version                          (layered summary; optional but good)
3.  What personal information we collect        (table, by category + source)
4.  How we collect it                           (directly / automatically / from others)
5.  Why we use it                               (purposes; + legal bases if GDPR applies)
6.  Cookies and tracking technologies           (table or link to cookie policy)
7.  When and with whom we share it              (table: recipient, purpose, what they get)
8.  Whether we sell or share for advertising    (say it plainly; this is the sharp edge)
9.  How long we keep it                         (per category, or stated criteria)
10. How we protect it
11. Your choices and rights                     (+ how to exercise them, response times)
12. Children's privacy
13. Third-party links and embeds
14. International transfers                     (only if applicable)
15. Changes to this policy
16. Contact
--- Annexes ---
A.  US state privacy rights                     (CA/CO/CT/VA/… as applicable)
B.  EEA and UK information                      (legal bases, DPO, supervisory authority)
C.  Sector notice pointer                       (HIPAA NPP, GLBA notice, etc.)
```

Always include a visible **"Last updated"** date at the top. CCPA requires an annual
review; put a reminder in `IMPLEMENTATION.md`.

---

## Building the data table from scan output

This is what makes the policy real instead of generic. `scan.json` gives you the raw
material; convert it like this:

**Forms → directly collected data.** Each form's field names map to categories. A form with
`name, email, phone, address, project_details` yields: identifiers (name, email, phone),
postal address, and "information you choose to include in your message." Don't list
categories the forms don't collect. If there's no file upload, don't mention uploads.

**Third-party scripts → automatically collected data + recipients.** Every analytics or ad
tag receives IP address, device/browser data, pages viewed, and referrer at minimum. Name
the vendors. See the lookup table below.

**Embeds → third-party collection.** A YouTube embed, a Google Map, a Calendly widget, a
Tawk.to chat box each collect independently and often set their own cookies. Say so, and
note that their handling is governed by their own policies (link them).

**Payment processors → what the business does *not* receive.** If Stripe or Square handles
checkout, the business likely never touches full card numbers. Say that — it's true,
reassuring, and specific.

**Cookies observed → the cookie table.** Name, provider, purpose, duration, category
(strictly necessary / functional / analytics / advertising).

**Then add what the scanner can't see** and only the business knows: CRM records, phone
call logs, in-person intake forms, email marketing lists, recorded calls, security cameras,
job applications. Ask.

A useful sanity test: read your finished "categories collected" list against the scan. Any
category with no source in the evidence and no assertion from the client is an invention —
cut it.

---

## Vendor → purpose → disclosure lookup

Common small-business stack, and what each means in policy terms. The scanner tags these
automatically; this is how to write them up.

| Vendor / signature | Category | Data it receives | Disclosure implication |
|---|---|---|---|
| Google Analytics 4 (`gtag`, `G-…`) | Analytics | IP (truncated), device, pages, events | Analytics cookie category; consent required in EU |
| Google Ads / remarketing, `AW-…`, DoubleClick | Advertising | Same + conversion and audience data | **Likely a "sale"/"share" under CCPA & most state laws.** Triggers opt-out link + GPC |
| Meta Pixel (`fbq`, `connect.facebook.net`) | Advertising | Page views, events, hashed email if Advanced Matching on | Same as above. Also the center of most VPPA and health-data pixel litigation — flag if on a health, therapy, or video page |
| TikTok / LinkedIn Insight / X pixel | Advertising | Same | Same |
| Microsoft Clarity, Hotjar, FullStory, Mouseflow | Session recording | Mouse movement, clicks, scrolls, possibly form input | Disclose explicitly. Session replay drives wiretapping/CIPA claims in CA — check input masking is on |
| Google Tag Manager | Tag container | Nothing itself; loads others | Don't list as a data recipient; list what it loads |
| Stripe / Square / PayPal / Shopify Payments | Payments | Card data, billing details | Note business doesn't store full card numbers; link processor's policy |
| Calendly / Acuity / Mindbody / Square Appointments / Housecall Pro | Booking | Name, email, phone, appointment details, sometimes intake answers | Service provider / processor. Name it |
| Mailchimp / Klaviyo / Constant Contact / ConvertKit | Email marketing | Email, name, engagement | Name it; pair with CAN-SPAM unsubscribe language |
| Twilio / Podium / EZ Texting / Attentive | SMS | Phone number, message content | Pair with TCPA opt-in language on the form |
| Tawk.to / Intercom / Drift / Podium webchat | Live chat | Chat transcripts, contact info, page context | Disclose transcript retention; note not for sensitive info |
| HubSpot / Salesforce / Zoho / Jobber / ServiceTitan | CRM | Full customer record | Usually server-side too; ask |
| Google Fonts (self-hosted vs. CDN) | Fonts | IP address if CDN-loaded | German courts have found CDN font loading violates GDPR. If EU traffic matters, recommend self-hosting |
| reCAPTCHA / hCaptcha / Turnstile | Bot protection | IP, interaction signals | Strictly necessary/security; reCAPTCHA sends data to Google — disclose |
| YouTube / Vimeo embed | Media | IP, viewing data, cookies | Recommend `youtube-nocookie.com`. Combined with an ad pixel this is the VPPA fact pattern |
| Google Maps embed | Maps | IP, location context | Disclose |
| Yelp / Google Reviews / Birdeye widget | Reviews | Page context, sometimes visitor identifiers | Disclose |
| accessiBe / UserWay / AudioEye | Accessibility overlay | Varies; some set cookies and profile users | Disclose — and see `accessibility.md`, this is a finding, not a fix |
| Wix / Squarespace / Shopify / WordPress + plugins | Platform | Everything | Platform is a processor; check the platform's own default cookies |

---

## Section-by-section drafting notes

**Who we are.** Legal entity name, DBA if different, physical address, email, phone.
`[[NEEDS INPUT]]` if unknown — never approximate an address.

**What we collect.** Table with columns: *Category · Examples · Where it comes from · Why*.
Keep examples concrete ("the phone number you enter on the estimate request form"), not
abstract ("contact identifiers").

**Why we use it.** Purpose-first, not law-first. Under GDPR, pair each purpose with its
legal basis — and note that "legitimate interests" requires you to state the interest, so
if you use it, name it ("to prevent fraudulent bookings").

**Sharing.** Table: *Who · Why · What they receive*. Categories are acceptable under most
statutes, but naming actual vendors is better and costs nothing. Include the standard
carve-outs: service providers, professional advisors, legal compliance and safety, and
business transfers (merger/acquisition).

**Sale/sharing.** Take a position in plain words. Three honest options:

- "We do not sell your personal information, and we do not share it for cross-context
  behavioral advertising." — only if there are no ad pixels.
- "We do not sell your personal information for money. However, our use of advertising
  cookies from [Meta, Google] may be considered 'sharing' or a 'sale' under California and
  other state laws. You can opt out here: [link]." — the honest answer for most sites with
  a pixel, and the one most policies get wrong.
- Full sale disclosure with categories and recipients.

**Retention.** Per category, or the criteria. Common defensible pattern: "Contact form
submissions: 24 months from last contact. Customer transaction records: 7 years (tax and
warranty). Analytics: 14 months (Google Analytics default). Marketing list: until you
unsubscribe, plus 30 days." Get real numbers from the client; don't invent them.

**Security.** Describe measures honestly and generically (encryption in transit, access
controls, vendor diligence). Never guarantee security, and never claim a certification the
business doesn't hold.

**Rights.** State the rights, the request methods (at least two if CCPA-covered), the
verification process, the response window (45 days is the common statutory default,
extendable), the appeal path, and authorized-agent handling. Non-discrimination for
exercising rights.

**Children.** Default for most small business sites: not directed to children under 13, no
knowing collection, and a route for a parent to request deletion. If the business does
serve children — camps, tutoring, pediatrics, youth sports — this becomes a real COPPA
section, and that's a lawyer conversation.

**Do Not Track / GPC.** CalOPPA requires you to say how you respond to DNT. Most sites
don't respond to DNT — saying so is compliant. GPC is different: if you honor it, say so
*after* it's implemented.

---

## Cookie policy: separate or embedded?

Embed a cookie section inside the privacy policy when there are fewer than ~10 cookies and
no consent management platform. Split it out when there's a CMP (the cookie table needs to
stay in sync with the CMP's scan), when there are advertising cookies from several
networks, or when EU traffic makes consent records matter. A separate policy also gives the
banner's "learn more" link a clean destination.

Table columns: *Cookie · Provider · Purpose · Type (first/third-party) · Duration ·
Category*.

Consent mechanics belong in `IMPLEMENTATION.md`, not the policy: block non-essential tags
before consent, reject as easy as accept, no pre-checked boxes, a way to change the choice
later, and stored consent records.

---

## Compliance checklists

### GDPR Article 13 — verify all twelve are present
Controller identity · DPO contact (if any) · purposes · legal basis per purpose ·
legitimate interests specified · recipients · third-country transfers + safeguard ·
retention or criteria · data subject rights · right to withdraw consent · right to complain
to a supervisory authority · whether provision is required and consequences + automated
decision-making.

### CCPA/CPRA — verify
Categories collected (incl. sensitive) · sources · business/commercial purposes ·
categories of third parties · retention per category · rights + two request methods ·
sale/share statement · minors under 16 · "Do Not Sell or Share" link if applicable ·
"Your Privacy Choices" link/icon · last-updated date within 12 months.

### Multi-state common denominator — verify
Notice content · access/delete/correct/portability · opt-out of targeted advertising, sale,
profiling · opt-in for sensitive data · appeal process · response timelines · UOOM/GPC
statement if honored.

### CalOPPA — verify
Categories · third parties shared with · review/change process · how changes are notified ·
effective date · Do Not Track response.

---

## Failure modes

- **The template smell.** References to "our mobile application," "our stores," "our
  Services" for a five-page brochure site. Every one of these is a false statement about
  the business.
- **Silent pixels.** Meta Pixel running with no mention of advertising sharing. This is the
  #1 finding in automated regulator sweeps and the #1 finding in your own audits.
- **Promises with no mechanism.** A "Do Not Sell" link pointing nowhere; a privacy email
  that bounces; "we honor GPC" with no code behind it.
- **Retention theater.** "We retain data as long as necessary" satisfies nobody and fails
  the CCPA per-category requirement.
- **Copy-paste jurisdiction.** A California policy on an Ohio business with no California
  customers, or a full GDPR annex on a business with zero EU exposure. Match the annexes to
  the actual footprint.
- **Wall of defined terms.** Nine capitalized definitions before the first substantive
  sentence. See `house-style.md`.
