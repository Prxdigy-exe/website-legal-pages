# Contributing

Thanks for helping. This project has an unusual property: **a wrong answer is worse than no
answer.** A false finding in an audit report gets sent to a stranger who may forward it to
their lawyer, and a hallucinated legal requirement in a reference file ends up in a document
a real business publishes. Contributions are held to that standard, not to a style guide.

## Setup

```bash
git clone https://github.com/Prxdigy-exe/website-legal-pages
cd website-legal-pages
python3 -m pip install pytest ruff   # dev tools only; the skill itself needs neither
make check
```

Python 3.9+. The scripts import nothing outside the standard library and that is a hard
constraint — see [No dependencies](#no-dependencies). There is nothing to install for the
tool itself; `pytest` and `ruff` are only for working on it.

To use your checkout as the live skill: `make install` (symlinks it into `~/.claude/skills`).

## Before you open a PR

```bash
make check     # ruff + the full test suite (fast, offline, free)
```

If you changed `SKILL.md` or anything in `references/`, also run the behavioural evals:

```bash
make evals     # drives real Claude sessions; needs the claude CLI and costs money
```

`make check` cannot tell you whether the *skill* still refuses to invent a client's address
or still declines an untested conformance claim. That lives in prose, and prose regresses
silently. See `evals/README.md`.

Every PR needs a test. For bug fixes, write the test first and watch it fail — several
tests in this repo are marked `REGRESSION` with a note on what the failure looked like in
production, and that convention is worth continuing.

## What we especially want

### Vendor signatures

The highest-value contribution, and the smallest — **and it needs no Python.** Signatures
live in `data/vendors.json`:

```json
{
  "id": "your-vendor",
  "name": "Your Vendor",
  "category": "booking",
  "purpose": "Appointment scheduling",
  "data_received": "Name, email, phone, appointment details",
  "patterns": ["yourvendor\\.com", "yv_pixel\\("],
  "verified": "2026-08-15",
  "privacy_policy": "https://yourvendor.com/privacy"
}
```

`purpose` and `data_received` are copied **verbatim** into someone's privacy policy, so
write them the way you would want to read them — "Name, email, phone, appointment details",
not "user data". The loader validates every field, rejects duplicate ids and uncompilable
patterns, and warns when the file as a whole has not been reviewed in a year.

Set `"generic_name": true` if the entry is a category label rather than a product ("Live
chat / support widget"). Without it the scanner would accuse a policy of failing to disclose
something that has no name to disclose.

**Why the `verified` date matters:** a stale signature fails *silently*. A vendor changes
domains, detection stops, and the site simply looks cleaner than it is. Nothing else in the
system would ever surface that, which is why this is the one file with an expiry.

Categories in use: `analytics`, `advertising`, `session-recording`, `payments`, `booking`,
`ordering`, `chat`, `email-marketing`, `crm`, `sms`, `security`, `fonts`, `media`, `maps`,
`reviews`, `cmp`, `a11y-overlay`, `platform`, `tag-manager`, `cdn`.

Categories carry consequences — `advertising` triggers "sale/share" findings under state
privacy law, `a11y-overlay` triggers the overlay warning — so pick deliberately.

Include a test with a realistic snippet of the actual embed code, and make sure the pattern
is specific enough not to match unrelated text.

### Industry profiles

`references/industries/` has nineteen verticals. Add one by matching the existing shape:
**Leaders to model** → **Distinctive clauses** → **Landmines** → **Accessibility**. Then add
a row to `references/industries/README.md`.

Rules:

- Cite a statute, regulator, or court decision for any legal requirement you assert.
- Name leaders whose policy *structure* is worth studying. Never paste their text.
- The "Landmines" section should contain things that are genuinely surprising to someone
  who does not work in that industry. If it reads like general advice, it belongs in
  `references/privacy-policy.md` instead.

### Accessibility checks

New checks go in `a11y_check()`. Two requirements, both non-negotiable:

1. A fixture that **triggers** the check.
2. A fixture that **should not** trigger it, proving the check doesn't false-positive.

A false accessibility finding is worse than a missing one. The scanner has already shipped
two: image links reported as unnamed, and descriptive alt text flagged as junk. Both are now
regression tests. Don't add a third.

If the check cannot be evaluated reliably from static HTML — focus order, keyboard traps,
computed contrast in composed layouts — it does not belong here. Add it to the manual
checklist in `references/accessibility.md` instead.

### Jurisdictions

`references/law/` is US-heavy with EU/UK coverage. Canada (PIPEDA/Law 25),
Australia, Brazil (LGPD), and India (DPDPA) all deserve real treatment. If you write one:

- State the effective date and cite the statute.
- Give applicability thresholds, not just requirements — the useful question is always
  "does this apply to a five-person business?"
- Add the dated header (`current as of` and `valid until`, six months out) — CI fails once
  a file passes its valid-until date, which is deliberate: someone has to look at it.
- Add a row to `references/law/README.md` so the router can find it.

## Standards for reference material

Everything in `references/` is loaded into a language model's context and treated as
authoritative. Accordingly:

- **Cite.** Statute, regulator guidance, or a named court decision. "Best practice"
  unsupported by a source does not belong in a file that shapes legal documents.
- **Date it.** Law changes. Say when you checked.
- **Say what's uncertain.** "Courts are split" and "the FTC has restarted rulemaking" are
  useful; false confidence is not.
- **No scare tactics.** ADA website exposure in the US is private litigation and demand
  letters, not government fines. Any PR implying otherwise will be rejected — the honest
  framing is also the one that survives contact with the reader's attorney.

## Standards for prompt and instruction changes

`SKILL.md` and the `references/` files are prompts. They are loaded on every invocation, so
length is a real cost paid by every user.

- Explain *why*, not just *what*. The model follows reasoning better than it follows
  imperatives, and a rule with a reason survives paraphrase.
- Cut before you add. If a section isn't changing behaviour, delete it.
- `SKILL.md` should stay under ~350 lines. Detail belongs in `references/`, loaded on demand.
- Don't add a `references/` file that will be read every run unless it earns its tokens.

## No dependencies

`scripts/` imports only the standard library, permanently. This is a deliberate trade:

- **Cost:** hand-rolled Markdown rendering and HTML parsing rather than `markdown-it` and
  `beautifulsoup4`; more code to maintain, and some edge cases those libraries handle better.
- **Benefit:** the tool works the moment it is cloned, on any machine with Python. There is
  no lockfile to audit, no transitive supply chain, and no version conflict with whatever
  else lives in the user's environment. For a security-adjacent tool that people install
  casually and run against third-party websites, that matters more than parser elegance.

PRs adding a runtime dependency will be declined. Dev dependencies (pytest, ruff) are fine.

## Code style

- `ruff` settings live in `pyproject.toml`; `make fmt` applies them.
- Comments explain *why*. The what is already in the code.
- Prefer a clear function over a clever one. This code is read far more than it runs.
- Errors get collected and reported, not raised, anywhere a single bad URL could abort a
  long run.

## Security

Do not open a public issue for a vulnerability — see [`SECURITY.md`](SECURITY.md).

Be aware that the scanner is a network client pointed at untrusted servers, and the report
renderer emits HTML containing third-party text. Both are trust boundaries. Any PR touching
`Fetcher`, `validate_url`, `inline()`, `fill()`, or `audit_html()` should say in the
description what it does to the threat model.

## Code of conduct

By participating you agree to [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).
