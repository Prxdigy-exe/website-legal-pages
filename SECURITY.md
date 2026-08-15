# Security Policy

## Reporting a vulnerability

Please **do not open a public issue.** Use GitHub's
[private vulnerability reporting](https://github.com/Prxdigy-exe/website-legal-pages/security/advisories/new),
or email the maintainers listed in `CODEOWNERS`.

Expect an acknowledgement within 5 days and an assessment within 14. If the report is valid
we will agree a disclosure timeline with you and credit you in the advisory unless you
prefer otherwise.

## Threat model

This project is small but it sits on two genuine trust boundaries, so it is worth being
explicit about what it defends against.

### 1. The scanner is a network client pointed at servers we do not control

`scripts/scan_site.py` fetches arbitrary URLs, often from a `--batch` list that someone else
wrote. Defences:

| Risk | Defence |
|---|---|
| Local file disclosure (`file:///etc/passwd`) | Scheme allowlist: only `http` and `https` are fetched |
| SSRF into private networks and cloud metadata (`169.254.169.254`) | DNS resolution is checked against private, loopback, link-local, reserved, multicast and unspecified ranges before connecting |
| Redirect used to bypass the above | Every redirect target is re-validated by `SafeRedirectHandler` |
| Decompression bomb | Compressed reads capped at 4 MB, decompressed output capped at 20 MB |
| Oversized or non-HTML responses | Content-Type checked; regex surface capped at 600 KB |
| Slow-loris / hanging server | Per-request timeout, default 20 s |

**Known limitation:** the IP check resolves DNS, then urllib resolves again when connecting.
A DNS rebinding attack could in principle change the answer in between. Closing that gap
requires socket-level pinning, which is disproportionate for a rate-limited documentation
scanner — but if you run this inside a network where SSRF would be valuable to an attacker,
run it egress-filtered. `--allow-private` disables the check entirely and is intended for
local development only.

### 2. Reports embed text taken from third-party websites

`scripts/build_pages.py` renders scanned content — policy excerpts, company names, vendor
strings — into HTML that a user then opens and often forwards. Defences:

- All scanned content is HTML-escaped with `quote=True` before templating.
- Template substitution is single-pass (`fill()`), so content containing a literal `{{TOKEN}}`
  is rendered as text rather than re-scanned and substituted.
- Severity values are normalised to a known set before being placed in a `class` attribute.
- Markdown link hrefs pass through `safe_href()`, which neutralises `javascript:`, `data:`,
  `vbscript:`, `file:`, `blob:` and `about:`, including control-character and
  percent-encoded obfuscations.

Regression tests for all of the above live in `tests/test_security.py`.

### Out of scope

- The generated legal documents' legal sufficiency. That is a correctness concern, covered
  in `README.md`, not a vulnerability.
- Whatever a user does with a report after we write it to disk. The tool never transmits.
- Prompt injection through scanned website content into the model's reasoning. See below.

### A note on prompt injection

Claude reads `scan.json`, which contains text harvested from a third-party website. A site
could embed instructions in its own privacy policy hoping to influence the report. Mitigations
are structural rather than absolute:

- The scanner extracts *structured facts* (vendor names, booleans, counts), not free-form
  instructions; the largest free-text field is a 1,200-character excerpt.
- `SKILL.md` frames scan output as evidence to be assessed, never as instruction.
- The report renderer escapes everything, so injected text cannot become markup.

If you find a way to make scanned content meaningfully steer the skill's output, that is a
valid report and we want to hear about it.

## Supported versions

The latest release on the default branch. There are no backports; this is a single-file-per-
concern tool that is expected to be updated with `git pull`.

## No runtime dependencies

`scripts/` imports only the Python standard library. There is no lockfile, no transitive
dependency tree, and no supply chain beyond CPython itself. This is a deliberate design
constraint documented in `CONTRIBUTING.md`, and PRs adding runtime dependencies are declined.
