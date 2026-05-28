"""End-to-end smoke test for gemini-gitlab-agent in stub mode.

Runs the deterministic tool chain (list_merge_requests -> get_merge_request
-> get_merge_request_diffs -> get_file_contents -> rendered 5-section
verdict) on the canned demo MR and asserts every load-bearing string is
present.

Usage:
    GEMINI_GITLAB_STUB=1 .venv/bin/python smoke.py
"""

from __future__ import annotations

import os
import sys

# Stub mode by default.
os.environ.setdefault("GEMINI_GITLAB_STUB", "1")

from gemini_gitlab_agent.runner import ask  # noqa: E402


QUESTION = "Should I merge MR !418 into main?"


def main() -> int:
    print("== gemini-gitlab-agent smoke ==")
    print(f"stub_mode={os.environ.get('GEMINI_GITLAB_STUB')}")
    print()
    print(f"> {QUESTION}")
    print()
    resp = ask(QUESTION, use_llm=False)
    print("--- FINAL TEXT ---")
    print(resp.final_text)
    print("--- END FINAL TEXT ---")
    print()
    text = resp.final_text or ""
    upper = text.upper()
    checks = {
        "has VERDICT section":             "VERDICT" in upper,
        "has WHY section":                 "WHY" in upper,
        "has RISKS section":               "RISKS" in upper,
        "has REVIEWERS section":           "REVIEWERS" in upper,
        "has NEXT STEP section":           "NEXT STEP" in upper,
        "verdict is BLOCK":                "BLOCK" in upper,
        "names MR !418":                   "!418" in text,
        "quotes failed pipeline":          "failed" in text,
        "quotes do-not-merge label":       "do-not-merge" in text,
        "quotes config/secrets.yaml":      "config/secrets.yaml" in text,
        "names @acme/security-team":       "@acme/security-team" in text,
        "quotes 14 files":                 "14" in text,
        "quotes 921 additions":            "921" in text,
    }
    print("--- CHECKS ---")
    for label, ok in checks.items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
