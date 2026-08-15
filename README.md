<!-- markdownlint-disable MD033 -->
<h1 align="center">website-legal-pages</h1>

<p align="center">
  <strong>Privacy policies, terms, and accessibility statements built from what a site actually does.</strong><br>
  A <a href="https://docs.claude.com/en/docs/claude-code/skills">Claude skill</a> that reads a real website —
  its real trackers, forms, embeds and booking tools — and drafts the legal pages to match. Then tells you
  which of them are lies.
</p>

<p align="center">
  <a href="#install"><img alt="install" src="https://img.shields.io/badge/install-one%20command-2ea043"></a>
  <a href="LICENSE"><img alt="license" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-blue">
  <img alt="dependencies" src="https://img.shields.io/badge/dependencies-none-brightgreen">
  <a href="https://github.com/Prxdigy-exe/website-legal-pages/actions/workflows/ci.yml"><img alt="ci" src="https://github.com/Prxdigy-exe/website-legal-pages/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="tests" src="https://img.shields.io/badge/tests-158-brightgreen">
</p>

---

Most small-business websites have one of three things in the footer: nothing, a policy
copy-pasted from an unrelated company, or a policy that flatly contradicts the site it sits
on — "we do not sell or share your personal information," directly above a Meta pixel.

The third case is the dangerous one. A missing policy is a gap; a policy that describes
practices the business doesn't follow is a written admission, and it's exactly the pattern
that California, Colorado and Connecticut's joint enforcement sweeps look for
automatically.

This skill exists because the fix isn't a template. It's evidence.

## What it does

**BUILD** — scans a site, then drafts a Privacy Policy, Terms of Service and Accessibility
Statement that describe *that* business: the actual vendors it loads, the actual fields its
forms collect, the actual accessibility state of its booking flow. Outputs Markdown plus
self-contained, theme-matched, accessible HTML you can drop straight in — and an
`IMPLEMENTATION.md` listing the site changes needed to make the pages true.

**AUDIT** — scans a site you don't control, scores it out of 100, and produces a
client-ready gap report with evidence for every claim.

```bash
# Audit a site
python3 scripts/scan_site.py https://example.com --audit --out ./audit/scan.json
python3 scripts/build_pages.py --audit ./audit/scan.json --out ./audit/report.html
```

Or just talk to Claude, which is the point:

> *"Write the legal pages for maplestreetdental.com"*
> *"Is this site's privacy policy actually accurate?"*
> *"Audit these 40 sites and tell me which ones are worst"*

## Install

The repository **is** the skill, so installing it is a clone:

```bash
git clone https://github.com/Prxdigy-exe/website-legal-pages ~/.claude/skills/website-legal-pages
```

Update with `git -C ~/.claude/skills/website-legal-pages pull`. To scope it to one project
instead, clone into `<project>/.claude/skills/` — Claude Code reads both locations.

<details>
<summary>Trade-off: why the repo root is the skill</summary>

Keeping `SKILL.md` at the repository root means `README.md`, `tests/` and `.github/` live
inside the installed skill directory. They're inert — Claude only loads `SKILL.md` and the
files it points at — and the cost is a slightly cluttered directory. In exchange, install
and update are each a single familiar command with no bespoke installer to trust, audit, or
keep working. For a tool whose main audience installs one skill and never thinks about it
again, that trade is worth making.
</details>

**Requirements:** Python 3.9+. No third-party packages, ever — the scripts are standard
library only, so there is no supply chain to compromise and nothing to `pip install` before
the tool works.

## How it works

```
your site ──▶ scan_site.py ──▶ scan.json ──▶ Claude drafts ──▶ build_pages.py ──▶ /legal/*.html
                    │                            ▲
                    │                            │
                    └── evidence ────────────────┘
                        (vendors, forms, embeds,
                         a11y failures, existing pages)
```

`scan.json` is the whole idea. Every clause in the generated policy traces back to something
the scanner actually observed, which is what separates this from a form-filler.

### What the scanner finds

| | |
|---|---|
| **Third parties** | ~55 vendor signatures mapped to purpose and to the data each one receives — GA4, Meta Pixel, Hotjar, Calendly, Stripe, Klaviyo, Tawk.to, Mindbody, accessibility overlays… |
| **Data collection** | Every form and field, classified into the categories a privacy policy has to disclose |
| **Existing pages** | Finds them, reads them, dates them, and detects placeholder text and *other companies' names* left in |
| **Contradictions** | Policy says "we don't share" + an ad pixel is running. Policy claims GPC support with no implementation. Trackers with no consent banner |
| **Accessibility** | 18 static checks — unlabeled inputs, unnamed controls, blocked zoom, contrast, heading order, untitled iframes, missing skip links |

### What it deliberately does not do

- **Fetch anything but public pages over HTTP(S).** No logins, no form submissions, no
  probing. Non-HTTP schemes and private/loopback addresses are refused outright.
- **Claim automated testing is enough.** Every report says, in writing, that automated
  checks catch roughly a third of WCAG issues and that manual keyboard and screen reader
  testing is still required.
- **Overstate legal risk.** ADA web exposure in the US is private lawsuits and demand
  letters, *not* government fines, and the skill refuses to say otherwise. The industry
  around this is full of invented penalties; that sells badly and checks worse.
- **Send anything anywhere.** It writes files. You decide what happens to them.

## Repository layout

```
SKILL.md                    what Claude reads first — the workflow
references/
  law/                      7 jurisdiction files + a router; each dated and expiring
  industries/               19 vertical profiles + an index — read one, not all
  privacy-policy.md         clause inventory + GDPR Art.13 / CCPA checklists
  terms-of-service.md       four document shapes; arbitration trade-offs
  accessibility.md          test first, then write; the W3C component set
  house-style.md            how to write legal prose someone can read
  audit-mode.md             scoring, report structure, honest-selling rules
data/
  vendors.json              58 detection signatures, versioned and dated
scripts/
  scan_site.py              the scanner (stdlib only)
  build_pages.py            Markdown → accessible HTML; audit report renderer
assets/                     page and report templates
tests/                      158 tests, no network required
evals/                      behavioural evals for the skill itself (needs an API key)
examples/                   a worked before/after
```

`references/` is split rather than monolithic on purpose: one BUILD run needs about 900
tokens of law and 400 of industry context, and loading everything to find them cost roughly
8,500 more per run. Both directories have an index that routes you to the one file you need.

## Legal footing

**These are drafts, not legal advice, and this project is not a law firm.** It produces a
well-researched starting point grounded in what a specific site does. Anything touching
arbitration, HIPAA, regulated financial or legal advice, children under 13, or an unusual
liability cap needs a qualified attorney before it goes live — and the skill flags those
specifically rather than blanket-disclaiming everything into uselessness.

Reference material in `references/` is current as of **August 2026** and cites its sources.
US state privacy law changes every legislative session; check
each file's own **valid-until** date before relying on a threshold — and CI fails once
those dates pass, so staleness cannot go unnoticed.

On copyright: the skill studies leading companies' policies for *structure* — which clauses
exist, in what order — and never reproduces their text. Bundling other companies' policy
prose would be infringement and, more practically, would describe the wrong business.

Please read [`docs/acceptable-use.md`](docs/acceptable-use.md) before pointing the scanner
at sites you don't own.

## Contributing

Yes, please — especially:

- **Vendor signatures.** Missing a booking tool, CRM or pixel? That's a one-row edit to
  `data/vendors.json` — no Python required — plus a test. See [`.github/ISSUE_TEMPLATE/vendor_signature.yml`](.github/ISSUE_TEMPLATE/vendor_signature.yml).
- **Industry profiles.** Nineteen verticals is not all of them.
- **Non-US jurisdictions.** The law matrix is US-heavy with EU/UK coverage; Canada, Australia
  and Brazil deserve real treatment.
- **Accessibility checks.** Every added check needs a fixture proving it doesn't false-positive.

Start with [`CONTRIBUTING.md`](CONTRIBUTING.md). Run `make check` before opening a PR.

## Security

Found a vulnerability? See [`SECURITY.md`](SECURITY.md) — please don't open a public issue.

## License

MIT © contributors. See [`LICENSE`](LICENSE).
