# Worked example

`broken-site/` is a deliberately terrible five-page dental practice site. Every problem in
it is one seen repeatedly on real small-business sites.

`legal/` is the kind of output BUILD produces for it.

## Try it

```bash
python3 ../scripts/scan_site.py --dir broken-site --audit --out /tmp/scan.json
python3 ../scripts/build_pages.py --audit /tmp/scan.json --out /tmp/report.html
open /tmp/report.html
```

Expected score: **36/100 (Critical)**.

## What is wrong with it, and why each thing matters

| Planted problem | What the scanner reports |
|---|---|
| Policy says "we do not sell or share" while Meta Pixel loads on every page | **Critical.** Advertising cookies are generally a "sale"/"share" under state privacy law. This exact contradiction is what automated regulator sweeps look for |
| Hotjar session recording, never mentioned | **High.** Session replay captures form interaction; undisclosed use drives wiretapping claims in California |
| Policy belongs to "Acme Widgets, Inc." and still contains `[Company Name]` | **High.** The document describes someone else's business |
| Last updated March 2019 | **High.** Predates most of the state privacy laws now in effect |
| Policy claims Global Privacy Control support | **Medium.** GPC is a code change, not a sentence. Twelve states require it to be honoured |
| accessiBe overlay installed | **High.** Overlays do not change the underlying HTML; in 2025, 1,416 businesses running one were sued anyway |
| Contact form: four fields, placeholder text, no labels | **Critical (a11y).** Placeholders vanish on focus; the form cannot be completed reliably |
| `user-scalable=no` | **Serious (a11y).** Blocks pinch-zoom entirely on mobile |
| Booking iframe and video embed, both untitled | **Serious (a11y).** Announced as unlabeled frames |
| `#999999` body text on white | **Serious (a11y).** 2.85:1, against a 4.5:1 minimum |
| `<h1>` straight to `<h3>` | **Moderate (a11y).** Broken document outline |
| Three "Read more" links | **Moderate (a11y).** Meaningless out of context |

The intake form asks for symptoms, so the scanner also flags **health** in
`sensitive_context` — which promotes this site to the `healthcare.md` industry profile,
where an advertising pixel on a page revealing a health condition is the single
highest-risk finding the skill produces.

## The output side

`legal/` holds the Markdown a BUILD run produces. Render it:

```bash
python3 ../scripts/build_pages.py legal --site "Maple Street Dental"
```

Note what makes it non-generic: it names Calendly and says exactly which fields Calendly
receives, states real retention periods, and admits the booking widget is not fully
accessible while giving a phone number as an alternative. None of that could have been
copy-pasted from anywhere.

Note also the `[[NEEDS INPUT: …]]` markers. The skill never invents an entity type or a
retention period — unknowns are surfaced, not guessed.
