#!/usr/bin/env python3
"""
scan_site.py — evidence gathering for website legal pages.

Collects the facts a privacy policy, terms, and accessibility statement have to be
built from: which third parties actually run on the site, what the forms collect,
what's embedded, which legal pages exist and what they say, and where the HTML
fails accessibility checks.

Standard library only. Public pages only. Polite by default.

Usage
-----
  scan_site.py https://example.com
  scan_site.py https://example.com --out ./legal/scan.json
  scan_site.py https://example.com --audit            # + consistency check & score
  scan_site.py https://example.com --a11y-only
  scan_site.py --dir ./dist --out ./legal/scan.json   # local build, no network
  scan_site.py --batch urls.txt --out ./audit/batch.json --audit

Exit codes: 0 ok, 1 fetch failure on the entry point, 2 bad arguments.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import datetime
import ipaddress
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from html.parser import HTMLParser

__version__ = "1.1.0"

PROJECT_URL = "https://github.com/Prxdigy-exe/website-legal-pages"
UA = (f"Mozilla/5.0 (compatible; legal-pages-scanner/{__version__}; "
      f"+{PROJECT_URL}; respects robots.txt)")
TIMEOUT = 20
DEFAULT_MAX_PAGES = 8
POLITE_DELAY = 1.0
# Large sites split one policy across a hub and sub-pages; read a few, not one.
MAX_LEGAL_PAGES_PER_KIND = 3
DEFAULT_BATCH_WORKERS = 4

# A compressed response is read up to this size, then decompressed to at most
# MAX_DECOMPRESSED. Without the second cap a 4 MB gzip bomb expands to gigabytes
# and takes the process out, which matters because the input is a third-party
# server we do not control.
MAX_COMPRESSED = 4_000_000
MAX_DECOMPRESSED = 20_000_000
# Bound the regex surface too: vendor detection runs ~55 patterns over the body.
MAX_SCAN_CHARS = 600_000

ALLOWED_SCHEMES = ("http", "https")


# --------------------------------------------------------------------------
# Vendor signatures: pattern -> (name, category, purpose, data received)
# --------------------------------------------------------------------------
# --------------------------------------------------------------------------
# Vendor signatures
# --------------------------------------------------------------------------
# Signatures live in data/vendors.json rather than in this file so that adding
# one needs no Python, and so each entry can carry a `verified` date. A stale
# signature fails *silently* - a vendor changes domains, detection stops, and the
# site simply looks cleaner than it is - which is the one failure mode here that
# nothing else in the system would ever surface.
VENDORS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            os.pardir, "data", "vendors.json")

REQUIRED_VENDOR_FIELDS = ("id", "name", "category", "purpose", "data_received", "patterns")
KNOWN_CATEGORIES = {
    "analytics", "advertising", "session-recording", "payments", "booking", "ordering",
    "chat", "email-marketing", "crm", "sms", "security", "fonts", "media", "maps",
    "reviews", "cmp", "a11y-overlay", "platform", "tag-manager", "cdn",
}


class VendorDataError(RuntimeError):
    """data/vendors.json is missing or malformed."""


def load_vendors(path: str = VENDORS_PATH) -> tuple[list[dict], list[str]]:
    """Load and validate vendor signatures. Returns (vendors, warnings).

    Validation is strict and errors are fatal: running with a silently-empty
    signature list would report every site as free of third-party tracking,
    which is worse than not running at all.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError as e:
        raise VendorDataError(
            f"vendor signature file not found: {os.path.normpath(path)}\n"
            "Expected data/vendors.json beside scripts/. Is the checkout "
            "complete?") from e
    except json.JSONDecodeError as e:
        raise VendorDataError(f"{path} is not valid JSON (line {e.lineno}): {e.msg}") from e

    vendors = doc.get("vendors")
    if not isinstance(vendors, list) or not vendors:
        raise VendorDataError(f"{path} contains no vendors")

    warnings: list[str] = []
    seen_ids = set()
    for i, v in enumerate(vendors):
        where = f"vendors[{i}] ({v.get('name', 'unnamed')})"
        missing = [f for f in REQUIRED_VENDOR_FIELDS if not v.get(f)]
        if missing:
            raise VendorDataError(f"{where} is missing required field(s): {', '.join(missing)}")
        if v["id"] in seen_ids:
            raise VendorDataError(f"{where} has a duplicate id: {v['id']}")
        seen_ids.add(v["id"])
        if v["category"] not in KNOWN_CATEGORIES:
            raise VendorDataError(
                f"{where} has unknown category {v['category']!r}. "
                f"Known: {', '.join(sorted(KNOWN_CATEGORIES))}")
        for pat in v["patterns"]:
            try:
                re.compile(pat)
            except re.error as e:
                raise VendorDataError(f"{where} has an invalid pattern {pat!r}: {e}") from e

    reviewed = doc.get("last_reviewed")
    stale_after = doc.get("stale_after_days", 365)
    if reviewed:
        age = staleness_days(reviewed)
        if age is not None and age > stale_after:
            warnings.append(
                f"vendor signatures were last reviewed {reviewed} ({age} days ago). "
                "Vendors change domains, and an out-of-date signature makes a site look "
                "cleaner than it is. See CONTRIBUTING.md.")
    return vendors, warnings


LEGAL_PATTERNS = {
    "privacy": r"privacy[-_ ]?(policy|notice|statement)?|datenschutz|politica.{0,3}privacidad",
    "terms": r"terms([-_ ]?(of[-_ ]?(service|use|sale)|and[-_ ]?conditions))?|tos\b|t&c|legal[-_ ]?terms|eula",
    "accessibility": r"accessib(ility|le)([-_ ]?statement)?|a11y",
    "cookies": r"cookie[-_ ]?(policy|notice|preferences)?",
    "dmca": r"dmca|copyright[-_ ]?(policy|notice)",
    # Requires the word "policy": bare "returns" or "shipping" matches ordinary
    # storefront navigation and produced phantom legal pages.
    "refund": r"(refund|return|shipping|cancellation|exchange)[-_ ]?(policy|terms)",
    "disclaimer": r"disclaimer",
    "donotsell": r"do[-_ ]?not[-_ ]?sell|your[-_ ]?privacy[-_ ]?choices|limit[-_ ]?the[-_ ]?use",
}

PLACEHOLDER_PATTERNS = [
    r"\[company[ _]?name\]", r"\[insert[^\]]{0,30}\]", r"\[your[ _][^\]]{0,30}\]",
    r"\byour company\b", r"\bcompany name\b(?!\s*[:,])", r"lorem ipsum",
    r"example\.com", r"yourdomain|yourwebsite|yoursite", r"\[date\]", r"\[address\]",
    r"xxxx+", r"\bTODO\b", r"generated (by|with) (a )?free",
]

# Trailing \b is deliberately omitted on most of these: the signal usually arrives as a
# plural or a compound ("symptoms", "childcare", "medications") in a form field name.
SENSITIVE_HINTS = {
    "health": r"\b(symptom|diagnos|patient|medical|medication|prescription|therap|treatment|"
              r"dental|allerg|health\s*(condition|history|info))",
    "children": r"\b(child|kid|minor|student|camp|daycare|day\s*care|pediatric|preschool|"
                r"parent(al)?\s*consent|guardian)",
    "financial": r"\b(loan|mortgage|credit\s*score|insurance\s*quote|investment|tax\s*return|"
                 r"\bssn\b|social\s*security)",
    "biometric": r"\b(fingerprint|face(ial)?\s*(scan|recognition)|biometric|retina)",
    "precise_location": r"\b(geolocation|precise\s*location|track\s*your\s*location)",
}

DATE_RE = re.compile(
    r"(?:last\s+(?:updated|revised|modified)|effective(?:\s+date)?|updated)\s*[:\-–]?\s*"
    r"((?:january|february|march|april|may|june|july|august|september|october|november|december)"
    r"\s+\d{1,2},?\s+\d{4}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})",
    re.I)

NO_SALE_RE = re.compile(
    r"(do|does)\s+not\s+(sell|share|rent|trade)[^.]{0,120}(personal|information|data)", re.I)
GPC_CLAIM_RE = re.compile(r"global privacy control|universal opt[- ]?out|\bGPC\b", re.I)
DNT_CLAIM_RE = re.compile(r"do not track", re.I)


# --------------------------------------------------------------------------
# Fetching
# --------------------------------------------------------------------------
class UnsafeURL(ValueError):
    """A URL this tool refuses to fetch."""


def validate_url(url: str, allow_private: bool = False) -> None:
    """Reject URLs that would read local state or reach inside a private network.

    Two distinct risks, both reachable from a --batch file that someone else
    wrote:

    * non-HTTP schemes - urllib will happily open `file:///etc/passwd`, so an
      innocuous-looking URL list becomes an arbitrary local file read whose
      contents land in scan.json and then in a report.
    * private and loopback addresses - pointing the scanner at 169.254.169.254
      or 10.0.0.5 turns it into an SSRF probe against cloud metadata endpoints
      and internal services.

    Resolution happens here and again on every redirect. A determined DNS
    rebinding attack could still slip between this check and the connection;
    defending against that needs socket-level pinning, which is out of scope for
    a politeness-limited documentation scanner. Treat --allow-private as a
    local-development switch only.
    """
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ALLOWED_SCHEMES:
        raise UnsafeURL(
            f"refusing to fetch scheme {parsed.scheme or '(none)'!r} - only http and https "
            f"are supported. To scan local files use --dir instead.")
    host = parsed.hostname
    if not host:
        raise UnsafeURL(f"no hostname in URL: {url}")
    if allow_private:
        return
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80),
                                   proto=socket.IPPROTO_TCP)
    except socket.gaierror as e:
        raise UnsafeURL(f"cannot resolve {host}: {e}") from e
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            continue
        if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
                or ip.is_multicast or ip.is_unspecified):
            raise UnsafeURL(
                f"{host} resolves to the non-public address {ip}. Pass --allow-private if you "
                f"are deliberately scanning a site on your own network.")


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-validate every redirect target; an open redirect is otherwise a bypass."""

    def __init__(self, allow_private: bool = False):
        self.allow_private = allow_private

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl, self.allow_private)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _decompress(raw: bytes, encoding: str) -> bytes:
    """Bounded decompression. Returns the raw bytes unchanged if not compressed."""
    encoding = (encoding or "").lower()
    if "gzip" in encoding:
        obj = zlib.decompressobj(16 + zlib.MAX_WBITS)
    elif "deflate" in encoding:
        obj = zlib.decompressobj(-zlib.MAX_WBITS)
    else:
        return raw
    try:
        return obj.decompress(raw, MAX_DECOMPRESSED)
    except zlib.error:
        return raw


class Fetcher:
    def __init__(self, delay=POLITE_DELAY, respect_robots=True, timeout=TIMEOUT,
                 allow_private=False):
        self.delay = delay
        self.respect_robots = respect_robots
        self.timeout = timeout
        self.allow_private = allow_private
        self._last = 0.0
        self._robots: dict[str, tuple[list[str], list[str]]] = {}
        self.errors: list[str] = []
        self._opener = urllib.request.build_opener(SafeRedirectHandler(allow_private))

    def _wait(self):
        gap = time.time() - self._last
        if gap < self.delay:
            time.sleep(self.delay - gap)
        self._last = time.time()

    def _robots_rules(self, origin: str) -> tuple[list[str], list[str]]:
        if origin in self._robots:
            return self._robots[origin]
        disallow: list[str] = []
        allow: list[str] = []
        try:
            self._wait()
            req = urllib.request.Request(origin + "/robots.txt", headers={"User-Agent": UA})
            body = self._opener.open(req, timeout=min(self.timeout, 10)).read(500_000)
            text = body.decode("utf-8", "replace")
            applies = False
            for line in text.splitlines():
                line = line.split("#")[0].strip()
                if not line:
                    continue
                key, _, val = line.partition(":")
                key, val = key.strip().lower(), val.strip()
                if key == "user-agent":
                    applies = val == "*" or "legal-pages-scanner" in val.lower()
                elif applies and val:
                    if key == "disallow":
                        disallow.append(val)
                    elif key == "allow":
                        allow.append(val)
        except Exception:
            # No robots.txt, or it is unreachable. Standard practice is to treat
            # that as "crawlable"; we still rate-limit either way.
            pass
        self._robots[origin] = (disallow, allow)
        return self._robots[origin]

    def _disallowed(self, url: str) -> bool:
        if not self.respect_robots:
            return False
        p = urllib.parse.urlparse(url)
        disallow, allow = self._robots_rules(f"{p.scheme}://{p.netloc}")
        path = p.path or "/"
        # Longest matching rule wins, and Allow beats Disallow at equal length -
        # matching the de facto standard, so `Disallow: /` + `Allow: /legal` works.
        best_len, blocked = -1, False
        for rule in disallow:
            if path.startswith(rule) and len(rule) > best_len:
                best_len, blocked = len(rule), True
        for rule in allow:
            if path.startswith(rule) and len(rule) >= best_len:
                best_len, blocked = len(rule), False
        return blocked

    def get(self, url: str) -> tuple[str, dict, str] | None:
        """Fetch a page. Returns (html, headers, final_url), or None on any failure.

        Failures are collected in self.errors rather than raised: a scan of a
        real site routinely hits a 404 on a footer link, and losing the whole
        run over one bad URL would be worse than reporting it.
        """
        try:
            validate_url(url, self.allow_private)
        except UnsafeURL as e:
            self.errors.append(str(e))
            return None
        if self._disallowed(url):
            self.errors.append(f"robots.txt disallows {url}")
            return None
        self._wait()
        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Accept-Language": "en-US,en;q=0.9",
        })
        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                ctype = resp.headers.get("Content-Type", "")
                if ctype and not re.search(r"text/html|xhtml|text/plain|application/xml", ctype, re.I):
                    self.errors.append(f"skipped non-HTML content ({ctype.split(';')[0]}) at {url}")
                    return None
                raw = _decompress(resp.read(MAX_COMPRESSED),
                                  resp.headers.get("Content-Encoding", ""))
                m = re.search(r"charset=[\"']?([\w-]+)", ctype, re.I)
                charset = m.group(1) if m else "utf-8"
                try:
                    html = raw.decode(charset, "replace")
                except LookupError:  # server declared a charset Python does not know
                    html = raw.decode("utf-8", "replace")
                headers = {k.lower(): v for k, v in resp.headers.items()}
                headers["_set_cookie"] = "; ".join(resp.headers.get_all("Set-Cookie") or [])
                headers["_status"] = str(getattr(resp, "status", "") or "")
                return html, headers, resp.geturl()
        except urllib.error.HTTPError as e:
            self.errors.append(f"HTTP {e.code} for {url}")
        except UnsafeURL as e:
            self.errors.append(f"unsafe redirect from {url}: {e}")
        except socket.timeout:
            self.errors.append(f"timed out after {self.timeout}s: {url}")
        except Exception as e:
            self.errors.append(f"{type(e).__name__} for {url}: {e}")
        return None


# --------------------------------------------------------------------------
# HTML parsing
# --------------------------------------------------------------------------
VOID = {"img", "input", "br", "hr", "meta", "link", "source", "area", "base", "col",
        "embed", "param", "track", "wbr"}
LANDMARKS = {"main", "nav", "header", "footer", "aside", "section"}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.lang = ""
        self.viewport = ""
        self.theme_color = ""
        self.scripts: list[str] = []
        self.inline_js: list[str] = []
        self.styles: list[str] = []
        self.stylesheets: list[str] = []
        self.links: list[dict] = []
        self.images: list[dict] = []
        self.iframes: list[dict] = []
        self.forms: list[dict] = []
        self.headings: list[tuple[int, str]] = []
        self.labels_for: set[str] = set()
        self.inputs: list[dict] = []
        self.tables: list[dict] = []
        self.landmarks: set[str] = set()
        self.positive_tabindex = 0
        self.autoplay_media = 0
        self.inline_styles: list[str] = []
        self.text_chunks: list[str] = []
        self.has_skip_link = False
        self.has_h1 = 0

        self._stack: list[dict] = []
        self._in_title = False
        self._in_script = False
        self._in_style = False
        self._form: dict | None = None
        self._label_depth = 0
        self._table: dict | None = None


    # -- helpers
    def _contribute_name(self, text: str) -> None:
        """Fold a descendant's alt/aria-label into any enclosing link or button."""
        text = (text or "").strip()
        if not text:
            return
        for frame in self._stack:
            if frame["tag"] in ("a", "button"):
                frame["descendant_name"] = (
                    f"{frame.get('descendant_name', '')} {text}".strip())

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if "style" in a:
            self.inline_styles.append(a["style"])
        try:
            ti = int(a.get("tabindex", "0"))
            if ti > 0:
                self.positive_tabindex += 1
        except ValueError:
            pass
        if tag in LANDMARKS:
            self.landmarks.add(tag)
        if a.get("role") in ("main", "navigation", "banner", "contentinfo", "search"):
            self.landmarks.add(a["role"])

        if tag == "html":
            self.lang = a.get("lang", "")
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            if a.get("name", "").lower() == "viewport":
                self.viewport = a.get("content", "")
            if a.get("name", "").lower() == "theme-color":
                self.theme_color = a.get("content", "")
        elif tag == "script":
            self._in_script = True
            if a.get("src"):
                self.scripts.append(a["src"])
        elif tag == "style":
            self._in_style = True
        elif tag == "link":
            rel = a.get("rel", "").lower()
            if "stylesheet" in rel:
                self.stylesheets.append(a.get("href", ""))
        elif tag == "img":
            self.images.append({
                "src": a.get("src", "")[:300],
                "alt": a.get("alt"),
                "has_alt": "alt" in a,
                "role": a.get("role", ""),
                "aria_hidden": a.get("aria-hidden", ""),
            })
            self._contribute_name(a.get("alt", ""))
        elif tag == "iframe":
            self.iframes.append({"src": a.get("src", "")[:400], "title": a.get("title", "")})
        elif tag == "form":
            self._form = {"action": a.get("action", ""), "method": a.get("method", "get"),
                          "fields": [], "id": a.get("id", "")}
        elif tag in ("input", "select", "textarea"):
            rec = {
                "tag": tag, "type": a.get("type", "text").lower(), "name": a.get("name", ""),
                "id": a.get("id", ""), "placeholder": a.get("placeholder", ""),
                "required": "required" in a,
                "aria_label": a.get("aria-label", ""),
                "aria_labelledby": a.get("aria-labelledby", ""),
                "in_label": self._label_depth > 0,
                "autocomplete": a.get("autocomplete", ""),
            }
            self.inputs.append(rec)
            if self._form is not None and rec["type"] not in ("hidden",):
                self._form["fields"].append(rec)
        elif tag == "label":
            self._label_depth += 1
            if a.get("for"):
                self.labels_for.add(a["for"])
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            if tag == "h1":
                self.has_h1 += 1
        elif tag == "table":
            self._table = {"th": 0, "rows": 0, "caption": False, "role": a.get("role", "")}
        elif tag == "th":
            if self._table:
                self._table["th"] += 1
        elif tag == "tr":
            if self._table:
                self._table["rows"] += 1
        elif tag == "caption":
            if self._table:
                self._table["caption"] = True
        elif tag in ("video", "audio"):
            if "autoplay" in a:
                self.autoplay_media += 1

        # A control's accessible name can come from a descendant rather than its
        # own text - <a href="/"><img alt="Home"></a> and icon <span aria-label>
        # are both everywhere. Without this the checker reports every logo link
        # as unnamed, and one confident false positive discredits a whole audit.
        # Deliberately outside the dispatch chain above so it applies to every
        # element type.
        if tag != "img" and a.get("aria-label"):
            self._contribute_name(a["aria-label"])

        if tag not in VOID:
            frame = {"tag": tag, "attrs": a, "text": []}
            self._stack.append(frame)
            if tag in ("a", "button"):
                frame["is_control"] = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "script":
            self._in_script = False
        elif tag == "style":
            self._in_style = False
        elif tag == "label":
            self._label_depth = max(0, self._label_depth - 1)
        elif tag == "form":
            if self._form is not None:
                self.forms.append(self._form)
                self._form = None
        elif tag == "table":
            if self._table is not None:
                self.tables.append(self._table)
                self._table = None

        # unwind stack to matching tag
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i]["tag"] == tag:
                closed = self._stack[i:]
                del self._stack[i:]
                for frame in closed:
                    self._finish(frame)
                break

    def _finish(self, frame):
        tag, a = frame["tag"], frame["attrs"]
        text = re.sub(r"\s+", " ", "".join(frame["text"])).strip()
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.headings.append((int(tag[1]), text[:120]))
        elif tag == "a":
            href = a.get("href", "")
            name = (text or a.get("aria-label") or a.get("title")
                    or frame.get("descendant_name", ""))
            rec = {"href": href[:400], "text": text[:160], "name": (name or "").strip()[:160],
                   "aria_hidden": a.get("aria-hidden", "")}
            self.links.append(rec)
            # A skip link is any in-page anchor whose name offers to jump past the nav.
            # Position varies by theme, so don't require it to be first.
            if href.startswith("#") and re.search(
                    r"\b(skip|jump)\b.{0,20}\b(to|past|nav|content|main)\b|skip navigation",
                    rec["name"], re.I):
                self.has_skip_link = True
        elif tag == "button":
            name = (text or a.get("aria-label") or a.get("title")
                    or frame.get("descendant_name", ""))
            self.links.append({"href": "", "text": text[:160], "name": (name or "").strip()[:160],
                               "button": True, "aria_hidden": a.get("aria-hidden", "")})

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif self._in_script:
            self.inline_js.append(data)
        elif self._in_style:
            self.styles.append(data)
        else:
            if data.strip():
                self.text_chunks.append(data)
                for frame in self._stack:
                    frame["text"].append(data)

    def handle_startendtag(self, tag, attrs):
        # handle_starttag already records the element and folds any alt or
        # aria-label into enclosing controls; a self-closed non-void tag would
        # otherwise be left on the stack, so pop it back off.
        depth = len(self._stack)
        self.handle_starttag(tag, attrs)
        if len(self._stack) > depth:
            self._finish(self._stack.pop())

    def close_all(self):
        while self._stack:
            self._finish(self._stack.pop())


def parse_page(html: str) -> PageParser:
    p = PageParser()
    # html.parser raises on a handful of malformed constructs; a partial parse is
    # far more useful here than no parse, since the input is a stranger's website.
    with contextlib.suppress(Exception):
        p.feed(html)
    p.close_all()
    return p


def visible_text(p: PageParser) -> str:
    return re.sub(r"\s+", " ", " ".join(p.text_chunks)).strip()


# --------------------------------------------------------------------------
# Detection
# --------------------------------------------------------------------------
# Compiled once, lazily, then cached: detection runs ~58 patterns per page, and a
# batch run does this for every page of every site.
_COMPILED_VENDORS: list[tuple] | None = None
VENDOR_WARNINGS: list[str] = []


def compiled_vendors() -> list[tuple]:
    global _COMPILED_VENDORS
    if _COMPILED_VENDORS is None:
        vendors, warnings = load_vendors()
        VENDOR_WARNINGS[:] = warnings
        _COMPILED_VENDORS = [
            (re.compile("|".join(v["patterns"]), re.I), v) for v in vendors
        ]
    return _COMPILED_VENDORS


def detect_vendors(html: str, p: PageParser) -> list[dict]:
    haystack = "\n".join(p.scripts + p.stylesheets + p.inline_js +
                         [i["src"] for i in p.iframes]) + "\n" + html[:MAX_SCAN_CHARS]
    found: dict[str, dict] = {}
    for rx, v in compiled_vendors():
        if v["name"] not in found and rx.search(haystack):
            found[v["name"]] = {
                "vendor": v["name"],
                "category": v["category"],
                "purpose": v["purpose"],
                "data_received": v["data_received"],
                # Category labels ("Live chat / support widget") are not product
                # names, so a policy cannot be faulted for not naming them.
                "generic_name": bool(v.get("generic_name")),
                **({"privacy_policy": v["privacy_policy"]} if v.get("privacy_policy") else {}),
            }
    return sorted(found.values(), key=lambda v: (v["category"], v["vendor"]))


def classify_fields(forms: list[dict]) -> dict:
    buckets = {
        "identifiers": r"name|first|last|fname|lname|full",
        "email": r"email|e-mail",
        "phone": r"phone|tel|mobile|cell",
        "postal_address": r"address|street|city|state|zip|postal|country",
        "message_content": r"message|comment|question|details|notes|describe|project",
        "company": r"company|business|organization|org",
        "appointment": r"date|time|appointment|schedule|service|preferred",
        "payment": r"card|cvv|cvc|billing|payment",
        "account": r"password|username|login",
        "health": r"symptom|condition|medic|allerg|health|insurance|dob|birth",
        "financial": r"income|ssn|social|credit|loan|budget|salary",
        "file_upload": r"file|upload|attach|resume|photo",
        "marketing_consent": r"consent|subscribe|newsletter|opt[-_]?in|agree|sms|text",
    }
    result: dict[str, list[str]] = {}
    for f in forms:
        for field in f["fields"]:
            key = f"{field.get('name','')} {field.get('id','')} {field.get('placeholder','')}".lower()
            if field.get("type") == "file":
                result.setdefault("file_upload", []).append(field.get("name") or "file")
            for bucket, pat in buckets.items():
                if key.strip() and re.search(pat, key):
                    label = field.get("name") or field.get("id") or field.get("placeholder") or field.get("type")
                    if label not in result.setdefault(bucket, []):
                        result[bucket].append(label)
    return result


def extract_theme(p: PageParser, html: str) -> dict:
    css = "\n".join(p.styles + p.inline_styles)
    hexes = re.findall(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", css)
    counts: dict[str, int] = {}
    for h in hexes:
        h = h.lower()
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if h in ("ffffff", "000000"):
            continue
        counts[f"#{h}"] = counts.get(f"#{h}", 0) + 1
    palette = [c for c, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:6]]
    fams = re.findall(r"font-family\s*:\s*([^;}]+)", css, re.I)
    fonts, seen = [], set()
    for f in fams:
        # Normalise a stack like  'Source Sans 3', sans-serif  ->  Source Sans 3, sans-serif
        stack = ", ".join(t.strip().strip("\"'").strip()
                          for t in f.split(",") if t.strip().strip("\"'").strip())
        if not stack or stack.lower() in seen or len(stack) > 120:
            continue
        if stack.lower() in ("inherit", "initial", "unset"):
            continue
        seen.add(stack.lower())
        fonts.append(stack)
    gf = re.findall(r"fonts\.googleapis\.com/css2?\?family=([^&\"'>]+)", html)
    for g in gf[:3]:
        name = urllib.parse.unquote(g).split(":")[0].replace("+", " ")
        if name.lower() not in seen:
            fonts.append(name)
            seen.add(name.lower())
    return {"palette": palette, "fonts": fonts[:5], "theme_color": p.theme_color}


# --------------------------------------------------------------------------
# Accessibility checks
# --------------------------------------------------------------------------
def _lum(hexcolor: str) -> float:
    h = hexcolor.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return -1.0
    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast_ratio(c1: str, c2: str) -> float:
    l1, l2 = _lum(c1), _lum(c2)
    if l1 < 0 or l2 < 0:
        return -1.0
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


GENERIC_LINK_TEXT = re.compile(
    r"^(read more|more|click here|here|learn more|link|details|continue|this|>|→|»)$", re.I)


def a11y_check(p: PageParser, html: str, url: str, vendors: list[dict] | None = None) -> dict:
    """Static accessibility pass.

    `vendors` is optional purely to avoid re-running the whole vendor regex set
    when the caller has already done it - this function only needs the overlay
    entries.
    """
    issues: list[dict] = []

    def add(sev, wcag, code, msg, detail=None, count=1):
        issues.append({"severity": sev, "wcag": wcag, "code": code, "message": msg,
                       "detail": detail, "count": count})

    if not p.lang:
        add("serious", "3.1.1", "html-lang",
            "The <html> element has no lang attribute, so screen readers can't pick the right "
            "pronunciation.")
    if not p.title.strip():
        add("serious", "2.4.2", "page-title", "The page has no <title>.")

    if re.search(r"user-scalable\s*=\s*(no|0)", p.viewport, re.I) or \
       re.search(r"maximum-scale\s*=\s*(1(\.0)?)\b", p.viewport, re.I):
        add("serious", "1.4.4", "zoom-blocked",
            "The viewport meta tag blocks pinch-zoom on mobile.", p.viewport)

    missing_alt = [i for i in p.images if not i["has_alt"] and i.get("aria_hidden") != "true"
                   and i.get("role") != "presentation"]
    if missing_alt:
        add("serious", "1.1.1", "img-alt",
            f"{len(missing_alt)} image(s) have no alt attribute.",
            [i["src"][-70:] for i in missing_alt[:8]], len(missing_alt))
    # Only flag alt text that is a filename or a bare placeholder word — "Image of Mark
    # Surman" is descriptive and must not be reported as junk.
    junk_alt = [i for i in p.images if i.get("alt") and
                re.match(r"^(image|img|photo|picture|graphic|icon|logo|banner|dsc|screen ?shot|"
                         r"untitled|placeholder)?[\s_-]*\d*(\.(jpe?g|png|gif|webp|svg|avif))?$",
                         i["alt"].strip(), re.I)]
    if junk_alt:
        add("moderate", "1.1.1", "img-alt-meaningless",
            f"{len(junk_alt)} image(s) have alt text that describes nothing "
            "(a filename or the word 'image').",
            [i["alt"][:50] for i in junk_alt[:8]], len(junk_alt))

    unlabeled = []
    for inp in p.inputs:
        if inp["type"] in ("hidden", "submit", "button", "reset", "image"):
            continue
        labeled = (inp["id"] and inp["id"] in p.labels_for) or inp["aria_label"] \
            or inp["aria_labelledby"] or inp["in_label"]
        if not labeled:
            unlabeled.append(inp)
    if unlabeled:
        placeholder_only = [i for i in unlabeled if i["placeholder"]]
        add("critical", "3.3.2 / 4.1.2", "input-label",
            f"{len(unlabeled)} form field(s) have no programmatic label"
            + (f", {len(placeholder_only)} of which rely on placeholder text only" if placeholder_only else "")
            + ".",
            [(i["name"] or i["id"] or i["placeholder"] or i["type"])[:40] for i in unlabeled[:8]],
            len(unlabeled))

    nameless = [c for c in p.links if not c["name"] and c.get("aria_hidden") != "true"
                and (c.get("button") or c.get("href"))]
    if nameless:
        add("critical", "4.1.2 / 2.4.4", "control-name",
            f"{len(nameless)} link(s) or button(s) have no accessible name — usually icon-only "
            "controls. A screen reader announces them as just 'link' or 'button'.",
            count=len(nameless))
    generic = [c for c in p.links if c["name"] and GENERIC_LINK_TEXT.match(c["name"].strip())]
    if len(generic) >= 3:
        add("moderate", "2.4.4", "link-text-generic",
            f"{len(generic)} link(s) use non-descriptive text like 'read more' or 'click here'.",
            count=len(generic))

    if p.has_h1 == 0:
        add("moderate", "1.3.1 / 2.4.6", "no-h1", "The page has no <h1>.")
    elif p.has_h1 > 1:
        add("minor", "1.3.1", "multiple-h1", f"The page has {p.has_h1} <h1> elements.")
    levels = [lv for lv, _ in p.headings]
    skips = [(levels[i - 1], levels[i]) for i in range(1, len(levels))
             if levels[i] - levels[i - 1] > 1]
    if skips:
        add("moderate", "1.3.1", "heading-order",
            f"Heading levels skip {len(skips)} time(s) (e.g. h{skips[0][0]} straight to h{skips[0][1]}).",
            count=len(skips))

    untitled = [f for f in p.iframes if not f["title"].strip()]
    if untitled:
        add("serious", "4.1.2 / 2.4.1", "iframe-title",
            f"{len(untitled)} iframe(s) have no title attribute — embedded booking, video and map "
            "frames are announced as unlabeled frames.",
            [f["src"][:70] for f in untitled[:6]], len(untitled))

    if not p.has_skip_link and len(p.links) > 15:
        add("moderate", "2.4.1", "skip-link",
            "No skip link found, so keyboard users must tab through the whole navigation on "
            "every page.")
    if not (p.landmarks & {"main", "navigation"}):
        add("moderate", "1.3.1", "landmarks",
            "No <main> or navigation landmark found.")

    if p.positive_tabindex:
        add("moderate", "2.4.3", "tabindex-positive",
            f"{p.positive_tabindex} element(s) use a positive tabindex, which breaks natural "
            "focus order.", count=p.positive_tabindex)
    if p.autoplay_media:
        add("serious", "1.4.2", "autoplay",
            f"{p.autoplay_media} media element(s) autoplay.", count=p.autoplay_media)

    data_tables = [t for t in p.tables if t["rows"] > 2 and t["role"] != "presentation"]
    no_th = [t for t in data_tables if t["th"] == 0]
    if no_th:
        add("moderate", "1.3.1", "table-headers",
            f"{len(no_th)} data table(s) have no header cells.", count=len(no_th))

    css = "\n".join(p.styles + p.inline_styles)
    if re.search(r"outline\s*:\s*(none|0)", css, re.I) and \
       not re.search(r":focus-visible|:focus\s*\{[^}]*outline", css, re.I):
        add("serious", "2.4.7", "focus-indicator",
            "CSS removes the focus outline without an obvious replacement, so keyboard users "
            "may not be able to see where they are.")

    # Collect every failing pair rather than stopping at the first. Reporting one
    # issue whether a stylesheet has one bad pair or forty understates the work
    # involved, and made the `count` field say something untrue.
    contrast_failures: list[str] = []
    for rule in re.findall(r"\{([^}]{0,400})\}", css):
        fg = re.search(r"(?<!-)\bcolor\s*:\s*(#[0-9a-fA-F]{3,6})", rule)
        bg = re.search(r"background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,6})", rule)
        if fg and bg:
            ratio = contrast_ratio(fg.group(1), bg.group(1))
            if 0 < ratio < 4.5:
                pair = f"{fg.group(1)} on {bg.group(1)} = {ratio}:1"
                if pair not in contrast_failures:
                    contrast_failures.append(pair)
    if contrast_failures:
        add("serious", "1.4.3", "contrast",
            f"{len(contrast_failures)} declared colour pair(s) fall below the 4.5:1 minimum "
            "for normal text.",
            contrast_failures[:8], len(contrast_failures))

    if vendors is None:
        vendors = detect_vendors(html, p)
    overlays = [v for v in vendors if v["category"] == "a11y-overlay"]
    if overlays:
        add("note", "-", "overlay-present",
            f"An accessibility overlay ({overlays[0]['vendor']}) is installed. Overlays do not "
            "change the underlying HTML, so the issues above remain; the widget also usually "
            "needs its own privacy disclosure.")

    order = {"critical": 0, "serious": 1, "moderate": 2, "minor": 3, "note": 4}
    issues.sort(key=lambda i: order.get(i["severity"], 9))
    counts: dict[str, int] = {}
    for i in issues:
        counts[i["severity"]] = counts.get(i["severity"], 0) + 1

    return {
        "url": url,
        "issues": issues,
        "counts": counts,
        "blocking": [i for i in issues if i["severity"] in ("critical", "serious")],
        "coverage_note": (
            "Static HTML analysis only. It cannot evaluate focus order, keyboard traps, "
            "computed contrast in composed layouts, whether alt text is meaningful, caption "
            "quality, or anything behind interaction or authentication. Automated testing "
            "typically catches roughly a third of WCAG issues — manual keyboard and screen "
            "reader testing is still required."),
    }


# --------------------------------------------------------------------------
# Legal page discovery & analysis
# --------------------------------------------------------------------------
def find_legal_links(p: PageParser, base: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for link in p.links:
        href = link.get("href") or ""
        if not href or href.startswith(("mailto:", "tel:", "javascript:")):
            continue
        blob = f"{href} {link.get('name','')}"
        for kind, pat in LEGAL_PATTERNS.items():
            if re.search(pat, blob, re.I):
                full = urllib.parse.urljoin(base, href).split("#")[0]
                out.setdefault(kind, [])
                if full not in out[kind]:
                    out[kind].append(full)
    return out


def vendor_tokens(vendor: str) -> list[str]:
    """Words that would appear in a policy that names this vendor.

    "Google Analytics 4" is disclosed by a policy saying "Google Analytics", so
    the trailing version number must not be required. Entries flagged
    `generic_name` in vendors.json are category labels rather than products and
    are excluded by the caller before this is reached.
    """
    words = [w for w in re.split(r"[^A-Za-z0-9]+", vendor) if w]
    return [w for w in words if len(w) > 2 and not w.isdigit()]


def analyse_legal_page(kind: str, url: str, html: str, site_names: list[str],
                       vendors: list[dict] | None = None) -> dict:
    p = parse_page(html)
    text = visible_text(p)
    lower = text.lower()
    rec = {
        "kind": kind, "url": url, "word_count": len(text.split()),
        "last_updated": None, "placeholders": [], "foreign_company_names": [],
        "phantom_features": [], "claims": {}, "contacts": {},
        "vendors_named": [], "vendors_missing": [],
    }

    # Vendor disclosure is checked here, against the *whole* document. Doing it
    # downstream against the stored excerpt meant a policy that properly
    # disclosed Google Analytics in section 6 was reported as not disclosing it -
    # a false accusation, and the single most damaging kind of error this tool
    # can make in a report sent to a stranger.
    for v in (vendors or []):
        # Tag managers, CDNs and the site platform itself are infrastructure a
        # policy is not expected to enumerate by name.
        if v.get("category") in ("tag-manager", "cdn", "platform") or v.get("generic_name"):
            continue
        tokens = vendor_tokens(v.get("vendor", ""))
        if not tokens:
            continue
        if all(t.lower() in lower for t in tokens):
            rec["vendors_named"].append(v["vendor"])
        else:
            rec["vendors_missing"].append(v["vendor"])
    m = DATE_RE.search(text)
    if m:
        rec["last_updated"] = m.group(1)

    for pat in PLACEHOLDER_PATTERNS:
        for hit in re.findall(pat, text, re.I)[:3]:
            h = hit if isinstance(hit, str) else str(hit)
            if h and h not in rec["placeholders"]:
                rec["placeholders"].append(h[:60])

    # Company names appearing in the policy that don't match the site
    caps = re.findall(r"\b([A-Z][A-Za-z0-9&'’\-]{2,}(?:\s+[A-Z][A-Za-z0-9&'’\-]{1,}){0,3}"
                      r"(?:,?\s+(?:Inc|LLC|Ltd|Limited|Corp|Corporation|Co|GmbH|PLC)\b\.?))", text)
    known = " ".join(site_names).lower()
    for c in dict.fromkeys(caps):
        core = re.sub(r"[,.]", "", c).lower()
        head = core.split()[0]
        if head not in known and len(head) > 3:
            rec["foreign_company_names"].append(c.strip()[:80])
    rec["foreign_company_names"] = rec["foreign_company_names"][:6]

    for phrase, label in [
        (r"\bmobile (app|application)\b", "mentions a mobile app"),
        (r"\bour (retail )?stores?\b", "mentions physical stores"),
        (r"\byour account\b", "mentions user accounts"),
        (r"\bthe Platform\b", "mentions a 'Platform'"),
        (r"\bsubscription\b", "mentions subscriptions"),
        (r"\bAPI\b", "mentions an API"),
    ]:
        if re.search(phrase, text, re.I):
            rec["phantom_features"].append(label)

    rec["claims"] = {
        "says_no_sale_or_share": bool(NO_SALE_RE.search(text)),
        "mentions_gpc": bool(GPC_CLAIM_RE.search(text)),
        "mentions_do_not_track": bool(DNT_CLAIM_RE.search(text)),
        "mentions_ccpa": "california consumer privacy" in lower or "ccpa" in lower,
        "mentions_gdpr": "gdpr" in lower or "general data protection regulation" in lower,
        "mentions_cookies": "cookie" in lower,
        "mentions_advertising": bool(re.search(
            r"advertis|targeted ad|behavio(u?)ral ad|cross-context", lower)),
        "mentions_session_recording": bool(re.search(
            r"session (record|replay)|record your (session|interaction)|heatmap", lower)),
        "mentions_retention": bool(re.search(r"retain|retention|how long we keep", lower)),
        "mentions_children": bool(re.search(r"children|coppa|under 13", lower)),
        "mentions_wcag": bool(re.search(r"wcag|web content accessibility", lower)),
        "claims_full_conformance": bool(re.search(
            r"(fully conformant|is conformant|fully compliant|is compliant)[^.]{0,60}"
            r"(wcag|level aa|ada)", lower)),
        "lists_known_limitations": bool(re.search(r"known (limitation|issue)|not yet (fully )?"
                                                  r"(conform|accessib)", lower)),
        "has_arbitration": bool(re.search(r"arbitrat", lower)),
        "has_class_waiver": bool(re.search(r"class action waiver|class[- ]wide|on a class basis", lower)),
        "has_liability_limit": bool(re.search(r"limitation of liability|shall not be liable", lower)),
        "has_warranty_disclaimer": bool(re.search(r"as is|without warrant", lower)),
        "has_governing_law": bool(re.search(r"governing law|governed by the laws", lower)),
    }
    emails = re.findall(r"[\w.+-]+@[\w-]+\.[\w.]{2,}", text)
    phones = re.findall(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", text)
    rec["contacts"] = {"emails": list(dict.fromkeys(emails))[:5],
                       "phones": list(dict.fromkeys(phones))[:3]}
    rec["excerpt"] = text[:1200]
    return rec


def staleness_days(datestr: str | None) -> int | None:
    """Whole days since an ISO-8601 date, or None if it cannot be parsed."""
    if not datestr:
        return None
    try:
        d = datetime.datetime.strptime(str(datestr).strip(), "%Y-%m-%d")
    except ValueError:
        return None
    return (datetime.datetime.now() - d).days


def staleness_years(datestr: str | None) -> float | None:
    if not datestr:
        return None
    for fmt in ("%B %d, %Y", "%B %d %Y", "%m/%d/%Y", "%m-%d-%Y", "%Y-%m-%d", "%m/%d/%y"):
        try:
            d = datetime.datetime.strptime(datestr.strip(), fmt)
            return round((datetime.datetime.now() - d).days / 365.25, 1)
        except ValueError:
            continue
    m = re.search(r"(19|20)\d{2}", datestr)
    if m:
        return round(datetime.datetime.now().year - int(m.group(0)), 1)
    return None


# --------------------------------------------------------------------------
# Consistency + scoring (audit mode)
# --------------------------------------------------------------------------
def consistency_findings(result: dict) -> list[dict]:
    out: list[dict] = []
    vendors = result.get("third_parties", [])
    names = {v["vendor"] for v in vendors}
    cats = {v["category"] for v in vendors}
    pages = {p["kind"]: p for p in result.get("legal_pages", [])}
    privacy = pages.get("privacy")

    def f(sev, title, what, why, fix):
        out.append({"severity": sev, "title": title, "what_we_found": what,
                    "why_it_matters": why, "what_fixes_it": fix})

    if not privacy:
        f("critical", "No privacy policy found",
          "No privacy policy page was found or linked from the pages scanned.",
          "Any site collecting personal information from California residents must post one "
          "under CalOPPA, regardless of size, and every major analytics and advertising vendor "
          "requires one by contract.",
          "Publish a privacy policy describing this site's actual data practices and link it "
          "from the footer of every page.")
    else:
        claims = privacy["claims"]
        undisclosed = list(privacy.get("vendors_missing") or [])
        if "advertising" in cats and claims["says_no_sale_or_share"]:
            f("critical", "Policy denies sharing while advertising pixels are running",
              "The privacy policy states the business does not sell or share personal "
              f"information, but the site loads: {', '.join(sorted(n for n in names if any(v['vendor']==n and v['category']=='advertising' for v in vendors)))}.",
              "Use of advertising cookies is generally treated as a 'sale' or 'share' under "
              "California and most other state privacy laws. A policy that contradicts the "
              "site's own behaviour is the exact pattern automated regulator sweeps look for, "
              "and it is independently actionable under state unfair-practices statutes.",
              "Either remove the advertising tags, or correct the policy and add an opt-out "
              "mechanism plus Global Privacy Control handling.")
        elif "advertising" in cats and not claims["mentions_advertising"]:
            f("high", "Advertising trackers are not disclosed",
              f"Advertising tags are running ({', '.join(sorted(names))[:200]}) but the privacy "
              "policy does not discuss advertising or targeted ads.",
              "State privacy laws require disclosure of sharing for targeted advertising and an "
              "opt-out route.",
              "Add a sharing/advertising section and an opt-out link.")
        if "session-recording" in cats and not claims["mentions_session_recording"]:
            f("high", "Session recording is not disclosed",
              "A session recording tool is installed but the policy does not mention it.",
              "Session replay captures mouse movement, clicks and often form input; undisclosed "
              "use has driven wiretapping and privacy claims, particularly in California.",
              "Disclose the tool and its purpose, and confirm input masking is enabled.")
        if undisclosed:
            f("medium", "Third-party tools missing from the policy",
              "These tools run on the site but are not named in the policy: "
              + ", ".join(sorted(undisclosed))[:300] + ".",
              "Naming actual recipients is what makes a policy accurate and verifiable.",
              "Add each to the 'who we share information with' section.")
        if privacy["claims"]["mentions_gpc"]:
            f("medium", "Policy claims Global Privacy Control support",
              "The policy references Global Privacy Control or a universal opt-out mechanism.",
              "Twelve states require GPC to be honoured, and it is a code change, not a "
              "sentence. If the signal isn't actually handled, the statement is false.",
              "Verify the site reads navigator.globalPrivacyControl / Sec-GPC and suppresses "
              "advertising tags accordingly.")
        if not privacy["claims"]["mentions_retention"]:
            f("medium", "No retention information",
              "The policy does not state how long information is kept.",
              "CCPA requires retention periods or criteria per category, and several state laws "
              "expect the same.",
              "Add a retention table.")
        if privacy["placeholders"]:
            f("high", "Placeholder text left in the policy",
              "Found: " + ", ".join(privacy["placeholders"])[:200],
              "Unmistakable evidence the document was never reviewed, which undermines every "
              "other representation on the site.",
              "Rewrite the policy for this business.")
        if privacy["foreign_company_names"]:
            f("high", "Policy names a different company",
              "The policy refers to: " + ", ".join(privacy["foreign_company_names"])[:200],
              "The policy describes someone else's business, so it does not accurately describe "
              "this one — the core requirement of every privacy statute.",
              "Replace with a policy written for this business.")
        if privacy["phantom_features"]:
            f("medium", "Policy describes features this site doesn't have",
              "; ".join(privacy["phantom_features"])[:200],
              "Another copy-paste signal, and it makes the document unreliable as a description "
              "of actual practice.",
              "Cut the sections that don't apply.")
        yrs = staleness_years(privacy.get("last_updated"))
        if yrs is None:
            f("medium", "No last-updated date",
              "The policy has no visible last-updated or effective date.",
              "CCPA-covered businesses must review annually; readers and regulators both look "
              "for the date first.",
              "Add a visible 'Last updated' date.")
        elif yrs >= 2:
            f("high", f"Policy is about {yrs} years old",
              f"Last updated {privacy['last_updated']}.",
              "Multiple state privacy laws have taken effect since then, including the three "
              "that came online in January 2026.",
              "Review and republish.")

    if "cmp" not in cats and ("advertising" in cats or "session-recording" in cats):
        f("medium", "Trackers with no consent mechanism",
          "Advertising or session-recording tags load with no consent management platform "
          "detected.",
          "Prior consent is required for non-essential cookies in the EU/UK, and state laws "
          "increasingly expect an opt-out control.",
          "Add a consent banner that blocks non-essential tags until the visitor agrees, with "
          "reject as easy as accept.")
    if "terms" not in pages:
        f("high", "No terms of service or terms of use",
          "No terms page was found or linked.",
          "Without posted terms there is no liability limit, no warranty disclaimer, no "
          "governing law, and no acceptable-use rules.",
          "Publish terms matched to the business model and link them from the footer and from "
          "any form or checkout.")
    if "accessibility" not in pages:
        f("medium", "No accessibility statement",
          "No accessibility statement was found.",
          "A statement gives disabled users a route to get help and shows good faith. It is "
          "expected under EN 301 549 for EU-facing services and is standard in ADA settlements.",
          "Publish a statement that reflects actual test results, with a feedback channel and "
          "an alternative way to complete key tasks.")
    else:
        acc = pages["accessibility"]
        a11y = result.get("accessibility", {})
        blocking = len(a11y.get("blocking", []))
        if acc["claims"]["claims_full_conformance"] and blocking:
            f("critical", "Accessibility statement claims conformance the site doesn't meet",
              f"The statement claims conformance, but automated checks found {blocking} "
              "serious or critical failures on the scanned pages.",
              "A conformance claim that testing contradicts is a documented misrepresentation "
              "and is routinely quoted in demand letters.",
              "Rewrite as a partial-conformance statement listing the known issues, and fix the "
              "blocking failures.")
        if not acc["claims"]["lists_known_limitations"]:
            f("low", "Statement lists no known limitations",
              "The accessibility statement does not describe any known issues.",
              "W3C treats known limitations as a core component; omitting them leaves users "
              "guessing and reads as boilerplate.",
              "List the current known issues with target fix dates.")

    if any(v["category"] == "a11y-overlay" for v in vendors):
        f("high", "Accessibility overlay in use",
          f"{next(v['vendor'] for v in vendors if v['category'] == 'a11y-overlay')} is installed.",
          "Overlays do not change the underlying HTML that assistive technology reads. In 2025, "
          "1,416 businesses running an overlay were sued anyway. The widget also typically sets "
          "its own cookies, which then needs disclosing.",
          "Remediate the underlying HTML; keep or remove the widget on its own merits, and "
          "disclose it in the privacy policy if it stays.")

    return out


def score(result: dict) -> dict:
    pages = {p["kind"]: p for p in result.get("legal_pages", [])}
    a11y = result.get("accessibility", {})
    cats = {v["category"] for v in result.get("third_parties", [])}
    findings = result.get("findings", [])
    sev = [f["severity"] for f in findings]

    privacy = 0
    if "privacy" in pages:
        p = pages["privacy"]
        privacy += 6
        privacy += 6 if not (p["placeholders"] or p["foreign_company_names"]) else 0
        # Full marks for disclosure only when nothing contradicts the policy.
        contradicted = any(
            ("sharing" in f["title"].lower() and f["severity"] == "critical")
            or "not disclosed" in f["title"].lower()
            for f in findings)
        privacy += 0 if contradicted else 7
        ok_meta = bool(p["claims"]["mentions_retention"] and p["contacts"]["emails"])
        yrs = staleness_years(p.get("last_updated"))
        privacy += 6 if (ok_meta and yrs is not None and yrs < 2) else (3 if ok_meta else 0)

    terms = 0
    if "terms" in pages:
        t = pages["terms"]
        terms += 6
        terms += 6 if not (t["placeholders"] or t["foreign_company_names"]) else 0
        # Score the risk-allocation clauses proportionally. A flat "3 out of 7 for
        # trying" gave a terms page containing none of them 17/25, which reads as
        # a passing grade for a document that allocates no risk at all.
        c = t["claims"]
        present = sum(1 for k in ("has_liability_limit", "has_warranty_disclaimer",
                                  "has_governing_law") if c[k])
        terms += round(7 * present / 3)
        terms += 6 if result.get("has_assent_checkbox") else 2

    counts = a11y.get("counts", {})
    acc = 25
    acc -= min(8, counts.get("critical", 0) * 4)
    acc -= min(9, counts.get("serious", 0) * 3)
    if "accessibility" not in pages or (pages["accessibility"]["claims"]["claims_full_conformance"] and a11y.get("blocking")):
        acc -= 4
    if any(v["category"] == "a11y-overlay" for v in result.get("third_parties", [])):
        acc -= 4
    acc = max(0, acc)

    hyg = 25
    hyg -= 8 if ("cmp" not in cats and ("advertising" in cats or "session-recording" in cats)) else 0
    hyg -= 5 if any(pages.get(k, {}).get("placeholders") for k in pages) else 0
    hyg -= 6 if not (pages.get("privacy", {}).get("contacts", {}) or {}).get("emails") else 0
    hyg -= 3 * sev.count("critical")
    hyg = max(0, hyg)

    total = round(privacy + terms + acc + hyg)
    band = ("Critical" if total < 40 else "Poor" if total < 60 else
            "Needs work" if total < 75 else "Solid" if total < 90 else "Strong")
    return {
        "privacy": round(privacy), "terms": round(terms), "accessibility": round(acc),
        "consistency_hygiene": round(hyg), "total": total, "band": band,
        # The number looks more precise than it is. Two sites at 61 and 74 are
        # not meaningfully different, but a prospect list sorted by total implies
        # they are - so ship the rubric and the caveat alongside the number and
        # lead with the band in anything a client reads.
        "precision_note": (
            "Bands are meaningful; individual points are not. Treat a difference of "
            "fewer than about 10 points as noise, and read the findings rather than "
            "the total."),
        "rubric": {
            "privacy (25)": "6 exists and is linked · 6 describes this business · "
                            "7 discloses every tracker found · 6 retention, contacts, "
                            "updated within 24 months",
            "terms (25)": "6 exists and is linked · 6 describes this business · "
                          "7 pro-rated across liability limit, warranty disclaimer, "
                          "governing law · 6 assent mechanism",
            "accessibility (25)": "starts at 25; up to −8 critical, −9 serious, "
                                  "−4 no statement or a contradicted claim, −4 overlay in use",
            "consistency (25)": "starts at 25; −8 trackers with no consent mechanism, "
                                "−5 placeholder text, −6 no working contact route, "
                                "−3 per critical finding",
        },
        "bands": {"Critical": "0-39", "Poor": "40-59", "Needs work": "60-74",
                  "Solid": "75-89", "Strong": "90-100"},
    }


# --------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------
def scan_url(url: str, fetcher: Fetcher, max_pages: int, audit: bool,
             a11y_only: bool) -> dict:
    if not urllib.parse.urlparse(url).scheme:
        url = "https://" + url
    got = fetcher.get(url)
    if not got:
        return {"url": url, "error": "could not fetch", "errors": fetcher.errors}
    html, headers, final = got
    p = parse_page(html)
    host = urllib.parse.urlparse(final).netloc
    vendors = detect_vendors(html, p)

    result: dict = {
        "scanned_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "scanner_version": __version__,
        "url": final,
        "host": host,
        "title": p.title.strip()[:200],
        "accessibility": a11y_check(p, html, final, vendors),
    }
    if a11y_only:
        result["notes"] = ["--a11y-only: third-party and legal-page analysis skipped"]
        result["fetch_errors"] = fetcher.errors[-10:]
        return result

    result["third_parties"] = vendors
    result["theme"] = extract_theme(p, html)
    result["forms"] = [{
        "action": f["action"][:200], "method": f["method"],
        "field_names": [x.get("name") or x.get("id") or x.get("type") for x in f["fields"]][:25],
    } for f in p.forms]
    result["data_collected"] = classify_fields(p.forms)
    result["embeds"] = [{"src": i["src"], "title": i["title"]} for i in p.iframes][:20]
    result["cookies_set_on_load"] = [c.split("=")[0].strip()
                                     for c in (headers.get("_set_cookie") or "").split(";")
                                     if "=" in c][:20]
    result["has_assent_checkbox"] = bool(
        [i for i in p.inputs if i["type"] == "checkbox"
         and re.search(r"agree|accept|terms|consent|privacy",
                       f"{i['name']} {i['id']} {i['aria_label']}", re.I)])
    # Sensitive-data hints come from visible copy *and* from what the forms ask for —
    # an intake field named "symptoms" is the signal, and it never appears in body text.
    sensitive_haystack = " ".join(
        [visible_text(p), p.title] +
        [f"{i.get('name','')} {i.get('id','')} {i.get('placeholder','')} {i.get('aria_label','')}"
         for i in p.inputs])
    result["sensitive_context"] = {
        k: True for k, pat in SENSITIVE_HINTS.items()
        if re.search(pat, sensitive_haystack, re.I)}

    site_names = [host.split(".")[0], p.title]
    legal_links = find_legal_links(p, final)

    # crawl a few internal pages to widen tracker + link discovery
    seen = {final}
    queue = []
    for link in p.links:
        href = link.get("href") or ""
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        full = urllib.parse.urljoin(final, href).split("#")[0]
        if urllib.parse.urlparse(full).netloc == host and full not in seen:
            queue.append(full)
    priority = [u for u in queue if re.search(
        r"contact|book|appointment|quote|estimate|shop|cart|checkout|order|schedule|menu|service",
        u, re.I)]
    crawl = list(dict.fromkeys(priority + queue))[:max_pages - 1]

    extra_a11y = []
    for u in crawl:
        got2 = fetcher.get(u)
        if not got2:
            continue
        h2, _, f2 = got2
        seen.add(f2)
        p2 = parse_page(h2)
        page_vendors = detect_vendors(h2, p2)
        for v in page_vendors:
            if v["vendor"] not in {x["vendor"] for x in result["third_parties"]}:
                v["found_on"] = f2
                result["third_parties"].append(v)
        for kind, urls in find_legal_links(p2, f2).items():
            legal_links.setdefault(kind, [])
            for x in urls:
                if x not in legal_links[kind]:
                    legal_links[kind].append(x)
        for f in p2.forms:
            result["forms"].append({
                "action": f["action"][:200], "method": f["method"], "page": f2,
                "field_names": [x.get("name") or x.get("id") or x.get("type")
                                for x in f["fields"]][:25]})
        merged = classify_fields(p2.forms)
        for k, vals in merged.items():
            result["data_collected"].setdefault(k, [])
            for v in vals:
                if v not in result["data_collected"][k]:
                    result["data_collected"][k].append(v)
        if re.search(r"contact|book|appointment|quote|checkout|order|schedule", f2, re.I):
            extra_a11y.append(a11y_check(p2, h2, f2, page_vendors))

    result["pages_scanned"] = sorted(seen)
    result["conversion_path_accessibility"] = extra_a11y[:3]
    result["legal_links_found"] = legal_links

    # Fetch every candidate URL for a kind, not just the first. Larger sites split
    # privacy across a hub page and sub-pages, and reading only the hub made the
    # scanner report properly-disclosed vendors as undisclosed - exactly the class
    # of false accusation this tool must not make.
    analysed = []
    for kind, urls in legal_links.items():
        if kind == "donotsell":
            continue
        pages_for_kind = []
        for u in urls[:MAX_LEGAL_PAGES_PER_KIND]:
            got3 = fetcher.get(u)
            if not got3:
                continue
            h3, _, f3 = got3
            pages_for_kind.append((f3, h3))
        if not pages_for_kind:
            analysed.append({"kind": kind, "url": urls[0],
                             "error": "could not fetch (broken link?)"})
            continue
        primary_url, primary_html = pages_for_kind[0]
        rec = analyse_legal_page(kind, primary_url, primary_html, site_names,
                                 result["third_parties"])
        # Disclosure is judged across the whole document set: a vendor named on
        # any of the linked policy pages is disclosed.
        if len(pages_for_kind) > 1:
            rec["also_read"] = [u for u, _ in pages_for_kind[1:]]
            for extra_url, extra_html in pages_for_kind[1:]:
                extra = analyse_legal_page(kind, extra_url, extra_html, site_names,
                                           result["third_parties"])
                rec["word_count"] += extra["word_count"]
                for name in extra["vendors_named"]:
                    if name in rec["vendors_missing"]:
                        rec["vendors_missing"].remove(name)
                    if name not in rec["vendors_named"]:
                        rec["vendors_named"].append(name)
                for key, value in extra["claims"].items():
                    rec["claims"][key] = rec["claims"][key] or value
                if not rec["last_updated"]:
                    rec["last_updated"] = extra["last_updated"]
                for email in extra["contacts"]["emails"]:
                    if email not in rec["contacts"]["emails"]:
                        rec["contacts"]["emails"].append(email)
        analysed.append(rec)
    result["legal_pages"] = analysed
    result["has_do_not_sell_link"] = "donotsell" in legal_links

    if audit:
        result["findings"] = consistency_findings(result)
        result["score"] = score(result)

    result["fetch_errors"] = fetcher.errors[-10:]
    return result


def scan_dir(root: str, audit: bool, a11y_only: bool, max_files: int = 50) -> dict:
    files = []
    for dirpath, dirnames, names in os.walk(root):
        # Build outputs routinely sit next to dependencies; scanning node_modules
        # turns a two-second run into a several-minute one for no useful signal.
        dirnames[:] = [d for d in dirnames
                       if d not in {"node_modules", ".git", "vendor", ".next", ".cache"}]
        for n in names:
            if n.lower().endswith((".html", ".htm")):
                files.append(os.path.join(dirpath, n))
    files.sort(key=lambda f: (0 if os.path.basename(f).startswith("index") else 1, f))
    if not files:
        return {"error": f"no .html files under {root}",
                "hint": "Point --dir at a built site (dist/, build/, public/), not the source."}
    truncated = len(files) > max_files
    files = files[:max_files]

    result: dict = {"scanned_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "scanner_version": __version__, "source_dir": root,
                    "third_parties": [], "forms": [], "data_collected": {}, "legal_pages": [],
                    "pages_scanned": files}
    if truncated:
        result["notes"] = [f"only the first {max_files} HTML files were scanned; "
                           f"raise --max-files to cover more"]
    first = None
    a11y_pages = []
    sensitive_bits: list[str] = []
    embeds: list[dict] = []
    legal_paths: list[tuple[str, str, str]] = []
    assent = False
    for path in files:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                html = fh.read(MAX_DECOMPRESSED)
        except OSError:
            continue
        p = parse_page(html)
        page_vendors = detect_vendors(html, p)
        if first is None:
            first = (p, html, path)
            result["title"] = p.title.strip()[:200]
            result["theme"] = extract_theme(p, html)
        for v in page_vendors:
            if v["vendor"] not in {x["vendor"] for x in result["third_parties"]}:
                v["found_on"] = path
                result["third_parties"].append(v)
        for f in p.forms:
            result["forms"].append({"action": f["action"][:200], "method": f["method"],
                                    "page": path,
                                    "field_names": [x.get("name") or x.get("id") or x.get("type")
                                                    for x in f["fields"]][:25]})
        for k, vals in classify_fields(p.forms).items():
            result["data_collected"].setdefault(k, [])
            for v in vals:
                if v not in result["data_collected"][k]:
                    result["data_collected"][k].append(v)
        sensitive_bits.append(visible_text(p))
        sensitive_bits += [f"{i.get('name','')} {i.get('id','')} {i.get('placeholder','')}"
                           for i in p.inputs]
        embeds += [{"src": f["src"], "title": f["title"], "page": path} for f in p.iframes]
        assent = assent or bool(
            [i for i in p.inputs if i["type"] == "checkbox"
             and re.search(r"agree|accept|terms|consent|privacy",
                           f"{i['name']} {i['id']} {i['aria_label']}", re.I)])
        # Match on the path relative to the root, not just the filename: static
        # site generators emit privacy/index.html, and basename matching missed
        # every one of them.
        rel = os.path.relpath(path, root).lower().replace(os.sep, "/")
        for kind, pat in LEGAL_PATTERNS.items():
            if kind != "donotsell" and re.search(pat, rel):
                legal_paths.append((kind, path, html))
                break
        a11y_pages.append(a11y_check(p, html, path, page_vendors))

    # Legal pages are analysed after the crawl so the disclosure check can see
    # the full vendor list, not just the vendors found before that file was read.
    result["legal_pages"] = [
        analyse_legal_page(kind, path, html, [os.path.basename(os.path.abspath(root))],
                           result["third_parties"])
        for kind, path, html in legal_paths]

    result["accessibility"] = a11y_pages[0] if a11y_pages else {}
    result["accessibility_all_pages"] = a11y_pages[:20]
    result["embeds"] = embeds[:20]
    result["has_assent_checkbox"] = assent
    hay = " ".join(sensitive_bits)
    result["sensitive_context"] = {k: True for k, pat in SENSITIVE_HINTS.items()
                                   if re.search(pat, hay, re.I)}
    if a11y_only:
        return {k: v for k, v in result.items()
                if k in ("scanned_at", "source_dir", "accessibility",
                         "accessibility_all_pages", "pages_scanned")}
    if audit:
        result["findings"] = consistency_findings(result)
        result["score"] = score(result)
    return result


def summarise(r: dict) -> str:
    if r.get("error"):
        return f"  ERROR: {r['error']}"
    lines = []
    a = r.get("accessibility", {})
    c = a.get("counts", {})
    lines.append(f"  Accessibility: {c.get('critical',0)} critical, {c.get('serious',0)} serious, "
                 f"{c.get('moderate',0)} moderate")
    tp = r.get("third_parties", [])
    if tp:
        adv = [v["vendor"] for v in tp if v["category"] == "advertising"]
        lines.append(f"  Third parties: {len(tp)} detected"
                     + (f" (advertising: {', '.join(adv)})" if adv else ""))
    lp = {p["kind"] for p in r.get("legal_pages", [])}
    for k in ("privacy", "terms", "accessibility"):
        lines.append(f"  {k.capitalize()} page: {'found' if k in lp else 'NOT FOUND'}")
    if r.get("score"):
        s = r["score"]
        lines.append(f"  Score: {s['total']}/100 ({s['band']})")
    for f in (r.get("findings") or [])[:5]:
        lines.append(f"  [{f['severity'].upper()}] {f['title']}")
    return "\n".join(lines)


def write_json(payload: dict, path: str) -> None:
    """Write atomically so an interrupted batch never leaves half a JSON file."""
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="scan_site.py",
        description="Gather the evidence a privacy policy, terms, and accessibility "
                    "statement have to be built from. Public pages only.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:\n"
               "  scan_site.py https://example.com --out ./legal/scan.json\n"
               "  scan_site.py https://prospect.com --audit --out ./audit/scan.json\n"
               "  scan_site.py --dir ./dist --out ./legal/scan.json\n"
               "  scan_site.py --batch urls.txt --out ./audit/batch.json\n\n"
               "Exit codes: 0 ok, 1 the entry point could not be fetched, 2 bad arguments.\n")
    ap.add_argument("url", nargs="?", help="site to scan (https:// is assumed if omitted)")
    ap.add_argument("--dir", metavar="PATH",
                    help="scan a local build directory instead of the network")
    ap.add_argument("--batch", metavar="FILE",
                    help="file with one URL per line; '#' comments allowed")
    ap.add_argument("--out", metavar="FILE", help="write JSON here (default: stdout)")
    ap.add_argument("--audit", action="store_true",
                    help="add consistency findings and a 0-100 score")
    ap.add_argument("--a11y-only", action="store_true",
                    help="accessibility checks only; skips vendor and legal-page analysis")
    ap.add_argument("--max-pages", type=int, default=DEFAULT_MAX_PAGES, metavar="N",
                    help=f"internal pages to crawl per site, entry point included "
                         f"(default {DEFAULT_MAX_PAGES}). Legal pages are fetched in "
                         f"addition to this budget.")
    ap.add_argument("--max-files", type=int, default=50, metavar="N",
                    help="with --dir: HTML files to read (default 50)")
    ap.add_argument("--delay", type=float, default=POLITE_DELAY, metavar="SECONDS",
                    help="pause between requests to one host (default 1.0). Lowering this "
                         "on sites you do not own is rude and may get you blocked.")
    ap.add_argument("--timeout", type=float, default=TIMEOUT, metavar="SECONDS",
                    help=f"per-request timeout (default {TIMEOUT})")
    ap.add_argument("--ignore-robots", action="store_true",
                    help="ignore robots.txt. Only for sites you own or have permission "
                         "to test.")
    ap.add_argument("--workers", type=int, default=DEFAULT_BATCH_WORKERS, metavar="N",
                    help=f"with --batch: sites scanned in parallel (default "
                         f"{DEFAULT_BATCH_WORKERS}). The per-host delay is unaffected — "
                         f"concurrency is across sites, never against one.")
    ap.add_argument("--allow-private", action="store_true",
                    help="permit loopback and private-network addresses. Local development "
                         "only; this disables the SSRF guard.")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    if sum(bool(x) for x in (args.url, args.dir, args.batch)) > 1:
        ap.error("choose one of: a URL, --dir, or --batch")
    if not (args.url or args.dir or args.batch):
        ap.print_help()
        return 2
    if args.delay < 0:
        ap.error("--delay cannot be negative")
    if args.workers < 1:
        ap.error("--workers must be at least 1")

    # Surfaced once, before any scanning, because a stale signature file fails
    # silently: sites simply look cleaner than they are.
    try:
        for warning in load_vendors()[1]:
            print(f"warning: {warning}", file=sys.stderr)
    except VendorDataError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    def new_fetcher(delay: float) -> Fetcher:
        return Fetcher(delay=delay, respect_robots=not args.ignore_robots,
                       timeout=args.timeout, allow_private=args.allow_private)

    if args.dir:
        payload = scan_dir(args.dir, args.audit, args.a11y_only, args.max_files)
        if payload.get("error"):
            print(payload["error"], file=sys.stderr)
            if payload.get("hint"):
                print(payload["hint"], file=sys.stderr)
            return 1
    elif args.batch:
        try:
            with open(args.batch, encoding="utf-8") as fh:
                urls = [ln.strip() for ln in fh
                        if ln.strip() and not ln.lstrip().startswith("#")]
        except OSError as e:
            print(f"cannot read {args.batch}: {e}", file=sys.stderr)
            return 2
        if not urls:
            print(f"{args.batch} contains no URLs", file=sys.stderr)
            return 2

        rows: list[dict] = []
        payload = {"scanned_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                   "scanner_version": __version__, "sites": rows}

        def scan_one(u: str) -> dict:
            # Each site gets its own Fetcher, so the politeness delay stays
            # per-host: concurrency runs across different sites, never against
            # one. Scanning 500 prospects serially took over an hour; the whole
            # point of batch mode is triage, and triage that slow does not happen.
            try:
                return scan_url(u, new_fetcher(max(args.delay, 1.0)), args.max_pages,
                                args.audit or True, args.a11y_only)
            except Exception as e:
                return {"url": u, "error": f"{type(e).__name__}: {e}"}

        workers = max(1, min(args.workers, len(urls)))
        done = 0
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {pool.submit(scan_one, u): u for u in urls}
                for fut in concurrent.futures.as_completed(futures):
                    done += 1
                    r = fut.result()
                    rows.append(r)
                    print(f"[{done}/{len(urls)}] {futures[fut]}", file=sys.stderr)
                    print(summarise(r), file=sys.stderr)
                    # Checkpoint as results land so a crash or Ctrl-C keeps the work.
                    if args.out:
                        write_json(payload, args.out)
        except KeyboardInterrupt:
            print(f"\ninterrupted after {done}/{len(urls)}; keeping results so far",
                  file=sys.stderr)
        rows.sort(key=lambda r: (r.get("score") or {}).get("total", 999))
    else:
        payload = scan_url(args.url, new_fetcher(args.delay), args.max_pages,
                           args.audit, args.a11y_only)
        if payload.get("error"):
            print(json.dumps(payload, indent=2))
            return 1

    if args.out:
        write_json(payload, args.out)
        print(f"wrote {args.out}", file=sys.stderr)
        if "sites" not in payload:
            print(summarise(payload), file=sys.stderr)
    else:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
