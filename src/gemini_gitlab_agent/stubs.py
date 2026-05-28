"""Hand-written fixtures shaped like the GitLab MCP server's tool output.

The shapes mirror the @zereight/mcp-gitlab read-only tools:
`list_merge_requests`, `get_merge_request`, `get_merge_request_diffs`,
and `get_file_contents`. Keeping the shape identical to the real MCP
server lets the four agent tools (in tools.py) hold a single code path
for both stub and real modes.

Every label, pipeline status, file path, count, and owner team the agent
quotes back to the user MUST appear in this file byte-for-byte.
"""

from __future__ import annotations

from typing import Any


PROJECT_ID = "acme/payments-api"


# GitLab CODEOWNERS. Matching is last-pattern-wins, so the auth/config
# rules below override the catch-all `*` for files they cover.
CODEOWNERS = (
    "# CODEOWNERS for acme/payments-api\n"
    "# GitLab matches patterns last-to-first; the last match wins.\n"
    "\n"
    "*                 @acme/payments-api-maintainers\n"
    "package.json      @acme/platform-team\n"
    "src/charges/*     @acme/payments-team\n"
    "config/*          @acme/security-team\n"
    "src/auth/*        @acme/security-team\n"
)


# Three open merge requests on acme/payments-api.
_MERGE_REQUESTS: dict[int, dict[str, Any]] = {
    412: {
        "iid":         412,
        "title":       "Add idempotency keys to the charge endpoint",
        "description": (
            "Adds an Idempotency-Key header to POST /charges so client "
            "retries do not double-charge a card. Closes #389."
        ),
        "state":       "opened",
        "draft":       False,
        "labels":      ["backend", "needs-review"],
        "author":      {"username": "alice"},
        "source_branch": "feat/charge-idempotency",
        "target_branch": "main",
        "web_url":     "https://gitlab.com/acme/payments-api/-/merge_requests/412",
        "detailed_merge_status": "mergeable",
        "changes_count": "2",
        "user_notes_count": 3,
        "head_pipeline": {
            "id":      90412,
            "status":  "success",
            "sha":     "a1b2c3d",
            "web_url": "https://gitlab.com/acme/payments-api/-/pipelines/90412",
        },
    },
    418: {
        "iid":         418,
        "title":       "Draft: refactor auth middleware",
        "description": "",
        "state":       "opened",
        "draft":       True,
        "labels":      ["backend", "auth", "do-not-merge"],
        "author":      {"username": "bob"},
        "source_branch": "wip/auth-refactor",
        "target_branch": "main",
        "web_url":     "https://gitlab.com/acme/payments-api/-/merge_requests/418",
        "detailed_merge_status": "ci_must_pass",
        "changes_count": "14",
        "user_notes_count": 0,
        "head_pipeline": {
            "id":      90418,
            "status":  "failed",
            "sha":     "d4e5f6a",
            "web_url": "https://gitlab.com/acme/payments-api/-/pipelines/90418",
        },
    },
    420: {
        "iid":         420,
        "title":       "Bump lodash from 4.17.20 to 4.17.21",
        "description": "Automated dependency update. See the lodash changelog.",
        "state":       "opened",
        "draft":       False,
        "labels":      ["dependencies"],
        "author":      {"username": "renovate-bot"},
        "source_branch": "renovate/lodash-4.x",
        "target_branch": "main",
        "web_url":     "https://gitlab.com/acme/payments-api/-/merge_requests/420",
        "detailed_merge_status": "mergeable",
        "changes_count": "1",
        "user_notes_count": 1,
        "head_pipeline": {
            "id":      90420,
            "status":  "success",
            "sha":     "b7c8d9e",
            "web_url": "https://gitlab.com/acme/payments-api/-/pipelines/90420",
        },
    },
}


# Changed-file lists per MR. additions sum to changes_count's intent:
# !412 -> 2 files / 44 additions, !418 -> 14 files / 921 additions,
# !420 -> 1 file / 1 addition.
_DIFFS: dict[int, list[dict[str, Any]]] = {
    412: [
        {"old_path": "src/charges/idempotency.js", "new_path": "src/charges/idempotency.js", "new_file": True,  "additions": 38, "deletions": 2},
        {"old_path": "src/charges/charge.js",      "new_path": "src/charges/charge.js",      "new_file": False, "additions": 6,  "deletions": 1},
    ],
    418: [
        {"old_path": "src/auth/middleware.js",          "new_path": "src/auth/middleware.js",          "new_file": False, "additions": 210, "deletions": 180},
        {"old_path": "src/auth/jwt.js",                 "new_path": "src/auth/jwt.js",                 "new_file": False, "additions": 142, "deletions": 96},
        {"old_path": "src/auth/session.js",             "new_path": "src/auth/session.js",             "new_file": False, "additions": 88,  "deletions": 40},
        {"old_path": "src/auth/refresh.js",             "new_path": "src/auth/refresh.js",             "new_file": False, "additions": 64,  "deletions": 12},
        {"old_path": "src/auth/scopes.js",              "new_path": "src/auth/scopes.js",              "new_file": False, "additions": 51,  "deletions": 8},
        {"old_path": "src/auth/index.js",               "new_path": "src/auth/index.js",               "new_file": False, "additions": 44,  "deletions": 30},
        {"old_path": "config/secrets.yaml",             "new_path": "config/secrets.yaml",             "new_file": False, "additions": 12,  "deletions": 0},
        {"old_path": "config/auth.yaml",                "new_path": "config/auth.yaml",                "new_file": False, "additions": 33,  "deletions": 5},
        {"old_path": "test/auth/middleware.test.js",    "new_path": "test/auth/middleware.test.js",    "new_file": False, "additions": 96,  "deletions": 14},
        {"old_path": "test/auth/jwt.test.js",           "new_path": "test/auth/jwt.test.js",           "new_file": False, "additions": 72,  "deletions": 10},
        {"old_path": "test/auth/session.test.js",       "new_path": "test/auth/session.test.js",       "new_file": True,  "additions": 41,  "deletions": 0},
        {"old_path": "docs/auth.md",                    "new_path": "docs/auth.md",                    "new_file": False, "additions": 28,  "deletions": 6},
        {"old_path": "src/middleware/cors.js",          "new_path": "src/middleware/cors.js",          "new_file": False, "additions": 26,  "deletions": 4},
        {"old_path": "package.json",                    "new_path": "package.json",                    "new_file": False, "additions": 14,  "deletions": 2},
    ],
    420: [
        {"old_path": "package.json", "new_path": "package.json", "new_file": False, "additions": 1, "deletions": 1},
    ],
}


# Repository files the agent can read via get_file_contents.
_FILES: dict[str, str] = {
    "CODEOWNERS": CODEOWNERS,
}


# ---------------------------------------------------------------------------
# Stub responses (GitLab-MCP-shaped envelopes)
# ---------------------------------------------------------------------------


def stub_list_merge_requests(project_id: str, state: str = "opened") -> list[dict[str, Any]]:
    """Mirror of the MCP `list_merge_requests` tool: a list of MR summaries."""
    out: list[dict[str, Any]] = []
    for iid in sorted(_MERGE_REQUESTS):
        mr = _MERGE_REQUESTS[iid]
        if state and mr["state"] != state:
            continue
        out.append(
            {
                "iid":           mr["iid"],
                "title":         mr["title"],
                "state":         mr["state"],
                "draft":         mr["draft"],
                "labels":        list(mr["labels"]),
                "author":        dict(mr["author"]),
                "source_branch": mr["source_branch"],
                "target_branch": mr["target_branch"],
                "web_url":       mr["web_url"],
            }
        )
    return out


def stub_get_merge_request(project_id: str, merge_request_iid: int) -> dict[str, Any]:
    """Mirror of the MCP `get_merge_request` tool: full MR detail or a
    found=False envelope when the iid is unknown."""
    mr = _MERGE_REQUESTS.get(int(merge_request_iid))
    if mr is None:
        return {"iid": int(merge_request_iid), "found": False}
    out = {k: v for k, v in mr.items()}
    out["found"] = True
    # deep-copy the mutable bits so callers cannot mutate the fixture.
    out["labels"] = list(mr["labels"])
    out["author"] = dict(mr["author"])
    out["head_pipeline"] = dict(mr["head_pipeline"])
    return out


def stub_get_merge_request_diffs(project_id: str, merge_request_iid: int) -> dict[str, Any]:
    """Mirror of the MCP `get_merge_request_diffs` tool: the changed-file
    list plus rolled-up addition/deletion counts."""
    files = _DIFFS.get(int(merge_request_iid))
    if files is None:
        return {
            "project_id":        project_id,
            "merge_request_iid": int(merge_request_iid),
            "found":             False,
            "changes":           [],
            "files_changed":     0,
            "total_additions":   0,
            "total_deletions":   0,
        }
    return {
        "project_id":        project_id,
        "merge_request_iid": int(merge_request_iid),
        "found":             True,
        "changes":           [dict(f) for f in files],
        "files_changed":     len(files),
        "total_additions":   sum(f["additions"] for f in files),
        "total_deletions":   sum(f["deletions"] for f in files),
    }


def stub_get_file_contents(project_id: str, file_path: str, ref: str = "main") -> dict[str, Any]:
    """Mirror of the MCP `get_file_contents` tool."""
    content = _FILES.get(file_path)
    if content is None:
        return {
            "project_id": project_id,
            "file_path":  file_path,
            "ref":        ref,
            "found":      False,
        }
    return {
        "project_id": project_id,
        "file_path":  file_path,
        "ref":        ref,
        "found":      True,
        "content":    content,
    }
