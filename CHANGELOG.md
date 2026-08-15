# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Because the `references/` files describe law that changes, **each release states the date
its legal research was current as of.** Check that before relying on a threshold.

## [1.1.0] — 2026-08-15

Post-audit hardening. Every item below came out of a full review of 1.0.0 conducted as if
it were an unfamiliar PR; each defect was reproduced before it was fixed.

### Fixed

- **Arbitrary local file read.** `file://` and other non-HTTP schemes were fetched, so a
  `--batch` list written by anyone else could read local files into `scan.json` and then
  into a shareable report. Now a scheme allowlist, plus rejection of private, loopback,
  link-local and reserved addresses, re-checked on every redirect.
- **Corrupted output on any absolute URL.** The autolink pass ran after the link pass and
  rewrote hrefs it had just produced, emitting nested `<a>` tags. Every legal document links
  to vendor policies, so this affected essentially all real output.
- **False "you failed to disclose this vendor" findings.** Disclosure was matched against a
  1,200-character excerpt, so a policy naming a vendor in a later section was reported as
  concealing it. Now matched against the whole document — and across every linked policy
  page, not just the first.
- **Every logo link reported as unnamed.** `alt` text on a nested `<img>` was ignored when
  computing a link's accessible name.
- **Unbounded decompression.** A gzip bomb from a hostile server expanded without limit.
- **Markup injection from scanned content.** Sequential template substitution let site text
  containing a literal token be re-scanned and rendered.
- **`javascript:` URLs** in Markdown links passed through unfiltered.
- **`{{A11Y}}` rendered literally in reports** — the token pattern excluded digits.
- **Hyphenated business names truncated** in page headers ("Jean-Luc's Bakery" → "Jean").
- **Contrast check stopped at the first failure**, so `count` under-reported the real scale.
- **Terms scored 17/25 with no risk-allocation clauses at all**; now pro-rated.
- Phantom "refund policy" pages invented from ordinary "shipping" and "returns" navigation.
- `privacy/index.html` was missed by `--dir` scans, which matched on filename only.
- Skip links were missed when placed after the navigation.

### Added

- **`data/vendors.json`** — 58 detection signatures moved out of Python into validated,
  versioned data with per-entry `verified` dates. Adding a vendor no longer needs code, and
  the loader warns when the file has not been reviewed in a year. A stale signature is the
  one failure here that is otherwise completely silent.
- **`evals/`** — behavioural evals that drive real Claude sessions and grade the skill's
  own output: refusing to invent client facts, refusing an untested conformance claim,
  refusing to fabricate legal threats. Outside CI by design.
- **Prompt-layer tests** — broken reference pointers, orphaned files, missing safety rails,
  index/file drift, token budgets, and documented CLI flags that no longer exist.
- **Legal currency enforcement** — every file in `references/law/` carries a research date
  and a valid-until date, and **CI fails once one expires**.
- **Concurrent batch scanning** (`--workers`, default 4). The per-host delay is unchanged;
  concurrency is across sites. 500 sites drops from roughly two hours to about ten minutes.
- False-positive corpus: a deliberately well-built page that every accessibility check must
  stay silent on.
- Published scoring rubric and a precision caveat in the report — the 0–100 number looked
  more measured than it is.
- `--workers`, `--timeout`, `--max-files`, `--allow-private`, `--version`.

### Changed

- **`references/law-matrix.md` split into `references/law/`** (7 jurisdiction files plus a
  router) and **`references/industries.md` split into `references/industries/`** (19
  profiles plus an index). A BUILD run loads what applies instead of everything:
  **roughly 8,500 fewer tokens per run**, about a 30% reduction, at no cost to quality.
- Batch mode checkpoints after each site and writes atomically, so an interrupted run keeps
  its results.
- `robots.txt` parsing now honours `Allow:` with longest-match-wins.

### Tests

98 → 158.

## [1.0.0] — 2026-08-15

First public release.

Legal research current as of **August 2026**.

### Added

- **BUILD mode** — drafts Privacy Policy, Terms of Service and Accessibility Statement from
  scanned evidence; emits Markdown, self-contained accessible HTML, and an
  `IMPLEMENTATION.md` wiring checklist.
- **AUDIT mode** — scores a site out of 100 across privacy, terms, accessibility and
  consistency; renders a client-ready HTML gap report.
- `scripts/scan_site.py` — standard-library scanner: ~55 vendor signatures, form and field
  classification, embed and cookie detection, legal page discovery and analysis, brand
  theme extraction, and 18 static accessibility checks. Supports live URLs, local build
  directories (`--dir`) and batch prospecting (`--batch`).
- `scripts/build_pages.py` — Markdown subset renderer and audit report renderer.
- `references/` — law applicability matrix (20 US state privacy laws in effect in 2026, GDPR
  Art. 13, CCPA/CPRA, GPC in 12 states, TCPA, auto-renewal, ADA Titles II and III, EAA),
  document clause inventories, house style guide, audit scoring, and 19 industry profiles.
- 98 tests, no network required.

### Security

- Scheme allowlist and private/loopback address rejection on every fetch and redirect
  (prevents local file disclosure and SSRF).
- Bounded decompression (prevents gzip bombs).
- Single-pass template substitution and full escaping of scanned content in reports
  (prevents injection from third-party site text).
- `safe_href()` neutralises script-bearing URL schemes in rendered Markdown, including
  control-character and percent-encoded obfuscations.

### Notes on legal currency at time of release

- Three new state privacy laws took effect 2026-01-01 (Indiana, Kentucky, Rhode Island),
  bringing the total in effect to 20.
- The FTC's "Click-to-Cancel" rule was vacated by the Eighth Circuit in July 2025; a new
  ANPRM opened March 2026. California's amended ARL (AB 2863) remains in force.
- The FCC's TCPA one-to-one consent rule was vacated in January 2025 and formally
  eliminated later that year.
- DOJ ADA Title II deadlines were extended by an April 2026 interim final rule to
  2027-04-26 and 2028-04-26.
- The European Accessibility Act became enforceable 2025-06-28.
