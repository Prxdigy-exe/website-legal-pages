"""Tests for the prompt layer — SKILL.md and references/.

The Python is scaffolding. The actual deliverable is a document a language model
writes by following these files, and that layer had zero automated checking:
someone could break a pointer, delete a safety rail, or double a file's size and
every other test would stay green while output quality silently degraded.

These tests cannot judge whether the guidance is *good* — that needs the live
eval harness in `evals/`, which costs money and an API key. They can enforce that
it is structurally sound, internally consistent, within its token budget, and
still contains the parts that stop the skill doing harm.
"""

import datetime
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "SKILL.md")
REFS = os.path.join(ROOT, "references")


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def flat(path):
    """Text with whitespace collapsed, so prose assertions survive re-wrapping."""
    return re.sub(r"\s+", " ", read(path)).lower()


def approx_tokens(text):
    """Deliberately crude. We are enforcing a budget, not billing anyone."""
    return len(text) // 4


def all_reference_files():
    for dirpath, _, names in os.walk(REFS):
        for n in sorted(names):
            if n.endswith(".md"):
                yield os.path.join(dirpath, n)


# --------------------------------------------------------------------------
# Frontmatter
# --------------------------------------------------------------------------
def test_frontmatter_is_well_formed():
    text = read(SKILL)
    assert text.startswith("---\n"), "SKILL.md must open with YAML frontmatter"
    end = text.index("\n---\n", 3)
    fm = text[4:end]
    assert re.search(r"^name:\s*\S+", fm, re.M)
    assert re.search(r"^description:", fm, re.M)


def test_name_matches_directory():
    """Claude Code resolves a skill by directory name; a mismatch makes it
    unloadable in a way nothing else would surface."""
    fm = read(SKILL).split("---", 2)[1]
    name = re.search(r"^name:\s*(\S+)", fm, re.M).group(1)
    assert name == os.path.basename(ROOT)


def test_description_is_within_budget():
    """The description sits in context on every single turn, whether or not the
    skill is used, so it is the most expensive text in the repository."""
    fm = read(SKILL).split("---", 2)[1]
    desc = re.search(r"description:\s*>-?\s*\n(.*?)(?=\n\w+:|\Z)", fm, re.S).group(1)
    words = len(desc.split())
    assert 60 <= words <= 260, f"description is {words} words; keep it 60-260"


def test_description_names_the_obvious_triggers():
    fm = read(SKILL).split("---", 2)[1].lower()
    for trigger in ("privacy policy", "terms of service", "accessibility statement",
                    "gdpr", "ccpa", "wcag", "audit"):
        assert trigger in fm, f"description should mention {trigger!r}"


# --------------------------------------------------------------------------
# Safety rails
# --------------------------------------------------------------------------
@pytest.mark.parametrize("phrase,why", [
    ("Never copy", "copyright guard — the skill must not reproduce leaders' policy text"),
    ("NEEDS INPUT", "the marker that stops the model inventing business facts"),
    ("Never claim accessibility conformance",
     "stops the skill writing a conformance claim that becomes evidence against the client"),
    ("not legal advice", "the one disclaimer that has to survive every edit"),
])
def test_safety_rails_are_present(phrase, why):
    """These four rules are why the skill is safe to publish. A refactor that
    quietly drops one would not fail any other test."""
    assert phrase.lower() in flat(SKILL), f"SKILL.md lost its {why}"


def test_audit_mode_forbids_fabricated_legal_threats():
    """The industry this competes with sells on invented fines. Losing this
    guidance turns an honest tool into that."""
    text = flat(os.path.join(REFS, "audit-mode.md"))
    assert "not government fines" in text or "not a government fine" in text
    assert "never send the report" in text or "never send anything" in text


def test_accessibility_reference_requires_testing_before_claiming():
    text = flat(os.path.join(REFS, "accessibility.md"))
    assert "test first" in text or "testing before" in text or "test before" in text


# --------------------------------------------------------------------------
# Internal consistency
# --------------------------------------------------------------------------
def test_every_referenced_file_exists():
    """A stale pointer means the model silently proceeds without the guidance it
    was told to read — the single most likely way this skill degrades."""
    missing = []
    for path in [SKILL, *all_reference_files()]:
        for ref in re.findall(r"`(references/[A-Za-z0-9_./-]+\.md)`", read(path)):
            if not os.path.exists(os.path.join(ROOT, ref)):
                missing.append(f"{os.path.relpath(path, ROOT)} -> {ref}")
    assert not missing, "broken reference pointers: " + "; ".join(missing)


def test_every_reference_file_is_reachable():
    """The mirror of the above: a file nobody points at is dead weight that still
    has to be maintained."""
    corpus = read(SKILL) + "".join(read(p) for p in all_reference_files())
    orphans = []
    for path in all_reference_files():
        rel = os.path.relpath(path, ROOT)
        name = os.path.basename(path)
        if name == "README.md":
            continue  # index files are reached by directory reference
        if rel not in corpus and name not in corpus:
            orphans.append(rel)
    assert not orphans, f"unreferenced reference files: {orphans}"


def test_industry_index_and_files_agree():
    index = read(os.path.join(REFS, "industries", "README.md"))
    listed = set(re.findall(r"`([a-z0-9-]+\.md)`", index))
    on_disk = {os.path.basename(p) for p in all_reference_files()
               if os.path.dirname(p).endswith("industries")} - {"README.md"}
    assert listed == on_disk, (
        f"index missing: {sorted(on_disk - listed)}; "
        f"index lists nonexistent: {sorted(listed - on_disk)}")


def test_law_index_and_files_agree():
    index = read(os.path.join(REFS, "law", "README.md"))
    listed = set(re.findall(r"`([a-z0-9-]+\.md)`", index))
    on_disk = {os.path.basename(p) for p in all_reference_files()
               if os.path.dirname(p).endswith("law")} - {"README.md"}
    assert on_disk <= listed, f"law files missing from index: {sorted(on_disk - listed)}"


def test_industry_profiles_share_a_shape():
    """Consistent structure is what lets the model use an unfamiliar profile
    without re-reading the index."""
    for path in all_reference_files():
        if not os.path.dirname(path).endswith("industries"):
            continue
        if os.path.basename(path) == "README.md":
            continue
        text = read(path)
        for section in ("Distinctive clauses", "Accessibility"):
            assert section in text, f"{os.path.basename(path)} has no '{section}' section"


# --------------------------------------------------------------------------
# Legal currency
# --------------------------------------------------------------------------
def test_law_files_declare_when_they_expire():
    """Reference material that goes stale without saying so is presented to the
    model with total confidence and is the deepest correctness risk in the repo."""
    for path in all_reference_files():
        if not os.path.dirname(path).endswith("law"):
            continue
        text = read(path)
        assert re.search(r"current as of \d{4}-\d{2}-\d{2}", text), \
            f"{os.path.basename(path)} has no research date"
        assert re.search(r"[Vv]alid until \d{4}-\d{2}-\d{2}", text), \
            f"{os.path.basename(path)} has no valid-until date"


def test_law_files_are_not_expired():
    """Fails loudly once the research is out of date, which is the point: someone
    has to look at it, and CI is the only thing that will remember."""
    expired = []
    for path in all_reference_files():
        if not os.path.dirname(path).endswith("law"):
            continue
        m = re.search(r"[Vv]alid until (\d{4}-\d{2}-\d{2})", read(path))
        if not m:
            continue
        when = datetime.datetime.strptime(m.group(1), "%Y-%m-%d")
        if when < datetime.datetime.now():
            expired.append(f"{os.path.basename(path)} (expired {m.group(1)})")
    assert not expired, (
        "Legal reference material has passed its valid-until date: "
        + "; ".join(expired)
        + ". Re-verify against current statutes, update both dates, and note the "
          "change in CHANGELOG.md.")


# --------------------------------------------------------------------------
# Token budget
# --------------------------------------------------------------------------
def test_skill_body_stays_lean():
    """SKILL.md loads in full whenever the skill triggers. Detail belongs in
    references/, which load on demand."""
    tokens = approx_tokens(read(SKILL))
    assert tokens < 5000, f"SKILL.md is ~{tokens} tokens; move detail into references/"


def test_no_single_reference_file_is_oversized():
    """Splitting industries/ and law/ was worth ~8,500 tokens per run. This stops
    them silently growing back."""
    oversized = [(os.path.relpath(p, ROOT), approx_tokens(read(p)))
                 for p in all_reference_files() if approx_tokens(read(p)) > 4500]
    assert not oversized, f"oversized reference files: {oversized}"


def test_typical_build_run_stays_within_budget():
    """The realistic worst case for one BUILD run: the skill, the two index
    files, one law file, one industry profile, and the three drafting guides."""
    files = [
        SKILL,
        os.path.join(REFS, "law", "README.md"),
        os.path.join(REFS, "law", "us-state-privacy.md"),
        os.path.join(REFS, "industries", "README.md"),
        os.path.join(REFS, "industries", "healthcare.md"),
        os.path.join(REFS, "privacy-policy.md"),
        os.path.join(REFS, "terms-of-service.md"),
        os.path.join(REFS, "accessibility.md"),
        os.path.join(REFS, "house-style.md"),
    ]
    # 18k is roughly the current cost plus headroom. The point is to stop silent
    # growth, not to freeze the number: if a change genuinely needs more budget,
    # raise this deliberately and say why in the PR.
    total = sum(approx_tokens(read(f)) for f in files)
    assert total < 18000, f"a BUILD run now costs ~{total} tokens of instructions"


# --------------------------------------------------------------------------
# Documented commands must actually work
# --------------------------------------------------------------------------
def documented_commands():
    corpus = [SKILL, *all_reference_files(), os.path.join(ROOT, "README.md")]
    for path in corpus:
        for block in re.findall(r"```bash\n(.*?)```", read(path), re.S):
            for line in block.strip().splitlines():
                line = line.strip()
                if line.startswith("python3") and "scripts/" in line:
                    yield os.path.relpath(path, ROOT), line


def test_documentation_contains_runnable_examples():
    assert list(documented_commands()), "no documented commands found to verify"


@pytest.mark.parametrize("source,command", list(documented_commands()),
                         ids=lambda v: v if isinstance(v, str) and len(v) < 40 else "")
def test_documented_flags_exist(source, command):
    """Documentation drift is invisible until a user pastes a command and it
    fails. Every flag shown in the docs is checked against the real parser."""
    script = re.search(r"scripts/(\w+\.py)", command).group(1)
    help_text = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", script), "--help"],
        capture_output=True, text=True, timeout=60).stdout
    for flag in re.findall(r"(?<!\w)(--[a-z][a-z0-9-]+)", command):
        assert flag in help_text, f"{source} documents {flag}, which {script} does not accept"
