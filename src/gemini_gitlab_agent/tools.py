"""The four agent tools: list_merge_requests, get_merge_request,
get_merge_request_diffs, get_file_contents.

These are the read-only operations the @zereight/mcp-gitlab MCP server
exposes. In stub mode (GEMINI_GITLAB_STUB=1, the default) the four
callables return hand-written fixtures from `stubs.py` so reviewers can
reproduce the demo with zero GitLab credentials. In real mode
(GEMINI_GITLAB_STUB=0) `build_tools()` hands the agent an ADK McpToolset
wired to the live GitLab MCP server, so the LLM drives the exact same
operations against a real project.

The four functions are plain callables (they work without ADK, for unit
tests and the deterministic runner). `build_tools()` wraps them for the
agent.
"""

from __future__ import annotations

import os
from typing import Any

from gemini_gitlab_agent import stubs


# Default project for the demo scenario.
DEFAULT_PROJECT = stubs.PROJECT_ID


def _is_stub() -> bool:
    return os.environ.get("GEMINI_GITLAB_STUB", "1") == "1"


# ---------------------------------------------------------------------------
# Tool 1: list_merge_requests
# ---------------------------------------------------------------------------


def list_merge_requests(
    project_id: str = DEFAULT_PROJECT,
    state: str = "opened",
) -> dict[str, Any]:
    """List merge requests on a GitLab project.

    Returns: {"project_id": str, "merge_requests": [{"iid", "title",
    "state", "draft", "labels", "author", "web_url"}, ...]}
    """
    return {
        "project_id":     project_id,
        "merge_requests": stubs.stub_list_merge_requests(project_id, state),
    }


# ---------------------------------------------------------------------------
# Tool 2: get_merge_request
# ---------------------------------------------------------------------------


def get_merge_request(
    project_id: str = DEFAULT_PROJECT,
    merge_request_iid: int = 0,
) -> dict[str, Any]:
    """Fetch one merge request's full detail.

    Returns the MR with `found: True` and fields title, description,
    draft, labels, detailed_merge_status, changes_count, and
    head_pipeline; or `found: False` when the iid is unknown.
    """
    return stubs.stub_get_merge_request(project_id, merge_request_iid)


# ---------------------------------------------------------------------------
# Tool 3: get_merge_request_diffs
# ---------------------------------------------------------------------------


def get_merge_request_diffs(
    project_id: str = DEFAULT_PROJECT,
    merge_request_iid: int = 0,
) -> dict[str, Any]:
    """List the changed files in a merge request.

    Returns: {"project_id", "merge_request_iid", "found", "changes":
    [{"old_path","new_path","additions","deletions"}, ...],
    "files_changed", "total_additions", "total_deletions"}.
    """
    return stubs.stub_get_merge_request_diffs(project_id, merge_request_iid)


# ---------------------------------------------------------------------------
# Tool 4: get_file_contents
# ---------------------------------------------------------------------------


def get_file_contents(
    project_id: str = DEFAULT_PROJECT,
    file_path: str = "CODEOWNERS",
    ref: str = "main",
) -> dict[str, Any]:
    """Read a repository file (used to fetch CODEOWNERS).

    Returns: {"project_id","file_path","ref","found","content"} with
    `found: False` when the path does not exist on that ref.
    """
    return stubs.stub_get_file_contents(project_id, file_path, ref)


# ---------------------------------------------------------------------------
# ADK tool wiring
# ---------------------------------------------------------------------------


def _build_gitlab_mcp_toolset() -> Any:
    """Real mode: connect ADK to the GitLab MCP server over stdio,
    read-only. The LLM then drives the same list / get / diff / file
    operations that the stub callables emulate.

    Import paths for ADK's MCP toolset have shifted across releases; this
    targets google-adk >= 2.x. The toolset is only built in real mode, so
    tests and the offline demo never reach this code.
    """
    from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
    from mcp import StdioServerParameters

    server = StdioServerParameters(
        command="npx",
        args=["-y", "@zereight/mcp-gitlab"],
        env={
            "GITLAB_PERSONAL_ACCESS_TOKEN": os.environ.get("GITLAB_TOKEN", ""),
            "GITLAB_API_URL": os.environ.get("GITLAB_API_URL", "https://gitlab.com/api/v4"),
            # Read-only: the agent reviews, it never writes to GitLab.
            "GITLAB_READ_ONLY_MODE": "true",
            "USE_GITLAB_WIKI": "false",
        },
    )
    return McpToolset(connection_params=StdioConnectionParams(server_params=server))


def build_tools() -> list[Any]:
    """Build the agent's tools.

    Stub mode (default): four ADK FunctionTools over the local callables,
    so the demo runs with zero GitLab credentials. Real mode: a single
    ADK McpToolset bound to the live @zereight/mcp-gitlab server.
    """
    if not _is_stub():
        return [_build_gitlab_mcp_toolset()]
    from google.adk.tools import FunctionTool

    return [
        FunctionTool(func=list_merge_requests),
        FunctionTool(func=get_merge_request),
        FunctionTool(func=get_merge_request_diffs),
        FunctionTool(func=get_file_contents),
    ]
