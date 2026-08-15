# Acceptable Use

This tool scans websites you may not own and generates documents with legal weight. Neither
is inherently a problem — regulators run comparable sweeps, and every website needs these
pages. But both can be misused, so here is where the lines are.

## Scanning sites you do not own

Reading a public web page is reading a public web page. Auditing a prospect's site to find
real problems is legitimate business development, and the findings this tool produces —
undisclosed trackers, a booking form that cannot be completed with a keyboard — are true
and checkable.

**Do:**

- Scan public pages only. That is all the tool will do; it has no login, no form
  submission, and no vulnerability probing.
- Leave `--delay` at its default or higher. One request per second per host is the floor.
- Respect `robots.txt`. `--ignore-robots` exists for sites you own or have written
  permission to test. Using it against a stranger is not something this project supports.
- Tell people what you found, accurately, with evidence.

**Do not:**

- Use `--allow-private` to reach into networks you are not authorised to test. That flag
  disables the SSRF guard and exists for local development.
- Rewrite `--delay 0` and point the tool at a batch of hundreds of sites. That is a denial
  of service, however well-intentioned.
- Present findings as if you represent a regulator, a court, or a plaintiff.
- Invent urgency. There is no ADA "certification", no government fine for an inaccessible
  private-business website, and no deadline that applies to a small business in the US.
  Saying otherwise is a misrepresentation, and the recipient's lawyer will catch it.
- Send a report on someone's behalf. The tool writes files; a human decides what to do
  with them.

If you found something genuinely alarming — an exposed customer database, personal data in
a public URL — disclose it responsibly to the site owner. Do not put it in a sales deck.

## Generating legal documents

The output is a **draft**, produced by a language model from evidence, using reference
material that was accurate when it was written.

**It is not legal advice, and no attorney–client relationship arises from using it.**

Do not publish generated documents without review when they involve:

- Arbitration clauses or class-action waivers
- HIPAA, PHI, or any healthcare context
- Regulated financial, investment, insurance, or legal advice
- Children under 13 (COPPA) or any service aimed at minors
- Biometric data (Illinois BIPA carries a private right of action)
- Liability caps or indemnities that depart from the ordinary
- Any jurisdiction outside the US, UK, or EU

The skill flags these specifically rather than disclaiming everything, precisely so the
flags mean something.

## Accessibility statements

Do not publish a conformance claim you have not tested. An accessibility statement is a
public representation, and one asserting WCAG conformance on a non-conformant site is a
documented misrepresentation that plaintiffs' firms quote back.

The skill will not write a full-conformance statement without evidence, and it should not be
edited into doing so. A partial-conformance statement that lists known issues honestly is
both more useful to a disabled visitor and more defensible.

## Reporting misuse

If you see this project used to harass site owners, fabricate legal threats, or scrape
aggressively, open an issue. We would rather know.
