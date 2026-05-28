"""Unit tests for the four agent tools, asserting GitLab-MCP-shaped fields.

Stub mode is forced by conftest.py so these run with zero GitLab setup.
"""

from gemini_gitlab_agent.tools import (
    get_file_contents,
    get_merge_request,
    get_merge_request_diffs,
    list_merge_requests,
)


# ---------------------------------------------------------------------------
# Tool 1: list_merge_requests
# ---------------------------------------------------------------------------


def test_list_merge_requests_returns_three_open_mrs():
    payload = list_merge_requests()
    assert payload["project_id"] == "acme/payments-api"
    iids = [m["iid"] for m in payload["merge_requests"]]
    assert iids == [412, 418, 420]
    for m in payload["merge_requests"]:
        assert m["state"] == "opened"
        assert set(m.keys()) >= {"iid", "title", "state", "draft", "labels", "web_url"}


# ---------------------------------------------------------------------------
# Tool 2: get_merge_request
# ---------------------------------------------------------------------------


def test_get_merge_request_418_is_a_failing_draft():
    mr = get_merge_request(merge_request_iid=418)
    assert mr["found"] is True
    assert mr["iid"] == 418
    assert mr["title"] == "Draft: refactor auth middleware"
    assert mr["draft"] is True
    assert "do-not-merge" in mr["labels"]
    assert mr["description"] == ""
    assert mr["changes_count"] == "14"
    assert mr["head_pipeline"]["status"] == "failed"


def test_get_merge_request_412_is_a_clean_mr():
    mr = get_merge_request(merge_request_iid=412)
    assert mr["found"] is True
    assert mr["draft"] is False
    assert mr["head_pipeline"]["status"] == "success"
    assert mr["description"]  # non-empty


def test_get_merge_request_missing_returns_not_found():
    mr = get_merge_request(merge_request_iid=999)
    assert mr["found"] is False
    assert "title" not in mr


# ---------------------------------------------------------------------------
# Tool 3: get_merge_request_diffs
# ---------------------------------------------------------------------------


def test_get_merge_request_diffs_418_counts_and_sensitive_path():
    diffs = get_merge_request_diffs(merge_request_iid=418)
    assert diffs["found"] is True
    assert diffs["files_changed"] == 14
    assert diffs["total_additions"] == 921
    paths = [c["new_path"] for c in diffs["changes"]]
    assert "config/secrets.yaml" in paths
    assert "src/auth/middleware.js" in paths


def test_get_merge_request_diffs_420_is_a_single_file():
    diffs = get_merge_request_diffs(merge_request_iid=420)
    assert diffs["files_changed"] == 1
    assert diffs["total_additions"] == 1
    assert diffs["changes"][0]["new_path"] == "package.json"


# ---------------------------------------------------------------------------
# Tool 4: get_file_contents (CODEOWNERS)
# ---------------------------------------------------------------------------


def test_get_file_contents_codeowners():
    res = get_file_contents(file_path="CODEOWNERS")
    assert res["found"] is True
    assert "@acme/security-team" in res["content"]
    assert "src/auth/*" in res["content"]
    assert "config/*" in res["content"]


def test_get_file_contents_missing_returns_not_found():
    res = get_file_contents(file_path="does/not/exist.txt")
    assert res["found"] is False
    assert "content" not in res


# ---------------------------------------------------------------------------
# Cross-tool consistency
# ---------------------------------------------------------------------------


def test_diff_paths_map_to_security_team_via_codeowners():
    """The sensitive paths in !418 must be owned by @acme/security-team
    per the CODEOWNERS file the agent reads."""
    diffs = get_merge_request_diffs(merge_request_iid=418)
    paths = [c["new_path"] for c in diffs["changes"]]
    codeowners = get_file_contents(file_path="CODEOWNERS")["content"]
    # Both the auth and config rules name the security team.
    assert "src/auth/*        @acme/security-team" in codeowners
    assert "config/*          @acme/security-team" in codeowners
    assert "src/auth/middleware.js" in paths
    assert "config/secrets.yaml" in paths
