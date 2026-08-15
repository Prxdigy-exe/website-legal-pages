---
name: website-legal-pages
description: >-
  Builds and audits the three legal pages every website needs — Privacy Policy, Terms of
  Service / Terms of Use, and Accessibility Statement — generated from what a site actually
  does (its real trackers, forms, embeds, payment and booking tools) rather than from
  boilerplate, using the clause structures that industry-leading companies in that vertical
  use. Two modes: BUILD (write the pages, drop-in HTML + Markdown, for a site you're working
  on) and AUDIT (scan someone else's site for missing, stale, broken, or lying legal pages
  and produce a client-ready gap report you can pitch from). Use this skill whenever the
  user mentions a privacy policy, terms of service, terms and conditions, terms of use, EULA,
  cookie policy, accessibility statement, ADA/WCAG compliance, GDPR, CCPA/CPRA, "legal pages",
  "site footer legal links", or a DMCA/refund/disclaimer page — and also when they are
  launching, redesigning, handing off, or auditing a website for a client or small business,
  even if they never say the words "privacy policy," since a site that collects any visitor
  data needs these and the omission is the whole point. Also use it when they ask which
  local businesses are out of compliance, or want an audit to prospect from.
---

# Website Legal Pages

Three pages sit in nearly every website footer: **Privacy Policy**, **Terms of Service**,
**Accessibility Statement**. On small-business sites they are usually absent, copy-pasted
from an unrelated company, or actively false — a policy naming "our mobile app" for a
business with no app, or an accessibility statement claiming WCAG conformance on a site
that fails on the homepage.

That last case matters more than an absent page. A missing policy is a gap. A policy that
describes practices the business does not follow is a written admission, and an
accessibility statement claiming conformance the site does not have is a documented
misrepresentation that plaintiffs' firms quote back. **The goal here is accuracy, not
coverage.** Every sentence you generate should be something the business could defend.

## Two modes

| Mode | Trigger | Produces |
|---|---|---|
| **BUILD** | "write a privacy policy for…", "this site needs terms", "add legal pages", launching/handing off a site | `privacy-policy`, `terms-of-service`, `accessibility-statement` as Markdown + drop-in HTML, plus a wiring checklist |
| **AUDIT** | "check if this site has…", "is this site compliant", "find businesses that need this", prospecting | A scored gap report (HTML + Markdown) with evidence, risk, and remediation |

If the user gives you a URL and no clear verb, ask which mode. If they gave you their own
site or codebase, assume BUILD. If they gave you someone else's site, assume AUDIT.

## Non-negotiables

These are the four ways this work goes wrong. Internalize them — they shape every step
below.

**1. Never copy a leader's text.** Industry-leading policies are reference *architecture*:
which clauses exist, what order they sit in, what a well-run company chose to disclose.
Their prose is copyrighted and, more practically, describes their business, not this one.
Extract the clause inventory; write the sentences fresh. If you catch yourself reproducing
a distinctive phrase from a fetched policy, rewrite it.

**2. Never state a fact you have not verified.** Retention periods, whether the business
sells data, whether there's a physical store, who the data processors are, the entity's
legal name — these are facts about a specific business. Where you don't know, emit a
literal `[[NEEDS INPUT: question]]` marker inline and collect them in a "Before you
publish" list. A guessed retention period is worse than a blank one. Never invent a
business address, an entity type, or a DPO.

**3. Never claim accessibility conformance you have not tested.** Run the checker first
(step 5). The statement then describes reality: what conforms, what doesn't, what the fix
timeline is. A candid statement listing three known issues is legally stronger and more
honest than a bare "we are WCAG 2.1 AA compliant." W3C's own guidance treats known
limitations as a core component for exactly this reason.

**4. This is drafting, not legal advice.** Say so once, plainly, in the handoff — not
hedged into every paragraph. Flag the specific items that genuinely need a lawyer
(arbitration and class-action waivers, HIPAA, anything touching regulated advice, health
claims, children under 13, unusual liability caps) rather than blanket-disclaiming
everything into uselessness.

---

## Mode A — BUILD

### Step 1. Intake

You need a small set of facts before drafting. Pull anything you can from the codebase or
site first; only ask for what's genuinely unknowable. Ask in one batch, conversationally —
this is a checklist for you, not a form to paste at the user.

- **Entity**: legal name, DBA, entity type, physical/mailing address, contact email, state
  or country of formation.
- **Geography**: where customers are. US-only? California? EU/UK visitors? This drives
  the routing in `references/law/README.md`.
- **Industry / vertical** — match it to a row in `references/industries/README.md`.
- **Money**: does the site take payment, bookings, deposits, subscriptions, gift cards?
- **Data practices they can't infer from code**: do they run ads targeting site visitors
  (that's usually "sharing" under CCPA), do they sell or trade lists, do they email or text
  marketing, do they have a CRM, how long do they keep leads?
- **Risk appetite on Terms**: arbitration + class waiver, or courts? Don't default to
  arbitration silently — it's a real trade-off and increasingly contested. Ask.

If the user is doing this at volume for clients and doesn't want an interview each time,
offer to write a reusable `client-profile.json` next to the output and read it on
subsequent runs.

### Step 2. Scan the site — evidence before prose

```bash
python3 ~/.claude/skills/website-legal-pages/scripts/scan_site.py https://example.com --out ./legal/scan.json
```

Point it at a live URL, or at a local build directory with `--dir ./dist`. It returns:
third-party scripts mapped to vendor + purpose + what data they receive, cookies, forms and
their field names, embeds (booking, chat, maps, video, reviews), payment processors,
existing legal pages and their staleness, cookie-banner/CMP presence, brand colors and
fonts, and a static accessibility pass.

**This scan is the spine of the privacy policy.** "Categories of personal information
collected," "categories of third parties we disclose to," and the cookie table should all
be derived from it, not from a template list. A policy that names the actual vendors —
Google Analytics 4, Meta Pixel, Calendly, Stripe, Klaviyo, Tawk.to — reads as real,
because it is.

If the scanner misses something you can see in the code (server-side analytics, a CRM
webhook, an email tool wired in the backend), add it manually. Note in the output which
findings came from the scan and which the business asserted.

### Step 3. Determine which laws actually apply

Open `references/law/README.md`. It asks seven questions about the business and routes you
to the two or three files that actually apply — state privacy, California, EU/UK, sectoral,
marketing, accessibility. Read only those. Loading the whole set costs ~4,200 tokens to find
the ~900 that matter for a given business.

Each file carries a **valid-until date**. If today is past it, say so in your handoff and
recommend the client verify current thresholds — the law moves every legislative session and
a confidently stated stale threshold is worse than an acknowledged gap.

Two things people get wrong constantly, so check them explicitly:

- **A business under the CCPA threshold is not "exempt from privacy law."** Other states'
  laws use lower thresholds, sectoral rules still apply, and their own privacy
  representations are enforceable under state UDAP statutes. Don't tell a client they
  don't need a policy.
- **Honoring GPC is a site-code change, not a policy sentence.** If you promise it, put it
  in the wiring checklist (step 7).

### Step 4. Draft

Read the guide for each document you're producing:

- `references/privacy-policy.md` — clause inventory, the GDPR Art. 13 twelve-item
  checklist, CCPA disclosure set, how to build the data table from scan output.
- `references/terms-of-service.md` — clause inventory by risk allocation, which clauses a
  brochure site needs vs. an e-commerce or SaaS site, arbitration trade-offs.
- `references/accessibility.md` — the W3C component set, how to write an honest statement,
  and how to turn scanner findings into a remediation roadmap.
- `references/industries/` — one file per vertical. Open `README.md` there, pick the row
  that matches, read that one file. It carries the clauses unique to that industry and its
  landmines (fair housing for real estate, no attorney-client relationship for legal,
  PHI-out-of-web-forms for healthcare, waiver and auto-renew for fitness,
  estimates-are-not-contracts for trades). Reading all nineteen costs ~7k tokens to find
  ~400 you need, so don't.
- `references/house-style.md` — read this once before writing. It's the difference between
  a policy someone can read and a wall of defined terms.

Draft in Markdown first. Structure comes from the vertical profile; content comes from the
scan and intake; wording is yours.

### Step 5. Test accessibility before writing about it

```bash
python3 ~/.claude/skills/website-legal-pages/scripts/scan_site.py https://example.com --a11y-only
```

Static analysis catches a meaningful share of real failures — missing `alt`, unlabeled
inputs, missing `lang`, empty links and buttons, skipped heading levels, missing page
title, untitled iframes, positive tabindex, `user-scalable=no`. It cannot judge contrast
in composed layouts, keyboard traps, focus order, or whether alt text is *meaningful*. Say
which is which.

Then write the statement to match. Three shapes, pick honestly:

- **Conformant** — only if tested and clean. Name standard and level ("WCAG 2.1 Level AA").
- **Partially conformant** — the common, correct answer. Name the standard, list known
  limitations plainly, give a target date.
- **Committed, not yet assessed** — for a site that hasn't been audited. States the
  commitment and the feedback channel without claiming a level.

Never write shape 1 to make a client happy. If they push for it, explain that the
statement is the first document opposing counsel reads.

### Step 6. Render

```bash
python3 ~/.claude/skills/website-legal-pages/scripts/build_pages.py ./legal --theme ./legal/scan.json
```

Produces, for each document, a Markdown source file and a self-contained HTML page built
on `assets/page-template.html`: semantic landmarks, a real `<h1>`, skip link, table of
contents, `prefers-color-scheme` support, readable measure, and brand colors/fonts lifted
from the scan. The legal pages must themselves pass the accessibility bar they describe —
shipping an inaccessible accessibility statement is the one unforgivable outcome here.

If the project is a known framework, also emit the native form (a `.astro`/`.tsx`/`.vue`
page, or a CMS-pasteable HTML fragment). Check the repo before assuming.

### Step 7. Deliver with a wiring checklist

The pages are half the job. Output `IMPLEMENTATION.md` listing what the *site* must change
for the pages to be true. Typically:

- Footer links to all three pages on every page.
- "Notice at Collection" link at points of collection, where required.
- "Do Not Sell or Share My Personal Information" link, if applicable.
- Consent banner that actually blocks non-essential tags before consent — a banner that
  fires GA4 on load and then asks is worse than none.
- GPC signal handling (`navigator.globalPrivacyControl` / `Sec-GPC`).
- A working intake for data requests (the email in the policy must exist and be monitored).
- SMS opt-in language on any form that texts people: business name, message type,
  frequency, "msg & data rates may apply," STOP/HELP, no pre-checked boxes, consent not a
  condition of purchase.
- Every unresolved `[[NEEDS INPUT: …]]`, collected in one list.
- The accessibility remediation items, ordered by user impact.

---

## Mode B — AUDIT

For evaluating a site you don't control — a prospect, a client's existing site, a
pre-acquisition check.

```bash
python3 ~/.claude/skills/website-legal-pages/scripts/scan_site.py https://prospect.com --out ./audit/scan.json --audit
```

Then read `references/audit-mode.md` for scoring and report structure. In short: the
scanner finds the pages (or their absence), fetches them, and you assess four things —
**presence** (do they exist and are they linked), **accuracy** (does the policy describe
this business, or someone else's — look for the wrong company name, wrong state,
references to apps or stores that don't exist), **currency** (last-updated date, does it
predate laws that now apply), and **consistency** (does the site run trackers the policy
never mentions? That's the highest-value finding — it is concrete, verifiable, and the
exact thing regulators' automated sweeps look for).

Then the accessibility pass, which usually produces the most visceral findings — and do the
manual keyboard checks from `accessibility.md` on the conversion path, because "a customer
can't complete your booking form with a keyboard" is worth more than every automated finding
combined.

Render the report, then write the summary and remediation narrative into it yourself:

```bash
python3 ~/.claude/skills/website-legal-pages/scripts/build_pages.py --audit ./audit/scan.json --out ./audit/report.html
```

### Selling from an audit, honestly

This is genuinely useful prospecting, and the industry it sits in is full of scare-tactic
garbage — invented fines, fake demand letters, "ADA certification" that doesn't exist.
Don't produce that. It's also worse at converting, because the buyer's lawyer will check.

- Cite what you found, with URLs and quoted evidence.
- Describe risk accurately: ADA web claims are private lawsuits and demand letters, not
  government fines. State privacy AGs do assess penalties; name the statute and the actual
  range. Say when something is a real-but-low risk.
- Don't imply a deadline that doesn't exist, or that you're contacting them on behalf of
  any authority.
- Lead with the accessibility findings when they're real: "your booking form can't be
  completed with a keyboard, so a customer using a screen reader cannot book" is true,
  checkable, costs them money today, and needs no legal threat.

Never send the report anywhere yourself. Produce the file, hand it to the user, let them
send it.

---

## Output layout

```
legal/
├── privacy-policy.md / .html
├── terms-of-service.md / .html
├── accessibility-statement.md / .html
├── cookie-policy.md / .html        (only when tracking is complex enough to warrant it)
├── IMPLEMENTATION.md               (wiring checklist + open questions)
├── scan.json                       (evidence — keep it, it justifies every clause)
└── client-profile.json             (optional, for repeat runs)
```

For AUDIT: `audit/report.html`, `audit/report.md`, `audit/scan.json`.

## Reference map

| File | Read when |
|---|---|
| `references/law/README.md` → 2-3 files | Always, in BUILD step 3 — routes you to the laws that apply |
| `references/privacy-policy.md` | Drafting a privacy or cookie policy |
| `references/terms-of-service.md` | Drafting terms |
| `references/accessibility.md` | Drafting a statement or interpreting a11y findings |
| `references/industries/README.md` → one profile | Always — pick the vertical, read that file only |
| `references/house-style.md` | Before writing the first sentence |
| `references/audit-mode.md` | Any AUDIT run |

## Quality bar

Before you hand anything over, check:

- Could a stranger read this policy and correctly describe what the business does with
  data? If it would fit any business, it's boilerplate — go back to the scan.
- Does every third-party tool the scanner found appear somewhere in the policy?
- Does the policy promise any mechanism (opt-out link, request email, consent banner) that
  doesn't exist yet? Either build it or move it to the checklist.
- Does the accessibility statement match the test results?
- Are all `[[NEEDS INPUT]]` markers either resolved or surfaced in `IMPLEMENTATION.md`?
- Do the rendered pages pass the accessibility checks themselves?
- Is there exactly one clear "this isn't legal advice; here are the parts a lawyer should
  review" note, rather than twelve hedges?
