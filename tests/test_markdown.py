"""Renderer tests.

Several of these encode bugs that shipped once and must not ship again; those
are marked REGRESSION with a note on what the failure looked like.
"""

import re

import pytest

import build_pages as bp


# --------------------------------------------------------------------------
# Inline
# --------------------------------------------------------------------------
def test_markdown_link_renders_once():
    """REGRESSION: the autolink pass ran after the link pass and rewrote hrefs
    it had just produced, emitting nested <a> tags. Every legal document links
    to vendor policies, so this corrupted essentially all real output."""
    out = bp.inline("See [our policy](https://example.com/privacy) now.")
    assert out.count("<a ") == 1
    assert 'href="https://example.com/privacy"' in out
    assert ">our policy</a>" in out
    assert "<a href=\"<a" not in out


def test_bare_url_is_linked():
    out = bp.inline("Write to https://example.com/help today")
    assert out == 'Write to <a href="https://example.com/help">https://example.com/help</a> today'


def test_trailing_punctuation_not_swallowed_into_url():
    out = bp.inline("See https://example.com/x.")
    assert 'href="https://example.com/x"' in out
    assert out.rstrip().endswith(".")


def test_javascript_url_is_neutralised():
    assert 'href="#unsafe-link-removed"' in bp.inline("[x](javascript:alert(1))")


@pytest.mark.parametrize("src", [
    "[x](java\tscript:alert(1))",
    "[x](  DATA:text/html,foo)",
    "[x](%09javascript:alert(1))",
    "[x](JaVaScRiPt:alert(1))",
    "[x](vbscript:msgbox)",
    "[x](file:///etc/passwd)",
])
def test_dangerous_schemes_never_produce_a_live_href(src):
    """Browsers strip control characters and are case-insensitive about schemes,
    so a naive startswith() check is bypassable. The invariant that matters is
    that no executable href reaches the rendered page - whether that is because
    the URL was rewritten or because no anchor was produced at all."""
    out = bp.inline(src)
    lowered = out.lower().replace("&#x9;", "").replace("\t", "")
    for scheme in ("javascript:", "data:", "vbscript:", "file:"):
        assert f'href="{scheme}' not in lowered


def test_relative_and_mailto_links_survive():
    for href in ("/privacy.html", "#section", "mailto:a@b.com", "tel:+15550100"):
        assert f'href="{href}"' in bp.inline(f"[x]({href})")


def test_html_in_source_is_escaped():
    assert "<script>" not in bp.inline("<script>alert(1)</script>")
    assert "&lt;script&gt;" in bp.inline("<script>alert(1)</script>")


def test_slot_sentinels_cannot_be_forged():
    """Document text containing our internal markers must not resolve to markup."""
    out = bp.inline("literal \x000\x01 marker and `code`")
    assert "<code>code</code>" in out
    assert out.count("<code>") == 1


def test_needs_input_marker():
    out = bp.inline("Registered in [[NEEDS INPUT: state]].")
    assert 'class="needs-input"' in out
    assert "NEEDS INPUT: state" in out


def test_emphasis_and_code():
    assert bp.inline("**bold**") == "<strong>bold</strong>"
    assert bp.inline("*em*") == "<em>em</em>"
    assert bp.inline("`x_y`") == "<code>x_y</code>"
    # Underscores inside words must not become emphasis.
    assert "<em>" not in bp.inline("field_name_here")


def test_link_containing_code_span():
    out = bp.inline("[the `terms` page](/terms.html)")
    assert '<a href="/terms.html">the <code>terms</code> page</a>' == out


# --------------------------------------------------------------------------
# Blocks
# --------------------------------------------------------------------------
def test_nested_lists_are_valid_html():
    """REGRESSION: nested lists were emitted as siblings (<ul><li></li><ul>...),
    which is invalid HTML5 and fails validators - awkward for a tool whose whole
    claim is that its output meets the standard it describes."""
    html, _, _ = bp.markdown("- one\n  - nested\n- two")
    assert "</li><ul>" in html.replace("\n", "") or "<li>one<ul>" in html.replace("\n", "")
    assert "</li>\n<ul>" not in html
    assert html.count("<ul>") == html.count("</ul>")
    assert html.count("<li>") == html.count("</li>")


def test_lists_are_balanced_under_mixed_types():
    html, _, _ = bp.markdown("1. a\n2. b\n\n- c\n- d")
    assert html.count("<ol>") == html.count("</ol>") == 1
    assert html.count("<ul>") == html.count("</ul>") == 1


def test_table_rows_padded_to_header_width():
    html, _, _ = bp.markdown("| A | B | C |\n|---|---|---|\n| 1 | 2 |\n")
    assert html.count('<th scope="col">') == 3
    assert html.count("<td>") == 3  # short row padded rather than producing a ragged table


def test_table_headers_have_scope():
    html, _, _ = bp.markdown("| A | B |\n|---|---|\n| 1 | 2 |")
    assert '<th scope="col">' in html


def test_heading_ids_are_unique():
    html, toc, _ = bp.markdown("## Contact\ntext\n\n## Contact\nmore")
    ids = re.findall(r'id="([^"]+)"', html)
    assert len(ids) == len(set(ids))
    assert len(toc) == 2


def test_leading_h1_becomes_title_not_body():
    html, _, title = bp.markdown("# Privacy Policy\n\nBody text.")
    assert title == "Privacy Policy"
    assert "<h1" not in html


def test_summary_fence():
    html, _, _ = bp.markdown(":::summary\nShort version.\n:::\n\nBody.")
    assert 'class="summary"' in html
    assert "Short version." in html


def test_unterminated_summary_fence_terminates():
    """A missing closing fence must not hang or drop the rest of the document."""
    html, _, _ = bp.markdown(":::summary\nno closing fence\nmore text")
    assert "no closing fence" in html


def test_blockquote():
    html, _, _ = bp.markdown("> quoted line")
    assert "<blockquote>" in html and "quoted line" in html


def test_empty_document():
    html, toc, title = bp.markdown("")
    assert html == "" and toc == [] and title is None


def test_markdown_terminates_on_pathological_input():
    """Guards the parser's forward-progress invariant."""
    for src in ("|||\n", ":::\n", ">\n", "-\n", "#\n", "   \n\n\n", "|a|\n|-|\n" * 50):
        bp.markdown(src)  # must return rather than loop


# --------------------------------------------------------------------------
# Templating and theme
# --------------------------------------------------------------------------
def test_template_fill_is_single_pass():
    """REGRESSION: sequential str.replace let scanned content that happened to
    contain a token get substituted on a later pass - injection from any site
    whose policy text mentioned a token name."""
    out = bp.fill("A{{ONE}}B{{TWO}}C", {"ONE": "{{TWO}}", "TWO": "x"})
    assert out == "A{{TWO}}Bxc".replace("c", "C")


def test_unknown_tokens_are_left_alone():
    assert bp.fill("{{NOPE}}", {"A": "1"}) == "{{NOPE}}"


def test_title_split_keeps_hyphenated_names():
    """REGRESSION: splitting on a bare hyphen truncated 'Jean-Luc's Bakery' to
    'Jean' in every page header."""
    split = lambda s: bp._TITLE_SPLIT_RE.split(s)[0].strip()  # noqa: E731
    assert split("Jean-Luc's Bakery | Portland") == "Jean-Luc's Bakery"
    assert split("Coca-Cola") == "Coca-Cola"
    assert split("Maple Street Dental - Family Care") == "Maple Street Dental"


def test_accent_must_pass_contrast():
    """The accent is link-text colour, so inheriting an inaccessible brand
    colour would make the legal pages fail the standard they describe."""
    theme = bp.pick_theme({"theme": {"palette": ["#f0f0f0", "#eeeeee"]}})
    assert theme["accent"] == bp.DEFAULT_ACCENT
    assert bp.contrast(theme["accent"], "#ffffff") >= 4.5


def test_accent_accepted_when_contrast_passes():
    theme = bp.pick_theme({"theme": {"theme_color": "#0f5c4a"}})
    assert theme["accent"] == "#0f5c4a"


def test_font_stack_quoting_and_fallback():
    assert bp.normalise_stack("'Source Sans 3', sans-serif") == '"Source Sans 3", sans-serif'
    assert bp.normalise_stack("Georgia").endswith("sans-serif")
    # CSS injection through a scanned font declaration must be dropped.
    assert "}" not in bp.normalise_stack('Evil"; } body { display:none; }')


def test_pick_theme_tolerates_garbage():
    for bad in (None, {}, {"theme": None}, {"theme": {"palette": [1, None]}},
                {"theme": {"fonts": [None, 3]}}):
        assert bp.pick_theme(bad)["accent"].startswith("#")
