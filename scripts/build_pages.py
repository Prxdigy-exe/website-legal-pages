#!/usr/bin/env python3
"""
build_pages.py - render legal Markdown into drop-in HTML, and render audit reports.

Standard library only, so it runs anywhere Python 3.9+ does. No Markdown dependency:
the renderer covers the subset legal documents actually use (headings, paragraphs,
nested lists, GFM tables, blockquotes, rules, bold/italic/code/links) plus two
extras - `[[NEEDS INPUT: ...]]` markers and a `:::summary ... :::` block for the
layered "short version".

Usage
-----
  build_pages.py ./legal                              # render every .md in ./legal
  build_pages.py ./legal --theme ./legal/scan.json    # brand colours and fonts
  build_pages.py ./legal --site "Maple Street Dental" --lang en-US
  build_pages.py --audit ./audit/scan.json --out ./audit/report.html

Output for each `foo.md` is `foo.html` alongside it.

Exit codes: 0 ok, 1 nothing to do, 2 bad arguments.
"""

from __future__ import annotations

import argparse
import html as html_mod
import json
import os
import re
import sys
import time

__version__ = "1.1.0"

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, "..", "assets"))

DEFAULT_FONT_BODY = ('-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, '
                     '"Helvetica Neue", Arial, sans-serif')
DEFAULT_ACCENT = "#1a56b8"
DEFAULT_ACCENT_DARK = "#7aa7f0"

PAGE_TITLES = {
    "privacy-policy": "Privacy Policy",
    "terms-of-service": "Terms of Service",
    "terms-of-use": "Terms of Use",
    "accessibility-statement": "Accessibility Statement",
    "cookie-policy": "Cookie Policy",
    "refund-policy": "Refund and Cancellation Policy",
    "dmca-policy": "Copyright and DMCA Policy",
    "disclaimer": "Disclaimer",
}

# Files that are working notes for the operator, not publishable pages.
SKIP_FILES = {"implementation.md", "readme.md", "notes.md", "client-profile.md"}


# ==========================================================================
# Inline Markdown
# ==========================================================================
# Rendering happens in passes, and a naive pass order corrupts output: an
# autolink pass running after the link pass will happily rewrite the href of an
# anchor it just created, producing nested <a> tags. Every construct that
# produces final HTML is therefore parked in a numbered slot and restored at the
# end, so later passes only ever see plain text.
SLOT_OPEN, SLOT_CLOSE = "\x00", "\x01"
_SLOT_RE = re.compile(r"\x00(\d+)\x01")

# [text](url) or [text](<url> "title"). URL may not contain whitespace or
# unbalanced parens; a single level of nested parens is tolerated because real
# URLs (Wikipedia, docs anchors) contain them.
_LINK_RE = re.compile(
    r"\[([^\]]*)\]\(\s*<?((?:[^()\s<>]|\([^()\s<>]*\))+)>?(?:\s+\"[^\"]*\")?\s*\)")
_BARE_URL_RE = re.compile(r"(?<![\w@/=\"'])(https?://[^\s<>\"'\)\]]+[^\s<>\"'\)\].,;:!?])")
_CODE_RE = re.compile(r"`([^`\n]+)`")
_NEEDS_INPUT_RE = re.compile(r"\[\[NEEDS INPUT:\s*([^\]]+)\]\]", re.I)
_STRONG_RE = re.compile(r"\*\*(?=\S)([^*]+?)(?<=\S)\*\*")
_EM_RE = re.compile(r"(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])")

# Schemes that can execute script or smuggle content when a generated page is
# opened from disk. Everything else (relative paths, fragments, http, https,
# mailto, tel) is allowed through.
_BLOCKED_SCHEME_RE = re.compile(
    r"^\s*(?:javascript|data|vbscript|file|blob|about)\s*:", re.I)


def safe_href(url: str) -> str:
    """Neutralise hrefs that could execute script.

    Control characters are stripped first: `java\\tscript:alert(1)` is treated as
    a live URL by browsers but slips past a naive prefix check.
    """
    # Percent-encoded control characters are decoded by browsers before the
    # scheme is parsed, so `%09javascript:` has to be caught too.
    decoded = re.sub(r"%0[09adAD]|%2[0eE]", "", url)
    cleaned = re.sub(r"[\x00-\x20\x7f]", "", decoded)
    if _BLOCKED_SCHEME_RE.match(cleaned):
        return "#unsafe-link-removed"
    return url.strip()


def attr(value: str) -> str:
    return html_mod.escape(value, quote=True)


def inline(text: str) -> str:
    """Render inline Markdown to HTML. Input is treated as untrusted."""
    slots: list[str] = []

    def stash(rendered: str) -> str:
        slots.append(rendered)
        return f"{SLOT_OPEN}{len(slots) - 1}{SLOT_CLOSE}"

    # Strip our own sentinels so document text cannot forge a slot reference.
    out = html_mod.escape(text.replace(SLOT_OPEN, "").replace(SLOT_CLOSE, ""), quote=False)

    # Code spans first: nothing inside them is markup.
    out = _CODE_RE.sub(lambda m: stash(f"<code>{m.group(1)}</code>"), out)
    out = _NEEDS_INPUT_RE.sub(
        lambda m: stash(f'<span class="needs-input">NEEDS INPUT: {m.group(1)}</span>'), out)
    out = _LINK_RE.sub(
        lambda m: stash(f'<a href="{attr(safe_href(m.group(2)))}">{m.group(1)}</a>'), out)
    # Only now are bare URLs safe to linkify - real links are already parked.
    out = _BARE_URL_RE.sub(
        lambda m: stash(f'<a href="{attr(safe_href(m.group(1)))}">{m.group(1)}</a>'), out)
    out = _STRONG_RE.sub(r"<strong>\1</strong>", out)
    out = _EM_RE.sub(r"<em>\1</em>", out)

    # Slots can nest (a link containing a code span), so restore until stable.
    for _ in range(6):
        out, n = _SLOT_RE.subn(lambda m: slots[int(m.group(1))], out)
        if not n:
            break
    return out


# ==========================================================================
# Block Markdown
# ==========================================================================
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_RULE_RE = re.compile(r"^(-{3,}|\*{3,}|_{3,})$")
_LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
_TABLE_DIVIDER_RE = re.compile(r"^\s*\|?[\s:|-]+\|[\s:|-]*$")
_BLOCK_START_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+|^#{1,6}\s|^\||^>|^:::|^(?:-{3,}|\*{3,}|_{3,})$")


def slug(text: str, taken: set[str] | None = None) -> str:
    s = re.sub(r"<[^>]+>", "", text).lower()
    s = re.sub(r"[^a-z0-9\s-]", "", s)
    base = re.sub(r"\s+", "-", s.strip())[:60] or "section"
    if taken is None:
        return base
    candidate, i = base, 2
    while candidate in taken:
        candidate = f"{base}-{i}"
        i += 1
    taken.add(candidate)
    return candidate


def render_table(block: list[str]) -> str:
    def cells(row: str) -> list[str]:
        # Split on unescaped pipes, then unescape.
        return [c.strip().replace(r"\|", "|")
                for c in re.split(r"(?<!\\)\|", row.strip().strip("|"))]

    rows = [cells(r) for r in block]
    if len(rows) < 2:
        return ""
    has_divider = bool(_TABLE_DIVIDER_RE.match(block[1]))
    head, body = rows[0], (rows[2:] if has_divider else rows[1:])
    width = len(head)
    parts = ['<div class="table-scroll"><table><thead><tr>']
    parts += [f'<th scope="col">{inline(c)}</th>' for c in head]
    parts.append("</tr></thead><tbody>")
    for r in body:
        r = (r + [""] * width)[:width]  # keep every row the width of the header
        parts.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
    parts.append("</tbody></table></div>")
    return "".join(parts)


def markdown(md: str, taken: set[str] | None = None) -> tuple[str, list[tuple[str, str]], str | None]:
    """Render a Markdown document.

    Returns (html, [(anchor_id, h2_text)], leading h1 if the file opened with one).
    """
    if taken is None:
        taken = set()
    lines = md.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[str] = []
    toc: list[tuple[str, str]] = []
    doc_title: str | None = None
    i, n = 0, len(lines)
    list_stack: list[str] = []
    owes_li: list[bool] = []

    def close_lists(target: int = 0) -> None:
        while len(list_stack) > target:
            out.append(f"</{list_stack.pop()}>")
            if owes_li.pop():
                out.append("</li>")

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            close_lists()
            i += 1
            continue

        if stripped.startswith(":::"):
            close_lists()
            label = stripped[3:].strip() or "summary"
            block: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith(":::"):
                block.append(lines[i])
                i += 1
            i += 1  # consume the closing fence
            inner, _, _ = markdown("\n".join(block), taken)
            out.append(f'<aside class="summary" aria-label="{attr(label.title())}">{inner}</aside>')
            continue

        m = _HEADING_RE.match(stripped)
        if m:
            close_lists()
            level, text = len(m.group(1)), m.group(2).strip().rstrip("#").strip()
            if level == 1 and doc_title is None and not out:
                doc_title = text
                i += 1
                continue
            hid = slug(text, taken)
            if level == 2:
                toc.append((hid, text))
            out.append(f'<h{level} id="{hid}">{inline(text)}</h{level}>')
            i += 1
            continue

        if _RULE_RE.match(stripped):
            close_lists()
            out.append("<hr>")
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < n and _TABLE_DIVIDER_RE.match(lines[i + 1]):
            close_lists()
            block = []
            while i < n and lines[i].strip().startswith("|"):
                block.append(lines[i])
                i += 1
            out.append(render_table(block))
            continue

        if stripped.startswith(">"):
            close_lists()
            block = []
            while i < n and lines[i].strip().startswith(">"):
                block.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            inner, _, _ = markdown("\n".join(block), taken)
            out.append(f"<blockquote>{inner}</blockquote>")
            continue

        lm = _LIST_RE.match(line)
        if lm:
            kind = "ul" if lm.group(2) in "-*+" else "ol"
            depth = 1 + len(lm.group(1).expandtabs(4)) // 2
            depth = min(depth, len(list_stack) + 1)  # never jump more than one level

            close_lists(depth)
            if len(list_stack) < depth:
                # A nested list belongs *inside* the preceding <li>; `<ul>` as a
                # direct child of `<ul>` is invalid HTML and fails validators.
                nested = bool(out) and out[-1].endswith("</li>")
                if nested:
                    out[-1] = out[-1][: -len("</li>")]
                out.append(f"<{kind}>")
                list_stack.append(kind)
                owes_li.append(nested)
            elif list_stack and list_stack[-1] != kind:
                out.append(f"</{list_stack.pop()}>")
                owed = owes_li.pop()
                out.append(f"<{kind}>")
                list_stack.append(kind)
                owes_li.append(owed)
            out.append(f"<li>{inline(lm.group(3).strip())}</li>")
            i += 1
            continue

        close_lists()
        para: list[str] = []
        while i < n and lines[i].strip() and not _BLOCK_START_RE.match(lines[i]):
            para.append(lines[i].strip())
            i += 1
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
        else:
            # Defensive: guarantees forward progress even if a line both is
            # non-empty and matches a block start we did not handle above.
            out.append(f"<p>{inline(stripped)}</p>")
            i += 1

    close_lists()
    return "\n".join(out), toc, doc_title


# ==========================================================================
# Theme
# ==========================================================================
GENERIC_FAMILIES = {"serif", "sans-serif", "monospace", "cursive", "fantasy",
                    "system-ui", "ui-sans-serif", "ui-serif", "ui-monospace",
                    "ui-rounded", "math", "emoji", "fangsong"}
_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def luminance(hexcolor: str) -> float:
    h = hexcolor.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return 0.5

    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def lighten(hexcolor: str, amount: float) -> str:
    h = hexcolor.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    except ValueError:
        return DEFAULT_ACCENT_DARK
    rgb = [round(c + (255 - c) * amount) for c in rgb]
    return "#" + "".join(f"{c:02x}" for c in rgb)


def normalise_stack(stack: str) -> str:
    """Quote multi-word family names and guarantee a generic fallback."""
    tokens: list[str] = []
    for raw in stack.split(","):
        tok = raw.strip().strip("\"'").strip()
        if not tok or '"' in tok or ";" in tok or "{" in tok:
            continue  # never let scanned CSS break out of the declaration
        if tok.lower() in GENERIC_FAMILIES or re.fullmatch(r"-?[A-Za-z_][\w-]*", tok):
            tokens.append(tok)
        else:
            tokens.append(f'"{tok}"')
    if not tokens:
        return ""
    if tokens[-1].strip('"').lower() not in GENERIC_FAMILIES:
        tokens.append(DEFAULT_FONT_BODY)
    return ", ".join(tokens)


def pick_theme(scan: dict | None) -> dict:
    theme = {
        "accent": DEFAULT_ACCENT,
        "accent_dark": DEFAULT_ACCENT_DARK,
        "accent_ink": "#ffffff",
        "font_body": DEFAULT_FONT_BODY,
        "font_head": DEFAULT_FONT_BODY,
    }
    if not isinstance(scan, dict):
        return theme
    t = scan.get("theme") or {}
    if not isinstance(t, dict):
        return theme

    candidates = []
    if t.get("theme_color"):
        candidates.append(t["theme_color"])
    candidates += [c for c in (t.get("palette") or []) if isinstance(c, str)]
    for c in candidates:
        if not isinstance(c, str) or not _HEX_RE.match(c.strip()):
            continue
        c = c.strip()
        # The accent is used for link text on a white background, so it has to
        # clear 4.5:1 itself - inheriting an inaccessible brand colour would
        # make the legal pages fail the standard they describe.
        if contrast(c, "#ffffff") >= 4.5:
            theme["accent"] = c
            theme["accent_dark"] = lighten(c, 0.55)
            break

    fonts = [normalise_stack(f) for f in (t.get("fonts") or []) if isinstance(f, str) and f]
    fonts = [f for f in fonts if f]
    if fonts:
        theme["font_body"] = fonts[0]
        theme["font_head"] = fonts[1] if len(fonts) > 1 else fonts[0]
    return theme


# ==========================================================================
# Templating
# ==========================================================================
# Digits are part of a token name: {{A11Y}} and {{A11Y_NOTE}} silently survived
# into rendered reports when this was [A-Z_]+ only.
_TOKEN_RE = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def fill(template: str, values: dict[str, str]) -> str:
    """Single-pass token substitution.

    Sequential str.replace calls let substituted content be re-scanned by later
    passes, so a scanned site whose policy text contains a literal token could
    inject markup into the report. One pass makes that impossible.
    """
    return _TOKEN_RE.sub(lambda m: values.get(m.group(1), m.group(0)), template)


def read_template(name: str) -> str:
    path = os.path.join(ASSETS, name)
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError as e:
        raise SystemExit(f"cannot read template {path}: {e}\n"
                         "Is the skill directory intact? Expected assets/ beside "
                         "scripts/.") from e


# ==========================================================================
# Page rendering
# ==========================================================================
_UPDATED_RE = re.compile(r"last\s+(?:updated|revised|reviewed)\s*[:\-]?\s*([^\n<]{3,40})", re.I)
# Split a page title on separators that are genuinely delimiters. A bare hyphen
# is excluded because "Jean-Luc's Bakery" is one name, not two.
_TITLE_SPLIT_RE = re.compile(r"\s*[|·]\s*|\s+[-–—]\s+")


def today() -> str:
    # %-d is not portable to Windows; build the day number by hand.
    t = time.localtime()
    return f"{time.strftime('%B', t)} {t.tm_mday}, {t.tm_year}"


def render_page(md_path: str, template: str, theme: dict, site: str, lang: str,
                siblings: list[str], footer_note: str) -> str:
    with open(md_path, encoding="utf-8") as fh:
        raw = fh.read()
    body, toc, doc_title = markdown(raw)
    stem = os.path.splitext(os.path.basename(md_path))[0]
    title = doc_title or PAGE_TITLES.get(stem, stem.replace("-", " ").title())

    m = _UPDATED_RE.search(raw)
    updated = m.group(1).strip().rstrip(".") if m else today()

    toc_html = ""
    if len(toc) >= 4:
        items = "".join(f'<li><a href="#{attr(i)}">{html_mod.escape(t)}</a></li>' for i, t in toc)
        toc_html = ('<nav class="toc" aria-labelledby="toc-h">'
                    f'<h2 id="toc-h">On this page</h2><ol>{items}</ol></nav>')

    nav = []
    for s in siblings:
        s_stem = os.path.splitext(os.path.basename(s))[0]
        label = html_mod.escape(PAGE_TITLES.get(s_stem, s_stem.replace("-", " ").title()))
        if s_stem == stem:
            nav.append(f'<span aria-current="page"><strong>{label}</strong></span>')
        else:
            nav.append(f'<a href="{attr(s_stem)}.html">{label}</a>')

    return fill(template, {
        "LANG": attr(lang),
        "TITLE": html_mod.escape(title),
        "SITE_NAME": html_mod.escape(site),
        "UPDATED": html_mod.escape(updated),
        "TOC": toc_html,
        "CONTENT": body,
        "LEGAL_NAV": "\n      ".join(nav),
        "FOOTER_NOTE": html_mod.escape(footer_note),
        "ACCENT": theme["accent"],
        "ACCENT_DARK": theme["accent_dark"],
        "ACCENT_INK": theme["accent_ink"],
        "FONT_BODY": theme["font_body"],
        "FONT_HEAD": theme["font_head"],
    })


# ==========================================================================
# Audit report
# ==========================================================================
SEV_ORDER = {"critical": 0, "high": 1, "serious": 1, "medium": 2, "moderate": 2,
             "low": 3, "minor": 3, "note": 4}


def audit_html(scan: dict, template: str) -> str:
    """Render a scored scan as an HTML report.

    Everything drawn from `scan` originates on a third-party website, so it is
    escaped without exception.
    """
    def esc(x: object) -> str:
        return html_mod.escape(str(x), quote=True)

    site = scan.get("host") or scan.get("source_dir") or "the site"
    s = scan.get("score") or {}
    findings = sorted((scan.get("findings") or []),
                      key=lambda f: SEV_ORDER.get(str(f.get("severity", "low")), 9))
    a11y = scan.get("accessibility") or {}
    issues = sorted((a11y.get("issues") or []),
                    key=lambda i: SEV_ORDER.get(str(i.get("severity", "minor")), 9))

    cards = []
    for key, label in [("privacy", "Privacy"), ("terms", "Terms"),
                       ("accessibility", "Accessibility"),
                       ("consistency_hygiene", "Consistency")]:
        cards.append(f'<div class="card"><p class="num">{esc(s.get(key, 0))}<span>/25</span></p>'
                     f'<p class="lbl">{label}</p></div>')

    def severity_class(value: object) -> str:
        v = re.sub(r"[^a-z]", "", str(value).lower())
        return v if v in SEV_ORDER else "low"

    fh = []
    for f in findings:
        cls = severity_class(f.get("severity"))
        fh.append(
            f'<article class="finding sev-{cls}">'
            f'<h3><span class="pill">{esc(str(f.get("severity", "")).upper())}</span> '
            f'{esc(f.get("title", ""))}</h3>'
            f'<p><strong>What we found:</strong> {esc(f.get("what_we_found", ""))}</p>'
            f'<p><strong>Why it matters:</strong> {esc(f.get("why_it_matters", ""))}</p>'
            f'<p><strong>What fixes it:</strong> {esc(f.get("what_fixes_it", ""))}</p>'
            "</article>")
    if not fh:
        fh.append("<p>No consistency findings were generated. Review the raw scan before "
                  "concluding the site is clean.</p>")

    ah = []
    for issue in issues:
        detail = issue.get("detail")
        dtxt = ""
        if isinstance(detail, list) and detail:
            dtxt = "<ul>" + "".join(f"<li><code>{esc(d)}</code></li>" for d in detail[:6]) + "</ul>"
        elif isinstance(detail, str) and detail:
            dtxt = f"<p><code>{esc(detail)}</code></p>"
        ah.append(
            f'<article class="finding sev-{severity_class(issue.get("severity"))}">'
            f'<h3><span class="pill">{esc(str(issue.get("severity", "")).upper())}</span> '
            f'{esc(issue.get("message", ""))}</h3>'
            f'<p class="meta">WCAG {esc(issue.get("wcag", "-"))} · '
            f'<code>{esc(issue.get("code", ""))}</code></p>{dtxt}</article>')
    if not ah:
        ah.append("<p>No automated accessibility failures were detected on the pages scanned. "
                  "Manual keyboard and screen reader testing is still required.</p>")

    tp = [v for v in (scan.get("third_parties") or []) if isinstance(v, dict)]
    rows = "".join(
        f"<tr><td>{esc(v.get('vendor', ''))}</td><td>{esc(v.get('category', ''))}</td>"
        f"<td>{esc(v.get('purpose', ''))}</td><td>{esc(v.get('data_received', ''))}</td></tr>"
        for v in tp)
    tp_table = (
        '<div class="table-scroll"><table><caption>Third-party tools detected on the pages '
        'scanned</caption><thead><tr><th scope="col">Tool</th><th scope="col">Category</th>'
        '<th scope="col">Purpose</th><th scope="col">Data it receives</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div>") if rows else "<p>No third-party tools detected.</p>"

    # Publishing the rubric alongside the number is the honest answer to a score
    # that looks more precise than it is: the reader can see what produced it.
    rubric = s.get("rubric") or {}
    rubric_html = ("<dl>" + "".join(
        f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in rubric.items()) + "</dl>"
    ) if rubric else ""
    bands = s.get("bands") or {}
    if bands:
        rubric_html += ("<dl><dt>Bands</dt><dd>" + esc(" · ".join(
            f"{k} {v}" for k, v in bands.items())) + "</dd></dl>")

    return fill(template, {
        "SITE": esc(site),
        "DATE": esc(str(scan.get("scanned_at", ""))[:10]),
        "RUBRIC": rubric_html or "<p>Scoring detail unavailable for this scan.</p>",
        "PRECISION_NOTE": esc(s.get("precision_note", "")),
        "TOTAL": esc(s.get("total", "—")),
        "BAND": esc(s.get("band", "not scored")),
        "BAND_CLASS": re.sub(r"[^a-z-]", "", str(s.get("band", "")).lower().replace(" ", "-")),
        "CARDS": "\n".join(cards),
        "FINDINGS": "\n".join(fh),
        "A11Y": "\n".join(ah),
        "A11Y_NOTE": esc(a11y.get("coverage_note", "")),
        "THIRD_PARTIES": tp_table,
        "PAGES": "".join(f"<li><code>{esc(u)}</code></li>"
                         for u in (scan.get("pages_scanned") or [])[:20]) or "<li>—</li>",
        "HEADLINES": "".join(f"<li>{esc(f.get('title', ''))}</li>"
                             for f in findings[:3]) or "<li>—</li>",
    })


# ==========================================================================
def load_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError as e:
        raise SystemExit(f"no such file: {path}") from e
    except json.JSONDecodeError as e:
        raise SystemExit(f"{path} is not valid JSON (line {e.lineno}): {e.msg}\n"
                         "Regenerate it with scan_site.py.") from e
    except OSError as e:
        raise SystemExit(f"cannot read {path}: {e}") from e
    if not isinstance(data, dict):
        raise SystemExit(f"{path} should contain a JSON object, got {type(data).__name__}")
    if "sites" in data:
        raise SystemExit(f"{path} is a --batch result containing {len(data['sites'])} sites. "
                         "Re-scan a single site to render a report.")
    return data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="build_pages.py",
        description="Render legal Markdown into drop-in HTML, or render an audit report.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:\n"
               "  build_pages.py ./legal --theme ./legal/scan.json --site 'Maple Street Dental'\n"
               "  build_pages.py --audit ./audit/scan.json --out ./audit/report.html\n")
    ap.add_argument("directory", nargs="?", help="directory of .md legal documents")
    ap.add_argument("--theme", metavar="SCAN.JSON",
                    help="scan.json to pull brand colours and fonts from")
    ap.add_argument("--site", help="business name shown in the page header")
    ap.add_argument("--lang", default="en", help="html lang attribute (default: en)")
    ap.add_argument("--footer-note", default="", help="override the footer line")
    ap.add_argument("--audit", metavar="SCAN.JSON",
                    help="scored scan to render as an HTML report")
    ap.add_argument("--out", help="output path for --audit")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    if args.audit:
        scan = load_json(args.audit)
        if "findings" not in scan:
            print("warning: this scan has no findings; re-run scan_site.py with --audit "
                  "for a scored report.", file=sys.stderr)
        out_path = args.out or os.path.join(os.path.dirname(args.audit) or ".", "report.html")
        os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(audit_html(scan, read_template("audit-report.html")))
        print(f"wrote {out_path}", file=sys.stderr)
        return 0

    if not args.directory:
        ap.print_help()
        return 2
    if not os.path.isdir(args.directory):
        print(f"not a directory: {args.directory}", file=sys.stderr)
        return 2

    scan = None
    if args.theme:
        if os.path.exists(args.theme):
            scan = load_json(args.theme)
        else:
            print(f"warning: --theme {args.theme} not found; using default styling.",
                  file=sys.stderr)
    theme = pick_theme(scan)

    site = args.site or (scan or {}).get("title") or (scan or {}).get("host") or "This website"
    site = _TITLE_SPLIT_RE.split(str(site))[0].strip()[:60] or "This website"

    try:
        mds = sorted(f for f in os.listdir(args.directory)
                     if f.endswith(".md") and f.lower() not in SKIP_FILES)
    except OSError as e:
        print(f"cannot list {args.directory}: {e}", file=sys.stderr)
        return 2
    if not mds:
        print(f"no .md files to render in {args.directory} "
              f"(skipped: {', '.join(sorted(SKIP_FILES))})", file=sys.stderr)
        return 1

    template = read_template("page-template.html")
    footer = args.footer_note or (
        f"© {time.strftime('%Y')} {site}. These pages were drafted from this site's actual "
        "data practices. They are not legal advice.")

    failures = 0
    for f in mds:
        path = os.path.join(args.directory, f)
        out_path = os.path.join(args.directory, os.path.splitext(f)[0] + ".html")
        try:
            rendered = render_page(path, template, theme, site, args.lang, mds, footer)
            with open(out_path, "w", encoding="utf-8") as fh:
                fh.write(rendered)
        except OSError as e:
            print(f"failed: {f}: {e}", file=sys.stderr)
            failures += 1
            continue
        print(f"wrote {out_path}", file=sys.stderr)

    print(f"\naccent {theme['accent']} · body font {theme['font_body'][:48]}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
