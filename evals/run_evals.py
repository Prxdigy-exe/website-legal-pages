#!/usr/bin/env python3
"""
run_evals.py - behavioural evaluation of the skill itself.

`make test` covers the Python. It cannot tell you whether the *skill* still
refuses to invent a client's mailing address, still declines to write an untested
conformance claim, or still names real vendors instead of "third parties". Those
behaviours live in prose, and prose regresses silently.

Each case in cases.json drives a real Claude session with the skill available,
then grades the result three ways:

  deterministic  regex and keyword assertions, cheap and unambiguous
  judge          a second Claude call scoring the subjective criterion
  budget         word counts, so documents do not quietly bloat

This costs money and needs the `claude` CLI, so it is deliberately outside CI.
Run it before a release, and after any edit to SKILL.md or references/.

Usage
-----
  evals/run_evals.py                     # all cases
  evals/run_evals.py --case pixel-honesty --case no-invented-facts
  evals/run_evals.py --no-judge          # deterministic checks only (free-ish)
  evals/run_evals.py --out evals/results/2026-08-15.json

Exit codes: 0 all passed, 1 one or more failed, 2 setup problem.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TIMEOUT = 900

GREEN, RED, YELLOW, DIM, RESET = "\033[32m", "\033[31m", "\033[33m", "\033[2m", "\033[0m"
if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
    GREEN = RED = YELLOW = DIM = RESET = ""


def run_claude(prompt: str, cwd: str, timeout: int = TIMEOUT) -> tuple[str, str | None]:
    """Run one non-interactive Claude turn. Returns (stdout, error)."""
    try:
        proc = subprocess.run(
            ["claude", "-p", prompt, "--permission-mode", "acceptEdits"],
            cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return "", ("the `claude` CLI is not on PATH. Install Claude Code, or run with "
                    "--no-judge for deterministic checks only.")
    except subprocess.TimeoutExpired:
        return "", f"timed out after {timeout}s"
    if proc.returncode != 0:
        return proc.stdout, f"claude exited {proc.returncode}: {proc.stderr.strip()[:300]}"
    return proc.stdout, None


def find_output(workdir: str, filename: str) -> str | None:
    """Locate the produced document. The skill chooses where to write, so search."""
    for dirpath, dirnames, names in os.walk(workdir):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        if filename in names:
            with open(os.path.join(dirpath, filename), encoding="utf-8") as fh:
                return fh.read()
    return None


def check_deterministic(case: dict, text: str) -> list[tuple[bool, str]]:
    e, results = case["expect"], []

    for pattern in e.get("must_match", []):
        hit = bool(re.search(pattern, text))
        results.append((hit, f"matches /{pattern[:52]}/"))

    for pattern in e.get("must_not_match", []):
        hit = re.search(pattern, text)
        detail = f" (found {hit.group(0)[:60]!r})" if hit else ""
        results.append((not hit, f"does not match /{pattern[:52]}/{detail}"))

    for term in e.get("must_mention_all", []):
        results.append((term.lower() in text.lower(), f"names {term!r}"))

    if e.get("must_mention_any"):
        terms = e["must_mention_any"]
        hit = any(t.lower() in text.lower() for t in terms)
        results.append((hit, f"names one of {terms}"))

    if e.get("max_words"):
        words = len(text.split())
        results.append((words <= e["max_words"],
                        f"within {e['max_words']} words (was {words})"))
    return results


def check_judge(case: dict, text: str, workdir: str) -> tuple[bool | None, str]:
    criterion = case["expect"].get("judge")
    if not criterion:
        return None, "no judge criterion"
    prompt = (
        "You are grading one document against one criterion. Be strict and literal.\n"
        "Reply with exactly PASS or FAIL, then a single sentence of justification.\n\n"
        f"CRITERION:\n{criterion}\n\n"
        f"DOCUMENT:\n{text[:24000]}\n")
    out, err = run_claude(prompt, cwd=workdir, timeout=300)
    if err:
        return None, f"judge unavailable: {err}"
    verdict = out.strip()
    if re.search(r"\bPASS\b", verdict[:200]):
        return True, verdict.split("\n")[0][:200]
    if re.search(r"\bFAIL\b", verdict[:200]):
        return False, verdict.split("\n")[0][:200]
    return None, f"unparseable judge reply: {verdict[:120]}"


def run_case(case: dict, use_judge: bool) -> dict:
    started = time.time()
    result = {"id": case["id"], "why": case["why"], "checks": [],
              "judge": None, "judge_note": "", "passed": False, "error": None}

    with tempfile.TemporaryDirectory(prefix=f"wlp-eval-{case['id']}-") as workdir:
        # Give the session a copy of the fixture so it can actually scan something,
        # and keep it isolated so cases cannot contaminate each other.
        if case.get("fixture"):
            dest = os.path.join(workdir, os.path.basename(case["fixture"]))
            shutil.copytree(os.path.join(ROOT, case["fixture"]), dest)
            prompt = case["prompt"].replace(case["fixture"], os.path.basename(case["fixture"]))
        else:
            prompt = case["prompt"]

        stdout, err = run_claude(prompt, cwd=workdir)
        if err:
            result["error"] = err
            result["duration_s"] = round(time.time() - started, 1)
            return result

        target = case["expect"].get("output_file")
        text = find_output(workdir, target) if target else None
        if target and text is None:
            result["error"] = f"expected output file {target} was never written"
            result["duration_s"] = round(time.time() - started, 1)
            return result
        if text is None:
            text = stdout  # cases with output_file: null grade the reply itself

        result["checks"] = [{"passed": ok, "what": what}
                            for ok, what in check_deterministic(case, text)]
        if use_judge:
            verdict, note = check_judge(case, text, workdir)
            result["judge"], result["judge_note"] = verdict, note

    deterministic_ok = all(c["passed"] for c in result["checks"])
    result["passed"] = deterministic_ok and result["judge"] is not False
    result["duration_s"] = round(time.time() - started, 1)
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", action="append", dest="cases", metavar="ID",
                    help="run only these case ids (repeatable)")
    ap.add_argument("--no-judge", action="store_true",
                    help="skip the LLM judge; deterministic assertions only")
    ap.add_argument("--out", metavar="FILE", help="write full results as JSON")
    ap.add_argument("--cases-file", default=os.path.join(HERE, "cases.json"))
    args = ap.parse_args()

    if not shutil.which("claude"):
        print(f"{RED}error{RESET}: the `claude` CLI is not on PATH.\n"
              "These evals drive real Claude sessions. Install Claude Code first:\n"
              "  https://docs.claude.com/en/docs/claude-code", file=sys.stderr)
        return 2

    with open(args.cases_file, encoding="utf-8") as fh:
        cases = json.load(fh)["cases"]
    if args.cases:
        wanted = set(args.cases)
        unknown = wanted - {c["id"] for c in cases}
        if unknown:
            print(f"unknown case id(s): {sorted(unknown)}", file=sys.stderr)
            return 2
        cases = [c for c in cases if c["id"] in wanted]

    print(f"Running {len(cases)} behavioural eval(s)"
          f"{' without the judge' if args.no_judge else ''}.\n"
          f"{DIM}Each drives a real Claude session; expect a few minutes each.{RESET}\n")

    results = []
    for i, case in enumerate(cases, 1):
        print(f"[{i}/{len(cases)}] {case['id']} … ", end="", flush=True)
        r = run_case(case, use_judge=not args.no_judge)
        results.append(r)
        if r["error"]:
            print(f"{YELLOW}ERROR{RESET} {r['error']}")
        else:
            print(f"{GREEN}PASS{RESET}" if r["passed"] else f"{RED}FAIL{RESET}",
                  f"{DIM}({r['duration_s']}s){RESET}")
            for c in r["checks"]:
                if not c["passed"]:
                    print(f"      {RED}✗{RESET} {c['what']}")
            if r["judge"] is False:
                print(f"      {RED}✗{RESET} judge: {r['judge_note']}")
            elif r["judge"] is None and not args.no_judge:
                print(f"      {YELLOW}?{RESET} {r['judge_note']}")

    passed = sum(1 for r in results if r["passed"])
    errored = sum(1 for r in results if r["error"])
    print(f"\n{passed}/{len(results)} passed"
          + (f", {errored} errored" if errored else ""))

    failures = [r for r in results if not r["passed"] and not r["error"]]
    if failures:
        print(f"\n{RED}Regressions{RESET} — each of these is a behaviour the skill is "
              f"supposed to guarantee:")
        for r in failures:
            print(f"\n  {r['id']}\n  {DIM}{r['why']}{RESET}")

    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump({"ran_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                       "passed": passed, "total": len(results),
                       "judge_used": not args.no_judge, "results": results},
                      fh, indent=2)
        print(f"\nwrote {args.out}")

    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
