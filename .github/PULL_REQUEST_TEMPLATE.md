## What this changes

<!-- One or two sentences. What is different after this PR? -->

## Why

<!-- The problem. For a bug fix: what did the wrong behaviour look like in practice? -->

## Checklist

- [ ] `make check` passes (ruff + tests)
- [ ] Added a test. For a bug fix, I wrote it first and watched it fail.
- [ ] No new runtime dependency (`scripts/` stays standard-library only)

## If this adds a vendor signature

- [ ] The pattern is matched against a realistic snippet of the real embed code in a test
- [ ] `data_received` is written in plain language — it goes verbatim into someone's privacy policy
- [ ] The category is deliberate (`advertising` triggers sale/share findings; `a11y-overlay` triggers the overlay warning)

## If this adds or changes an accessibility check

- [ ] Fixture that **triggers** the check
- [ ] Fixture that **must not** trigger it (false positives are worse than misses here)
- [ ] The check is reliably decidable from static HTML — if not, it belongs in the manual checklist instead

## If this touches reference material (`references/`)

- [ ] Every legal requirement asserted cites a statute, regulator, or named decision
- [ ] Dated, so readers can judge staleness
- [ ] No overstated risk (US ADA web exposure is private litigation, not government fines)

## If this touches the security boundary

<!-- Fetcher, validate_url, inline(), fill(), audit_html(). What does this do to the threat
     model in SECURITY.md? Delete this section if not applicable. -->
