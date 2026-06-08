"""Standard-library ``unittest`` suite for the core (no-LLM) code paths.

These tests exercise the real tools, the deterministic triage renderer,
and the CODEOWNERS matching logic with **zero** third-party
dependencies, so they run in a minimal interpreter:

    GEMINI_GITLAB_STUB=1 PYTHONPATH=src python3 -m unittest discover -s tests

The existing ``test_agent.py`` / ``test_tools.py`` are pytest modules and
additionally cover the ADK construction path; this module guarantees the
verbatim-evidence contract stays green even where pytest and ``google-adk``
are not installed.
"""

from __future__ import annotations

import os
import sys
import unittest

# Make ``src/`` importable and force stub mode, so the suite is
# self-contained and needs no pytest/conftest wiring.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
os.environ.setdefault("GEMINI_GITLAB_STUB", "1")

from gemini_gitlab_agent.runner import (  # noqa: E402
    _codeowners_match,
    _extract_iid,
    _match_owner_rule,
    _parse_codeowners,
    ask,
)
from gemini_gitlab_agent.tools import (  # noqa: E402
    get_file_contents,
    get_merge_request,
    get_merge_request_diffs,
    list_merge_requests,
)


class ListMergeRequestsTest(unittest.TestCase):
    def test_returns_three_open_mrs(self) -> None:
        payload = list_merge_requests()
        self.assertEqual(payload["project_id"], "acme/payments-api")
        iids = [m["iid"] for m in payload["merge_requests"]]
        self.assertEqual(iids, [412, 418, 420])
        for mr in payload["merge_requests"]:
            self.assertEqual(mr["state"], "opened")

    def test_unknown_state_filters_everything_out(self) -> None:
        payload = list_merge_requests(state="merged")
        self.assertEqual(payload["merge_requests"], [])


class GetMergeRequestTest(unittest.TestCase):
    def test_418_is_a_failing_draft(self) -> None:
        mr = get_merge_request(merge_request_iid=418)
        self.assertTrue(mr["found"])
        self.assertTrue(mr["draft"])
        self.assertIn("do-not-merge", mr["labels"])
        self.assertEqual(mr["description"], "")
        self.assertEqual(mr["head_pipeline"]["status"], "failed")

    def test_missing_is_not_found_without_leaking_detail(self) -> None:
        mr = get_merge_request(merge_request_iid=999)
        self.assertFalse(mr["found"])
        self.assertNotIn("title", mr)

    def test_returned_collections_are_copies(self) -> None:
        """Mutating the returned labels must not corrupt the fixture."""
        mr = get_merge_request(merge_request_iid=418)
        mr["labels"].append("tampered")
        fresh = get_merge_request(merge_request_iid=418)
        self.assertNotIn("tampered", fresh["labels"])


class GetMergeRequestDiffsTest(unittest.TestCase):
    def test_418_counts_and_sensitive_path(self) -> None:
        diffs = get_merge_request_diffs(merge_request_iid=418)
        self.assertEqual(diffs["files_changed"], 14)
        self.assertEqual(diffs["total_additions"], 921)
        paths = [c["new_path"] for c in diffs["changes"]]
        self.assertIn("config/secrets.yaml", paths)

    def test_missing_diff_is_empty_not_found(self) -> None:
        diffs = get_merge_request_diffs(merge_request_iid=999)
        self.assertFalse(diffs["found"])
        self.assertEqual(diffs["changes"], [])
        self.assertEqual(diffs["files_changed"], 0)


class GetFileContentsTest(unittest.TestCase):
    def test_codeowners_present(self) -> None:
        res = get_file_contents(file_path="CODEOWNERS")
        self.assertTrue(res["found"])
        self.assertIn("@acme/security-team", res["content"])

    def test_missing_file_not_found(self) -> None:
        res = get_file_contents(file_path="does/not/exist.txt")
        self.assertFalse(res["found"])
        self.assertNotIn("content", res)


class ExtractIidTest(unittest.TestCase):
    def test_bang_reference(self) -> None:
        self.assertEqual(_extract_iid("Should I merge MR !418 into main?"), 418)

    def test_bare_number(self) -> None:
        self.assertEqual(_extract_iid("can I merge 412?"), 412)

    def test_no_number(self) -> None:
        self.assertIsNone(_extract_iid("should I merge?"))
        self.assertIsNone(_extract_iid(""))

    def test_bang_reference_wins_over_incidental_number(self) -> None:
        # Regression: an explicit "!418" must beat a stray number that
        # appears earlier in the sentence (a year, a branch, an issue ref).
        self.assertEqual(_extract_iid("merge into release-2024 the MR !418"), 418)
        self.assertEqual(_extract_iid("closes #389, should I merge !418?"), 418)


class CodeownersMatchTest(unittest.TestCase):
    def test_catch_all(self) -> None:
        self.assertTrue(_codeowners_match("*", "any/path.txt"))

    def test_glob_directory(self) -> None:
        self.assertTrue(_codeowners_match("src/auth/*", "src/auth/jwt.js"))
        self.assertFalse(_codeowners_match("src/auth/*", "src/charges/charge.js"))

    def test_trailing_slash_directory(self) -> None:
        # Regression: GitLab treats "config/" as a directory prefix.
        self.assertTrue(_codeowners_match("config/", "config/secrets.yaml"))
        self.assertTrue(_codeowners_match("config/", "config/nested/deep.yaml"))
        self.assertFalse(_codeowners_match("config/", "configfile.txt"))

    def test_exact_path(self) -> None:
        self.assertTrue(_codeowners_match("package.json", "package.json"))
        self.assertFalse(_codeowners_match("package.json", "src/package.json"))

    def test_last_pattern_wins(self) -> None:
        rules = _parse_codeowners(
            "*            @everyone\n"
            "config/      @security\n"
        )
        match = _match_owner_rule("config/secrets.yaml", rules)
        self.assertIsNotNone(match)
        assert match is not None  # for type-checkers
        self.assertEqual(match[1], ["@security"])

    def test_unmatched_path_returns_none_when_no_catch_all(self) -> None:
        rules = _parse_codeowners("src/auth/*   @security\n")
        self.assertIsNone(_match_owner_rule("README.md", rules))


class TriageVerdictTest(unittest.TestCase):
    def test_block_quotes_verbatim_evidence(self) -> None:
        text = ask("Should I merge MR !418 into main?").final_text or ""
        upper = text.upper()
        for section in ("VERDICT", "WHY", "RISKS", "REVIEWERS", "NEXT STEP"):
            self.assertIn(section, upper)
        self.assertIn("BLOCK", upper)
        for evidence in (
            "!418",
            "failed",
            "do-not-merge",
            "config/secrets.yaml",
            "@acme/security-team",
            "14",
            "921",
        ):
            self.assertIn(evidence, text)

    def test_approve_for_clean_mr(self) -> None:
        text = ask("can I merge !412?").final_text or ""
        self.assertIn("APPROVE", text.upper())
        self.assertIn("!412", text)
        self.assertIn("@acme/payments-team", text)
        # Must not drag in the failing MR's evidence.
        self.assertNotIn("do-not-merge", text)
        self.assertNotIn("config/secrets.yaml", text)

    def test_unknown_mr_has_no_hallucinated_evidence(self) -> None:
        text = ask("should I merge !999?").final_text or ""
        self.assertIn("UNKNOWN", text.upper())
        self.assertIn("999", text)
        self.assertNotIn("BLOCK", text.upper())
        self.assertNotIn("APPROVE", text.upper())
        self.assertNotIn("config/secrets.yaml", text)
        self.assertNotIn("@acme/security-team", text)

    def test_no_iid_asks_for_one(self) -> None:
        text = ask("should I merge?").final_text or ""
        self.assertIn("UNKNOWN", text.upper())
        self.assertIn("NEXT STEP", text.upper())


if __name__ == "__main__":
    unittest.main()
