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
    policy failed to name it would be nonsense. The flag is data-driven now, so
    this checks the mechanism..."""
    html = _policy("<p>Nothing here.</p>")
    vendors = [{"vendor": "Consent management platform", "category": "cmp",
                "purpose": "", "data_received": "", "generic_name": True}]
    rec = ss.analyse_legal_page("privacy", "u", html, ["maple"], vendors)
    assert rec["vendors_missing"] == []


def test_generic_vendors_are_flagged_in_the_data_file():
    """...and this checks the data actually carries the flag, since a missed one
    produces a false 'you failed to disclose Live chat / support widget'."""
    vendors, _ = ss.load_vendors()
    by_name = {v["name"]: v for v in vendors}
    for label in ("Consent management platform", "Live chat / support widget",
                  "Session recording tool", "Marketing automation / CRM",
                  "JavaScript CDN", "Reviews widget", "SMS platform"):
        assert by_name[label].get("generic_name"), f"{label} must be flagged generic_name"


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


# --------------------------------------------------------------------------
# Vendor data file
# --------------------------------------------------------------------------
def test_vendor_data_loads_and_validates():
    vendors, warnings = ss.load_vendors()
    assert len(vendors) > 40
    assert not warnings, f"vendor data is stale: {warnings}"


def test_every_vendor_has_usable_prose():
    """`purpose` and `data_received` are copied verbatim into someone's privacy
    policy, so they have to read like sentences, not like field names."""
    vendors, _ = ss.load_vendors()
    for v in vendors:
        assert v["purpose"][0].isupper(), v["name"]
        assert len(v["data_received"]) > 8, v["name"]
        assert "_" not in v["data_received"], v["name"]


def test_vendor_ids_are_unique_and_slug_shaped():
    import re as _re
    vendors, _ = ss.load_vendors()
    ids = [v["id"] for v in vendors]
    assert len(ids) == len(set(ids))
    assert all(_re.fullmatch(r"[a-z0-9-]+", i) for i in ids)


def test_missing_vendor_file_fails_loudly(tmp_path):
    """A silently-empty signature list would report every site as tracker-free,
    which is worse than not running at all."""
    with pytest.raises(ss.VendorDataError, match="not found"):
        ss.load_vendors(str(tmp_path / "nope.json"))


@pytest.mark.parametrize("payload,expect", [
    ('{"vendors": []}', "no vendors"),
    ('{"vendors": [{"id": "a", "name": "A", "category": "analytics"}]}', "missing required"),
    ('{"vendors": [{"id": "a", "name": "A", "category": "nope", "purpose": "P",'
     ' "data_received": "D", "patterns": ["x"]}]}', "unknown category"),
    ('{"vendors": [{"id": "a", "name": "A", "category": "analytics", "purpose": "P",'
     ' "data_received": "D", "patterns": ["(unclosed"]}]}', "invalid pattern"),
    ('{"vendors": [{"id": "a", "name": "A", "category": "analytics", "purpose": "P",'
     ' "data_received": "D", "patterns": ["x"]},'
     ' {"id": "a", "name": "B", "category": "analytics", "purpose": "P",'
     ' "data_received": "D", "patterns": ["y"]}]}', "duplicate id"),
    ('not json at all', "not valid JSON"),
])
def test_malformed_vendor_data_is_rejected(tmp_path, payload, expect):
    path = tmp_path / "vendors.json"
    path.write_text(payload, encoding="utf-8")
    with pytest.raises(ss.VendorDataError, match=expect):
        ss.load_vendors(str(path))


def test_stale_vendor_data_warns_rather_than_fails(tmp_path):
    """Staleness is a warning, not an error: an old signature file still works,
    it just quietly under-reports."""
    path = tmp_path / "vendors.json"
    path.write_text(
        '{"last_reviewed": "2020-01-01", "stale_after_days": 365, "vendors": ['
        '{"id": "a", "name": "A", "category": "analytics", "purpose": "P",'
        ' "data_received": "Some data", "patterns": ["x"]}]}', encoding="utf-8")
    vendors, warnings = ss.load_vendors(str(path))
    assert vendors and warnings and "last reviewed" in warnings[0]


# --------------------------------------------------------------------------
# Scoring transparency
# --------------------------------------------------------------------------
def test_score_publishes_its_rubric_and_caveat():
    """A bare 0-100 number implies precision the rubric does not have; reports
    must be able to show how it was reached."""
    s = ss.score({"legal_pages": [], "accessibility": {}, "third_parties": [], "findings": []})
    assert set(s["rubric"]) == {"privacy (25)", "terms (25)", "accessibility (25)",
                                "consistency (25)"}
    assert "noise" in s["precision_note"]
    assert s["bands"]["Critical"] == "0-39"


def test_terms_score_is_proportional_to_clauses_present():
    """REGRESSION: a terms page containing none of the risk-allocation clauses
    scored 17/25 - a passing grade for a document that allocates no risk."""
    def terms_score(claims):
        page = {"kind": "terms", "placeholders": [], "foreign_company_names": [],
                "claims": claims, "contacts": {"emails": []}, "last_updated": None}
        return ss.score({"legal_pages": [page], "accessibility": {},
                         "third_parties": [], "findings": []})["terms"]

    none_present = dict.fromkeys(
        ("has_liability_limit", "has_warranty_disclaimer", "has_governing_law"), False)
    all_present = dict.fromkeys(none_present, True)
    assert terms_score(none_present) < terms_score(all_present)
    assert terms_score(none_present) <= 14


# --------------------------------------------------------------------------
# Accessibility: false-positive guards on realistic good markup
# --------------------------------------------------------------------------
GOOD_PAGE = """<!doctype html>
<html lang="en"><head><title>Book an appointment</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{color:#1a1a1a;background-color:#ffffff}</style></head>
<body>
<a href="#main">Skip to main content</a>
<header><nav aria-label="Main"><a href="/"><img src="logo.svg" alt="Maple Dental"></a>
<a href="/services">Services</a><button aria-label="Open menu"><svg></svg></button></nav></header>
<main id="main">
  <h1>Book an appointment</h1>
  <h2>Choose a time</h2>
  <form>
    <label for="n">Your name</label><input id="n" name="name">
    <label>Email <input name="email" type="email"></label>
    <button type="submit">Request appointment</button>
  </form>
  <table><caption>Opening hours</caption>
    <tr><th scope="col">Day</th><th scope="col">Hours</th></tr>
    <tr><td>Monday</td><td>9-5</td></tr><tr><td>Tuesday</td><td>9-5</td></tr></table>
  <iframe src="https://maps.example/x" title="Map of our location"></iframe>
  <img src="team.jpg" alt="Our dental team outside the Maple Street practice">
</main>
<footer><a href="/privacy">Privacy Policy</a></footer>
</body></html>"""


def test_well_built_page_produces_no_blocking_findings():
    """The most damaging bug class in this project is a false positive on a site
    that is actually fine. This page is deliberately correct in every way the
    checker knows how to test."""
    result = ss.a11y_check(ss.parse_page(GOOD_PAGE), GOOD_PAGE, "t", [])
    blocking = [(i["code"], i["message"]) for i in result["issues"]
                if i["severity"] in ("critical", "serious")]
    assert not blocking, f"false positives on well-built markup: {blocking}"


@pytest.mark.parametrize("code", [
    "input-label", "control-name", "img-alt", "img-alt-meaningless", "iframe-title",
    "heading-order", "skip-link", "landmarks", "html-lang", "page-title",
    "zoom-blocked", "contrast", "table-headers",
])
def test_no_individual_check_fires_on_good_markup(code):
    result = ss.a11y_check(ss.parse_page(GOOD_PAGE), GOOD_PAGE, "t", [])
    assert code not in {i["code"] for i in result["issues"]}
