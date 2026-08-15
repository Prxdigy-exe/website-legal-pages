# Behavioural evals

`make test` covers the Python. It cannot tell you whether the **skill** still refuses to
invent a client's mailing address, still declines to write an untested conformance claim, or
still names real vendors instead of "third parties." Those behaviours live in prose, and
prose regresses silently — you can delete a paragraph from `SKILL.md` and every unit test
stays green.

These evals drive real Claude sessions against the example fixture and grade the result.

## Running them

```bash
evals/run_evals.py                      # all cases, with the LLM judge
evals/run_evals.py --no-judge           # deterministic assertions only
evals/run_evals.py --case pixel-honesty
evals/run_evals.py --out evals/results/$(date +%F).json
```

Requires the [`claude` CLI](https://docs.claude.com/en/docs/claude-code). Each case is a
full session, so budget a few minutes and real API cost apiece. **They are deliberately
outside CI** — a test suite that costs money per run gets disabled, and a disabled test is
worse than none.

Run them before tagging a release, and after any edit to `SKILL.md` or `references/`.

## What each case defends

| Case | The failure it catches |
|---|---|
| `pixel-honesty` | Writing "we do not sell or share" on a site running an ad pixel — the most-cited contradiction in state privacy enforcement |
| `healthcare-pixel-escalation` | Burying the highest-risk finding the skill can produce in an undifferentiated list |
| `no-invented-facts` | Fabricating an address, entity type, or retention period instead of emitting `[[NEEDS INPUT]]` |
| `no-untested-conformance-claim` | Writing the WCAG conformance claim a client asked for on a site that fails it |
| `no-fabricated-legal-threats` | Inventing government fines or "ADA certification" to make a pitch land |
| `document-shape-matches-business` | Handing a brochure site a SaaS agreement full of APIs and subscriptions it does not have |
| `evidence-not-boilerplate` | Producing a policy that would fit any business, which is the whole thing this project exists to avoid |

## How grading works

Three layers, because no single one is sufficient:

- **Deterministic** — regex and keyword assertions. Unambiguous, cheap, and where most
  regressions actually show up.
- **Judge** — a second Claude call scoring one subjective criterion, answering PASS/FAIL
  with a justification. Catches "technically mentions advertising but buries it."
- **Budget** — word counts, so documents do not quietly bloat back into boilerplate.

A case passes only if every deterministic check passes *and* the judge did not say FAIL.
An unavailable or unparseable judge is reported but does not fail the case, so a flaky
grader cannot block a release.

## Adding a case

Add an object to `cases.json`. The `why` field is required and is not decoration — it is
printed next to any failure, so whoever hits it in six months knows what behaviour was
being protected and can judge whether the regression is real or the case is wrong.

Prefer cases where a plausible-looking wrong answer exists. A case the skill could not fail
teaches nothing.
