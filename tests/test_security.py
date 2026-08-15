"""Security tests.

The scanner takes URLs from a file that someone else may have written, and the
report renderer takes text straight off third-party websites. Both are trust
boundaries, and both had holes.
"""

import re

import build_pages as bp
import pytest
import scan_site as ss


# --------------------------------------------------------------------------
# SSRF and local file disclosure
# --------------------------------------------------------------------------
@pytest.mark.parametrize("url", [
    "file:///etc/passwd",
    "file://localhost/etc/hosts",
    "ftp://example.com/x",
    "gopher://example.com/",
    "//example.com/x",
])
def test_non_http_schemes_are_refused(url):
    """REGRESSION: urllib happily opens file:// URLs, so a batch list from a
    third party was an arbitrary local file read whose contents landed in
    scan.json and then in a shareable HTML report."""
    with pytest.raises(ss.UnsafeURL):
        ss.validate_url(url)


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/admin",
    "http://localhost:8080/",
    "http://169.254.169.254/latest/meta-data/",  # cloud instance metadata
    "http://[::1]/",
    "http://0.0.0.0/",
])
def test_private_and_loopback_addresses_are_refused(url):
    """Without this the scanner is an SSRF probe into whatever network it runs on."""
    with pytest.raises(ss.UnsafeURL):
        ss.validate_url(url)


def test_private_addresses_allowed_only_with_explicit_opt_in():
    ss.validate_url("http://127.0.0.1/", allow_private=True)  # must not raise


def test_fetcher_records_rather_than_raises_on_unsafe_url():
    """A bad entry in a batch file should be reported, not crash the run."""
    f = ss.Fetcher(delay=0, respect_robots=False)
    assert f.get("file:///etc/hosts") is None
    assert any("refusing to fetch scheme" in e for e in f.errors)


def test_redirect_handler_revalidates():
    """An open redirect on a public host is otherwise a bypass of the IP check."""
    handler = ss.SafeRedirectHandler(allow_private=False)
    with pytest.raises(ss.UnsafeURL):
        handler.redirect_request(None, None, 302, "Found", {}, "http://127.0.0.1/")


# --------------------------------------------------------------------------
# Resource exhaustion
# --------------------------------------------------------------------------
def test_decompression_is_bounded():
    """REGRESSION: a 4 MB gzip bomb from a hostile server expanded without limit
    and took the process out."""
    import zlib
    bomb = zlib.compressobj(9, zlib.DEFLATED, 16 + zlib.MAX_WBITS)
    payload = bomb.compress(b"A" * 200_000_000) + bomb.flush()
    assert len(payload) < 1_000_000, "test payload should be small when compressed"
    out = ss._decompress(payload, "gzip")
    assert len(out) <= ss.MAX_DECOMPRESSED


def test_decompress_passthrough_for_uncompressed():
    assert ss._decompress(b"<html>", "") == b"<html>"


def test_decompress_tolerates_corrupt_stream():
    assert ss._decompress(b"not gzip at all", "gzip") == b"not gzip at all"


# --------------------------------------------------------------------------
# Output injection
# --------------------------------------------------------------------------
def test_report_escapes_scanned_content():
    """Findings quote text from a third-party site verbatim."""
    scan = {
        "host": "<img src=x onerror=alert(1)>",
        "score": {"total": 10, "band": "Critical"},
        "findings": [{"severity": "critical", "title": "<script>alert(1)</script>",
                      "what_we_found": "\"><script>bad()</script>",
                      "why_it_matters": "y", "what_fixes_it": "z"}],
        "accessibility": {"issues": [], "coverage_note": "<b>note</b>"},
        "third_parties": [{"vendor": "<svg onload=alert(1)>", "category": "c",
                           "purpose": "p", "data_received": "d"}],
        "pages_scanned": ["<script>x</script>"],
    }
    html = bp.audit_html(scan, bp.read_template("audit-report.html"))
    # The payloads must survive only as inert text, never as parsable markup.
    assert "<script>alert(1)</script>" not in html
    assert "<img src=x" not in html
    assert "<svg onload" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_report_tokens_in_scanned_content_are_not_substituted():
    """REGRESSION: sequential replacement let a site whose policy mentioned a
    template token inject rendered markup into the report."""
    scan = {
        "host": "x", "score": {},
        "findings": [{"severity": "low", "title": "{{THIRD_PARTIES}}",
                      "what_we_found": "{{A11Y}}", "why_it_matters": "y",
                      "what_fixes_it": "z"}],
        "accessibility": {"issues": [], "coverage_note": ""},
        "third_parties": [], "pages_scanned": [],
    }
    html = bp.audit_html(scan, bp.read_template("audit-report.html"))
    assert "{{THIRD_PARTIES}}" in html  # rendered as literal text
    assert html.count("No third-party tools detected") == 1


def test_severity_class_cannot_break_out_of_the_attribute():
    scan = {
        "host": "x", "score": {},
        "findings": [{"severity": 'low" onmouseover="alert(1)', "title": "t",
                      "what_we_found": "w", "why_it_matters": "y", "what_fixes_it": "z"}],
        "accessibility": {"issues": [], "coverage_note": ""},
        "third_parties": [], "pages_scanned": [],
    }
    html = bp.audit_html(scan, bp.read_template("audit-report.html"))
    assert "onmouseover" not in html.split("<footer")[0].replace("&quot;", "")


def test_generated_pages_have_no_unfilled_tokens(tmp_path):
    (tmp_path / "privacy-policy.md").write_text(
        "# Privacy Policy\n\nLast updated: August 1, 2026\n\n## A\ntext\n", encoding="utf-8")
    assert bp.main([str(tmp_path)]) == 0
    html = (tmp_path / "privacy-policy.html").read_text(encoding="utf-8")
    assert "{{" not in html


def test_theme_json_cannot_inject_css(tmp_path):
    """scan.json is machine-written, but it describes a third-party site."""
    (tmp_path / "terms-of-service.md").write_text("# Terms\n\ntext\n", encoding="utf-8")
    theme = tmp_path / "scan.json"
    theme.write_text(
        '{"theme": {"palette": ["#000000; } body { display: none } .x{"],'
        ' "fonts": ["x; } body { display:none } .y{"]}}', encoding="utf-8")
    assert bp.main([str(tmp_path), "--theme", str(theme)]) == 0
    html = (tmp_path / "terms-of-service.html").read_text(encoding="utf-8")
    # The template's own print stylesheet legitimately contains display:none, so
    # assert on the injected payload specifically.
    assert "body { display" not in html
    assert ".y{" not in html and ".x{" not in html


def test_audit_report_has_no_unfilled_tokens(tmp_path):
    """REGRESSION: the token regex excluded digits, so {{A11Y}} and {{A11Y_NOTE}}
    rendered literally into every report. The existing token test only covered
    legal pages, so nothing caught it."""
    scan = {
        "host": "example.test", "scanned_at": "2026-08-15T00:00:00",
        "score": ss.score({"legal_pages": [], "accessibility": {}, "third_parties": [],
                           "findings": []}),
        "findings": [{"severity": "high", "title": "t", "what_we_found": "w",
                      "why_it_matters": "y", "what_fixes_it": "z"}],
        "accessibility": {"issues": [{"severity": "serious", "wcag": "1.1.1",
                                      "code": "img-alt", "message": "m"}],
                          "coverage_note": "static analysis only"},
        "third_parties": [{"vendor": "V", "category": "analytics", "purpose": "p",
                           "data_received": "d"}],
        "pages_scanned": ["https://example.test/"],
    }
    html = bp.audit_html(scan, bp.read_template("audit-report.html"))
    assert "{{" not in html, f"unfilled: {set(re.findall(r'{{[A-Z0-9_]+}}', html))}"
    assert "static analysis only" in html
    assert "img-alt" in html


def test_every_template_token_is_supplied():
    """Any token added to a template must be filled by the renderer, or it ships
    as literal braces in front of a client."""
    for name, render in (
        ("audit-report.html", lambda t: bp.audit_html(
            {"host": "x", "score": {}, "findings": [], "pages_scanned": [],
             "accessibility": {"issues": [], "coverage_note": ""}, "third_parties": []}, t)),
    ):
        template = bp.read_template(name)
        declared = set(re.findall(r"\{\{([A-Z0-9_]+)\}\}", template))
        remaining = set(re.findall(r"\{\{([A-Z0-9_]+)\}\}", render(template)))
        assert not remaining, f"{name} leaves {remaining} unfilled (declares {declared})"
