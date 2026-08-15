# Accessibility: Testing, Then Stating

**Contents**
1. [Why order matters](#why-order-matters)
2. [The W3C component set](#the-w3c-component-set)
3. [Three honest shapes](#three-honest-shapes)
4. [Statement template](#statement-template)
5. [What the scanner catches, and what it can't](#what-the-scanner-catches-and-what-it-cant)
6. [Manual checks worth doing by hand](#manual-checks-worth-doing-by-hand)
7. [The small-business failure list](#the-small-business-failure-list)
8. [Writing the remediation roadmap](#writing-the-remediation-roadmap)
9. [Overlays](#overlays)

---

## Why order matters

Test first, then write. An accessibility statement is a public representation about a
site's conformance. If it claims WCAG 2.1 AA and the homepage carousel has no keyboard
access, the statement is now evidence — it's the first thing a plaintiff's firm quotes,
because it establishes the business knew the standard and asserted it falsely.

A statement that says "we are working toward WCAG 2.1 AA; we know our booking calendar is
not yet keyboard-accessible and expect to fix it by Q2" is more legally defensible, more
useful to a disabled visitor, and more honest. W3C's own guidance treats *known
limitations* as a core component for precisely this reason.

So: run the checker, look at the site, then write what's true.

---

## The W3C component set

W3C WAI specifies three required components and five recommended ones. Include all eight
where you have the information — the recommended ones are what make a statement useful
rather than performative.

**Required**
1. A commitment to accessibility for people with disabilities.
2. The accessibility standard applied (e.g., WCAG 2.1 Level AA, or WCAG 2.2 Level AA).
3. Contact information for users who encounter problems.

**Recommended**
4. Any known limitations, so users aren't left guessing.
5. Measures taken by the organization to ensure accessibility.
6. Technical prerequisites (supported browsers, assistive technologies).
7. Environments in which the content has been tested.
8. References to applicable national or local laws and policies.

Additional elements worth adding for US small businesses: the **date** of the statement and
of the last assessment, the **assessment method** (self-evaluation, automated tooling,
third-party audit — say which, honestly), a **response commitment** (e.g., "we aim to
respond within 3 business days"), and an **alternative access route** ("if any part of this
site prevents you from booking, call us at X and we will complete it with you"). That last
one costs nothing and is genuinely the most useful sentence on the page for a real user.

Note what the good statements do *not* do: none of them claim perfection, and the strongest
ones name a specific human or channel rather than a generic inbox.

---

## Three honest shapes

**Fully conformant** — "This website conforms to WCAG 2.1 Level AA." Use only after real
testing (automated + manual + assistive technology) found no AA failures. Rare. Don't.

**Partially conformant** — "This website is partially conformant with WCAG 2.1 Level AA.
Partially conformant means some parts of the content do not fully conform." Then list the
known issues and target dates. This is the correct answer for the overwhelming majority of
sites, including good ones.

**Committed, not yet assessed** — for a site that hasn't been evaluated. States the
commitment, the standard being worked toward, the feedback channel, and that a formal
assessment is planned. Doesn't claim a conformance level. Honest, and still valuable — it
gives a user a route to get help.

Pick based on evidence. If a client insists on shape 1 without testing, explain the
downside once, clearly, and if they still insist, note the disagreement in
`IMPLEMENTATION.md` and use the shape the evidence supports.

---

## Statement template

Adapt the wording; keep the components.

```markdown
# Accessibility Statement for [Business Name]

Last reviewed: [date]

## Our commitment
[Business] is committed to making [site] usable for everyone, including people with
disabilities. [One sentence on why, in the business's own voice.]

## Standard we're working to
We aim to conform to the Web Content Accessibility Guidelines (WCAG) 2.1 at Level AA.
[If applicable: This is the standard referenced in ADA settlements and required for
public entities under the DOJ's Title II rule / referenced by EN 301 549 for the
European Accessibility Act.]

## How we're doing
This site is [fully conformant | partially conformant | not yet formally assessed]
with WCAG 2.1 Level AA.

### Known limitations
We know about the following issues and are working on them:
- **[Feature]** — [what the barrier is, in user terms]. [Workaround, if any.]
  Expected fix: [date].

## How we test
[Automated testing with X; manual keyboard and screen reader testing with Y;
third-party audit by Z on DATE — say which of these actually happened.]

## What we've done
[Concrete measures: semantic HTML, alt text on images, keyboard-operable navigation,
visible focus indicators, contrast targets, captions on video, accessible forms.]

## Compatibility
This site is designed to work with current versions of [browsers] and with [screen
readers tested]. [Note anything known not to work.]

## If something doesn't work for you
[Name or role] — [email] — [phone].
We aim to respond within [N] business days.
If any part of this site prevents you from [booking / ordering / contacting us],
call [phone] and we will help you complete it directly.

## Formal complaints
[If applicable: applicable law and escalation route.]
```

---

## What the scanner catches, and what it can't

`scan_site.py --a11y-only` performs static HTML analysis. It reliably finds:

- Images with no `alt` attribute, and decorative images that should have `alt=""`
- Form inputs with no associated `<label>`, `aria-label`, or `aria-labelledby`
- Missing `lang` attribute on `<html>`
- Missing or empty `<title>`
- Links and buttons with no accessible name (icon-only controls are the usual culprit)
- Skipped heading levels, multiple or missing `<h1>`
- `<iframe>` without `title`
- Positive `tabindex` values
- `user-scalable=no` or `maximum-scale=1` in the viewport meta (blocks zoom — a direct
  1.4.4 failure and very common on small-business templates)
- Absence of a skip link
- Absence of landmark elements (`<main>`, `<nav>`, `<header>`, `<footer>`)
- `<table>` without `<th>` or scope, used for data
- `autoplay` media
- Accessibility overlay scripts
- Low-contrast pairs where both colors are declared inline or in a simple stylesheet rule

It **cannot** determine: whether alt text is meaningful (`alt="image1.jpg"` passes a
presence check and fails a human), computed contrast in composed layouts, focus order and
visible focus, keyboard traps, whether custom widgets announce state, video captions
quality, whether error messages are programmatically associated, or anything behind a
login or requiring interaction.

Automated tools catch roughly a third of WCAG issues. Say that when reporting — inflating
what a scan proves is how the overlay industry got its reputation.

---

## Manual checks worth doing by hand

Ten minutes of these produce better findings than any scanner. Do them on the homepage and
the site's key conversion path (booking form, checkout, contact form).

1. **Unplug the mouse.** Tab through the whole page. Can you reach and operate everything?
   Can you always see where you are? Can you get *out* of the menu, modal, or carousel?
2. **Zoom to 200%** (and 400% at 1280px width). Does content reflow or does it clip?
3. **Complete the money path with the keyboard alone** — book the appointment, add to cart,
   submit the quote request. This is the finding that matters most, in BUILD and AUDIT
   alike: if a customer can't buy, that's revenue, not just compliance.
4. **Trigger a form error.** Is the message announced and tied to the field, or just red
   text?
5. **Look at the focus indicator.** Many themes remove it with `outline: none`.
6. **Check the images that carry information** — a menu as a JPEG, hours in a graphic,
   a price list as an image. Extremely common in restaurants and salons, and a total
   blocker.
7. **Play a video.** Captions? Autoplay with sound?
8. **Read the link text out of context.** Ten "Read more" links tell a screen reader user
   nothing.

---

## The small-business failure list

Ranked by how often it appears on real sites, and how much it hurts:

| Issue | WCAG | Why it matters here |
|---|---|---|
| Text baked into images (menus, hours, price lists, flyers) | 1.4.5, 1.1.1 | Completely invisible to screen readers; also unsearchable |
| Contact/booking form inputs with placeholder text instead of labels | 3.3.2, 4.1.2 | Placeholder vanishes on focus; blocks completion |
| Icon-only buttons (phone, cart, hamburger, social) with no accessible name | 4.1.2 | Announced as "button", unusable |
| Carousel/slider with no pause and no keyboard access | 2.2.2, 2.1.1 | Very common in page-builder themes |
| Low-contrast light-gray body text or on-image text | 1.4.3 | The most-cited automated finding |
| `user-scalable=no` in the viewport meta | 1.4.4 | Blocks zoom on mobile entirely |
| PDF menus and forms with no HTML alternative | 1.1.1 et al. | Untagged PDFs are usually inaccessible |
| Third-party booking iframe that isn't accessible | all | The business doesn't control it — but is still liable. Provide a phone alternative and pressure the vendor |
| Missing visible focus indicator | 2.4.7 | Theme CSS removes it |
| Auto-playing background video with sound | 1.4.2 | |
| No skip link past a large nav | 2.4.1 | |
| Missing `lang` | 3.1.1 | One-line fix |

The third-party-iframe case deserves a note in the statement itself: name it as a known
limitation and give the alternative access route. That is both honest and, practically, the
best available answer.

---

## Writing the remediation roadmap

Output alongside the statement, ordered by **user impact**, not by ease. Structure each
item as: what's broken → who it blocks → the fix → effort → target date.

Group into:
- **Blockers** — something a disabled user cannot do at all. Fix first, always.
- **Barriers** — usable but painful.
- **Polish** — technically nonconformant, low real-world impact.

Then keep the statement's "known limitations" section in sync with the blockers and
barriers. When an item is fixed, both documents update. Note in `IMPLEMENTATION.md` that
the statement needs a review date.

---

## Overlays

If the scan finds accessiBe, UserWay, AudioEye, EqualWeb, Max Access, or similar, say
plainly what it is: a JavaScript widget that overlays the page. It does not change the
underlying HTML that assistive technology reads, so the failures below it remain. In 2025,
1,416 businesses that had installed an overlay were sued anyway. Many overlays also set
their own cookies and profile visitors, which then has to be disclosed in the privacy
policy.

Say this factually, without dunking on the client for buying one — they were usually sold
it as a compliance product. Frame it as: it doesn't remove the underlying issues, here's
what does, and here's the disclosure it now requires.
