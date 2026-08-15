# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Because the `references/` files describe law that changes, **each release states the date
its legal research was current as of.** Check that before relying on a threshold.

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
