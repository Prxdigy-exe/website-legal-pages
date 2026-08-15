"""Scanner tests: parsing, detection, accessibility checks, scoring.

No network access. Anything that would touch the wire is either exercised
against a local fixture or asserted to be refused before a socket is opened.
"""

import json
import os

import pytest

import scan_site as ss

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def page(html):
    return ss.parse_page(html)


# --------------------------------------------------------------------------
# Accessible names
# --------------------------------------------------------------------------
def test_image_link_has_accessible_name():
    """REGRESSION: alt text on a nested <img> was ignored, so every logo link
    was reported as unnamed. One confident false positive discredits a whole
    audit report sent to a stranger."""
    p = page('<a href="/"><img src="l.png" alt="Maple Dental home"></a>')
    assert p.links[0]["name"] == "Maple Dental home"
    issues = ss.a11y_check(p, "", "t", [])["issues"]
    assert not [i for i in issues if i["code"] == "control-name"]


def test_icon_span_with_aria_label_counts_as_name():
    p = page('<button><span aria-label="Open menu"></span></button>')
    assert p.links[0]["name"] == "Open menu"


def test_genuinely_unnamed_control_is_still_caught():
    p = page('<a href="/x"><img src="i.png" alt=""></a><button></button>')
    issues = ss.a11y_check(p, "", "t", [])["issues"]
    assert [i for i in issues if i["code"] == "control-name"]


def test_self_closing_tag_does_not_corrupt_stack():
    p = page('<div/><a href="/"><img alt="Home"/></a>')
    assert p.links[0]["name"] == "Home"


# --------------------------------------------------------------------------
# Accessibility checks
# --------------------------------------------------------------------------
def test_unlabeled_input_detected_and_labeled_input_is_not():
    bad = ss.a11y_check(page('<form><input name="email" placeholder="Email"></form>'), "", "t", [])
    assert [i for i in bad["issues"] if i["code"] == "input-label"]

    good = ss.a11y_check(
        page('<form><label for="e">Email</label><input id="e" name="email"></form>'), "", "t", [])
    assert not [i for i in good["issues"] if i["code"] == "input-label"]


def test_input_wrapped_in_label_is_not_flagged():
    p = page("<form><label>Email <input name=email></label></form>")
    assert not [i for i in ss.a11y_check(p, "", "t", [])["issues"] if i["code"] == "input-label"]


def test_zoom_blocking_viewport():
    p = page('<meta name="viewport" content="width=device-width, user-scalable=no">')
    assert [i for i in ss.a11y_check(p, "", "t", [])["issues"] if i["code"] == "zoom-blocked"]


def test_descriptive_alt_is_not_called_meaningless():
    """REGRESSION: 'Image of Mark Surman' was flagged as junk alt text because
    the pattern allowed any trailing words."""
    p = page('<img src="a.png" alt="Image of Mark Surman">')
    assert not [i for i in ss.a11y_check(p, "", "t", [])["issues"]
                if i["code"] == "img-alt-meaningless"]


def test_filename_alt_is_flagged():
    p = page('<img src="a.png" alt="IMG_2043.jpg"><img src="b.png" alt="image">')
    assert [i for i in ss.a11y_check(p, "", "t", [])["issues"]
            if i["code"] == "img-alt-meaningless"]


def test_skip_link_found_regardless_of_position():
    """REGRESSION: detection only looked at the first few links, so themes that
    place the skip link after the nav reported a false negative."""
    html = "".join(f'<a href="/p{i}">Page {i}</a>' for i in range(10))
    html += '<a href="#main">Skip to main content</a>'
    p = page(html)
    assert p.has_skip_link


def test_contrast_failure_detected():
    p = page("<style>.a{color:#999999;background-color:#ffffff}</style>")
    issues = ss.a11y_check(p, "", "t", [])["issues"]
    assert [i for i in issues if i["code"] == "contrast"]


def test_contrast_pass_not_flagged():
    p = page("<style>.a{color:#1a1a1a;background-color:#ffffff}</style>")
    assert not [i for i in ss.a11y_check(p, "", "t", [])["issues"] if i["code"] == "contrast"]


def test_heading_order_skip():
    p = page("<h1>A</h1><h3>B</h3>")
    assert [i for i in ss.a11y_check(p, "", "t", [])["issues"] if i["code"] == "heading-order"]


def test_coverage_note_is_always_present():
    """The report must never imply automated testing is sufficient."""
    result = ss.a11y_check(page("<html lang=en><title>x</title>"), "", "t", [])
    assert "third" in result["coverage_note"] and "manual" in result["coverage_note"].lower()


def test_a11y_check_on_empty_and_broken_html():
    for html in ("", "<html", "<<<>>>", "<div><span></div></span>"):
        assert "issues" in ss.a11y_check(page(html), html, "t", [])


# --------------------------------------------------------------------------
# Vendor detection
# --------------------------------------------------------------------------
def test_detects_advertising_and_analytics():
    html = ('<script src="https://connect.facebook.net/en_US/fbevents.js"></script>'
            '<script src="https://www.googletagmanager.com/gtag/js?id=G-ABCD123456"></script>')
    vendors = {v["vendor"]: v for v in ss.detect_vendors(html, page(html))}
    assert "Meta Pixel" in vendors
    assert vendors["Meta Pixel"]["category"] == "advertising"
    assert "Google Analytics 4" in vendors


def test_overlay_detected_as_finding_not_remedy():
    html = '<script src="https://acsbapp.com/apps/app/dist/js/app.js"></script>'
    vendors = ss.detect_vendors(html, page(html))
    assert any(v["category"] == "a11y-overlay" for v in vendors)
    note = [i for i in ss.a11y_check(page(html), html, "t", vendors)["issues"]
            if i["code"] == "overlay-present"]
    assert note and "do not change" in note[0]["message"]


def test_vendor_detection_is_deterministic():
    html = '<script src="https://js.stripe.com/v3"></script>'
    assert ss.detect_vendors(html, page(html)) == ss.detect_vendors(html, page(html))


# --------------------------------------------------------------------------
# Legal page analysis
# --------------------------------------------------------------------------
def _policy(body):
    return f"<html><body><h1>Privacy</h1>{body}</body></html>"


def test_vendor_disclosure_uses_full_text_not_excerpt():
    """REGRESSION: matching ran against a 1200-character excerpt, so a policy
    that properly disclosed a vendor in a later section was reported as hiding
    it - the most damaging error this tool can make."""
    filler = "<p>" + ("Filler about our practices. " * 80) + "</p>"
    html = _policy(filler + "<p>We use Google Analytics 4 to understand traffic.</p>")
    vendors = [{"vendor": "Google Analytics 4", "category": "analytics",
                "purpose": "", "data_received": ""}]
    rec = ss.analyse_legal_page("privacy", "u", html, ["maple"], vendors)
    assert rec["vendors_named"] == ["Google Analytics 4"]
    assert rec["vendors_missing"] == []


def test_undisclosed_vendor_is_reported():
    html = _policy("<p>We respect your privacy.</p>")
    vendors = [{"vendor": "Hotjar", "category": "session-recording",
                "purpose": "", "data_received": ""}]
    rec = ss.analyse_legal_page("privacy", "u", html, ["maple"], vendors)
    assert rec["vendors_missing"] == ["Hotjar"]


def test_category_labels_are_not_treated_as_vendor_names():
    """'Consent management platform' is a category, not a product; asserting a
    policy failed to name it would be nonsense."""
    html = _policy("<p>Nothing here.</p>")
    vendors = [{"vendor": "Consent management platform", "category": "cmp",
                "purpose": "", "data_received": ""}]
    rec = ss.analyse_legal_page("privacy", "u", html, ["maple"], vendors)
    assert rec["vendors_missing"] == []


def test_placeholder_and_foreign_company_detection():
    html = _policy("<p>Acme Widgets, Inc. respects your privacy. "
                   "Contact [Company Name] at info@example.com.</p>")
    rec = ss.analyse_legal_page("privacy", "u", html, ["maple"], [])
    assert rec["placeholders"]
    assert any("Acme" in n for n in rec["foreign_company_names"])


def test_gpc_phrase_does_not_look_like_a_company():
    """REGRESSION: 'Global Privacy Control' matched the '... Co' suffix pattern
    and was reported as a foreign company name."""
    html = _policy("<p>We honor Global Privacy Control signals.</p>")
    rec = ss.analyse_legal_page("privacy", "u", html, ["maple"], [])
    assert not rec["foreign_company_names"]


def test_last_updated_extraction_and_staleness():
    rec = ss.analyse_legal_page("privacy", "u", _policy("<p>Last updated: March 3, 2019</p>"),
                                ["maple"], [])
    assert rec["last_updated"] == "March 3, 2019"
    assert ss.staleness_years("March 3, 2019") > 5
    assert ss.staleness_years(None) is None
    assert ss.staleness_years("not a date at all") is None


def test_shipping_nav_link_is_not_a_legal_page():
    """REGRESSION: the pattern matched bare 'shipping' and 'returns', inventing
    a refund policy out of ordinary storefront navigation."""
    p = page('<a href="/shipping">Free shipping</a><a href="/returns">Returns</a>')
    assert "refund" not in ss.find_legal_links(p, "https://x.test/")
    p2 = page('<a href="/refund-policy">Refund Policy</a>')
    assert "refund" in ss.find_legal_links(p2, "https://x.test/")


# --------------------------------------------------------------------------
# Findings and scoring
# --------------------------------------------------------------------------
def test_no_sale_claim_with_pixel_is_critical():
    html = _policy("<p>We do not sell or share your personal information.</p>"
                   "<p>Last updated: January 5, 2026</p>")
    vendors = [{"vendor": "Meta Pixel", "category": "advertising", "purpose": "",
                "data_received": ""}]
    rec = ss.analyse_legal_page("privacy", "u", html, ["maple"], vendors)
    findings = ss.consistency_findings(
        {"third_parties": vendors, "legal_pages": [rec], "accessibility": {"blocking": []}})
    critical = [f for f in findings if f["severity"] == "critical"]
    assert critical and "sell or share" in critical[0]["what_we_found"].lower()


def test_missing_privacy_policy_is_critical():
    findings = ss.consistency_findings(
        {"third_parties": [], "legal_pages": [], "accessibility": {"blocking": []}})
    assert any(f["severity"] == "critical" and "privacy" in f["title"].lower() for f in findings)


def test_conformance_claim_contradicted_by_failures():
    html = ("<html><body><h1>Accessibility</h1>"
            "<p>This site is fully conformant with WCAG 2.1 Level AA.</p></body></html>")
    rec = ss.analyse_legal_page("accessibility", "u", html, ["maple"], [])
    assert rec["claims"]["claims_full_conformance"]
    findings = ss.consistency_findings({
        "third_parties": [], "legal_pages": [rec],
        "accessibility": {"blocking": [{"severity": "critical"}]}})
    assert any("claims conformance" in f["title"] for f in findings)


def test_score_is_bounded_and_banded():
    empty = ss.score({"legal_pages": [], "accessibility": {}, "third_parties": [],
                      "findings": []})
    assert 0 <= empty["total"] <= 100
    assert empty["band"] in ("Critical", "Poor", "Needs work", "Solid", "Strong")


def test_score_components_never_negative():
    result = {
        "legal_pages": [], "third_parties": [{"vendor": "Meta Pixel", "category": "advertising",
                                              "purpose": "", "data_received": ""}],
        "accessibility": {"counts": {"critical": 20, "serious": 20}, "blocking": []},
        "findings": [{"severity": "critical", "title": "x"}] * 20,
    }
    s = ss.score(result)
    assert all(v >= 0 for k, v in s.items() if isinstance(v, int))


def test_findings_carry_all_report_fields():
    """The report template renders these four keys; a missing one renders blank."""
    findings = ss.consistency_findings(
        {"third_parties": [], "legal_pages": [], "accessibility": {"blocking": []}})
    for f in findings:
        assert {"severity", "title", "what_we_found", "why_it_matters",
                "what_fixes_it"} <= set(f)


# --------------------------------------------------------------------------
# Directory scanning
# --------------------------------------------------------------------------
def test_scan_dir_end_to_end(tmp_path):
    site = tmp_path / "site"
    (site / "privacy").mkdir(parents=True)
    (site / "index.html").write_text(
        '<html><head><title>Maple Street Dental</title>'
        '<script src="https://connect.facebook.net/en_US/fbevents.js"></script></head>'
        '<body><h1>Hi</h1><form><input name="email" placeholder="Email"></form></body></html>',
        encoding="utf-8")
    # A static site generator emits privacy/index.html, not privacy.html.
    (site / "privacy" / "index.html").write_text(
        "<html><body><h1>Privacy Policy</h1>"
        "<p>Last updated: January 2, 2026</p>"
        "<p>We do not sell or share your personal information.</p></body></html>",
        encoding="utf-8")

    result = ss.scan_dir(str(site), audit=True, a11y_only=False)
    assert result["score"]["total"] <= 100
    kinds = {p["kind"] for p in result["legal_pages"]}
    assert "privacy" in kinds, "nested privacy/index.html must be discovered"
    assert any(f["severity"] == "critical" for f in result["findings"])


def test_scan_dir_reports_empty_directory(tmp_path):
    result = ss.scan_dir(str(tmp_path), audit=False, a11y_only=False)
    assert "error" in result and "hint" in result


def test_scan_dir_skips_dependency_directories(tmp_path):
    (tmp_path / "node_modules" / "pkg").mkdir(parents=True)
    (tmp_path / "node_modules" / "pkg" / "a.html").write_text("<p>x</p>", encoding="utf-8")
    (tmp_path / "index.html").write_text("<html lang=en><title>t</title>", encoding="utf-8")
    result = ss.scan_dir(str(tmp_path), audit=False, a11y_only=False)
    assert not any("node_modules" in p for p in result["pages_scanned"])


def test_output_is_json_serialisable(tmp_path):
    (tmp_path / "index.html").write_text(
        '<html lang="en"><head><title>t</title></head><body><h1>x</h1></body></html>',
        encoding="utf-8")
    result = ss.scan_dir(str(tmp_path), audit=True, a11y_only=False)
    json.loads(json.dumps(result))  # must not raise


@pytest.mark.parametrize("html", [
    "", "<html>", "<!doctype html>", "<html><body><p>unclosed",
    "<table><tr><td>x", "<a href><img>", "<h1>" * 100, "<div>" * 500,
])
def test_parser_survives_malformed_html(html):
    p = ss.parse_page(html)
    assert isinstance(p.links, list)
    ss.a11y_check(p, html, "t", [])
