"""Unit tests for the four agent tools, asserting GitLab-MCP-shaped fields.

Written with the standard-library ``unittest`` framework so they run with
zero third-party dependencies. Stub mode is forced by ``conftest.py`` (and
defensively below) so these run with zero GitLab setup. They also run
under pytest, which discovers ``unittest.TestCase`` subclasses natively.
"""

from __future__ import annotations

import os
import sys
import unittest

# Make ``src/`` importable without an editable install or PYTHONPATH, so
# ``python -m unittest discover -s tests`` works out of the box.
_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
os.environ.setdefault("GEMINI_GITLAB_STUB", "1")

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
        for m in payload["merge_requests"]:
            self.assertEqual(m["state"], "opened")
            self.assertTrue(
                {"iid", "title", "state", "draft", "labels", "web_url"}
                <= set(m.keys())
            )


class GetMergeRequestTest(unittest.TestCase):
    def test_418_is_a_failing_draft(self) -> None:
        mr = get_merge_request(merge_request_iid=418)
        self.assertIs(mr["found"], True)
        self.assertEqual(mr["iid"], 418)
        self.assertEqual(mr["title"], "Draft: refactor auth middleware")
        self.assertIs(mr["draft"], True)
        self.assertIn("do-not-merge", mr["labels"])
        self.assertEqual(mr["description"], "")
        self.assertEqual(mr["changes_count"], "14")
        self.assertEqual(mr["head_pipeline"]["status"], "failed")

    def test_412_is_a_clean_mr(self) -> None:
        mr = get_merge_request(merge_request_iid=412)
        self.assertIs(mr["found"], True)
        self.assertIs(mr["draft"], False)
        self.assertEqual(mr["head_pipeline"]["status"], "success")
        self.assertTrue(mr["description"])  # non-empty

    def test_missing_returns_not_found(self) -> None:
        mr = get_merge_request(merge_request_iid=999)
        self.assertIs(mr["found"], False)
        self.assertNotIn("title", mr)


class GetMergeRequestDiffsTest(unittest.TestCase):
    def test_418_counts_and_sensitive_path(self) -> None:
        diffs = get_merge_request_diffs(merge_request_iid=418)
        self.assertIs(diffs["found"], True)
        self.assertEqual(diffs["files_changed"], 14)
        self.assertEqual(diffs["total_additions"], 921)
        paths = [c["new_path"] for c in diffs["changes"]]
        self.assertIn("config/secrets.yaml", paths)
        self.assertIn("src/auth/middleware.js", paths)

    def test_420_is_a_single_file(self) -> None:
        diffs = get_merge_request_diffs(merge_request_iid=420)
        self.assertEqual(diffs["files_changed"], 1)
        self.assertEqual(diffs["total_additions"], 1)
        self.assertEqual(diffs["changes"][0]["new_path"], "package.json")


class GetFileContentsTest(unittest.TestCase):
    def test_codeowners(self) -> None:
        res = get_file_contents(file_path="CODEOWNERS")
        self.assertIs(res["found"], True)
        self.assertIn("@acme/security-team", res["content"])
        self.assertIn("src/auth/*", res["content"])
        self.assertIn("config/*", res["content"])

    def test_missing_returns_not_found(self) -> None:
        res = get_file_contents(file_path="does/not/exist.txt")
        self.assertIs(res["found"], False)
        self.assertNotIn("content", res)


class CrossToolConsistencyTest(unittest.TestCase):
    def test_diff_paths_map_to_security_team_via_codeowners(self) -> None:
        """The sensitive paths in !418 must be owned by @acme/security-team
        per the CODEOWNERS file the agent reads."""
        diffs = get_merge_request_diffs(merge_request_iid=418)
        paths = [c["new_path"] for c in diffs["changes"]]
        codeowners = get_file_contents(file_path="CODEOWNERS")["content"]
        self.assertIn("src/auth/*        @acme/security-team", codeowners)
        self.assertIn("config/*          @acme/security-team", codeowners)
        self.assertIn("src/auth/middleware.js", paths)
        self.assertIn("config/secrets.yaml", paths)


if __name__ == "__main__":
    unittest.main()
