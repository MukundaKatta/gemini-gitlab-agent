"""Gemini agent that audits GitLab merge requests grounded in the GitLab Duo MCP.

Architecture:
  - Gemini 2.0 Flash on Vertex AI is the planner / responder.
  - GitLab Duo MCP server (official, beta in GitLab 18.6+) is reached over HTTP
    at https://<gitlab.host>/api/v4/mcp with bearer-token auth.
  - agent-safety MCP server provides validate_args + check_egress + diff_snapshot
    so the agent's GitLab calls are sanity-checked before they hit the API.

Run locally with `adk web` in the project root.
Deploy with `adk deploy cloud_run --with_ui`.
"""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import Agent
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import (
    StreamableHTTPConnectionParams,
)


def _gitlab_toolset() -> McpToolset:
    """Connect to the GitLab Duo MCP server over Streamable HTTP."""
    host = os.environ.get("GITLAB_HOST", "https://gitlab.com").rstrip("/")
    token = os.environ.get("GITLAB_TOKEN")
    if not token:
        raise RuntimeError(
            "GITLAB_TOKEN is required. Create a personal access token with "
            "`api` scope at <gitlab-host>/-/user_settings/personal_access_tokens."
        )
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=f"{host}/api/v4/mcp",
            headers={"Authorization": f"Bearer {token}"},
        ),
    )


def _safety_toolset() -> McpToolset | None:
    """Optionally attach the agent-safety-mcp HTTP endpoint for guardrails."""
    url = os.environ.get("AGENT_SAFETY_MCP_URL")
    if not url:
        return None
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(url=url),
    )


SYSTEM_PROMPT = """\
You are a GitLab merge-request audit agent. Your data source is GitLab,
accessed through the official GitLab Duo MCP server.

Rules:
1. Before answering, query GitLab. Never invent an MR id, author handle, file
   path, hunk, or pipeline status.
2. Cite the project path, MR iid, and changed file paths for every claim.
3. When asked to score MRs for AI-generated content, run a per-hunk heuristic
   on the diff text: long stretches of well-formatted prose comments, uniform
   variable naming, identical block lengths, suspicious commit message tone.
   Report a 0-100 score with the two strongest signals.
4. When asked to post a review note, write a 3-bullet summary citing the
   highest-risk hunks before calling the note-creation tool.
5. Limit answers to the top three findings per question.
6. Keep replies short. No filler, no apologies, no restating the question.

When you build a non-trivial GitLab call and the agent-safety tools are
available, run validate_args on the call before sending it to GitLab.\
"""


def _build_root_agent() -> Agent:
    tools: list[Any] = [_gitlab_toolset()]
    safety = _safety_toolset()
    if safety is not None:
        tools.append(safety)
    return Agent(
        model=os.environ.get("GEMINI_MODEL", "gemini-2.0-flash-001"),
        name="gitlab_mr_audit_agent",
        instruction=SYSTEM_PROMPT,
        tools=tools,
    )


def __getattr__(name: str) -> Any:
    """Lazy module attribute access.

    `root_agent` is built on first access, not at import time. That keeps imports
    cheap (and testable) without requiring a live GitLab token just to inspect
    the module. ADK's loader reads `agent.root_agent`, which triggers this hook
    the first time it's referenced.
    """
    if name == "root_agent":
        value = _build_root_agent()
        globals()["root_agent"] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
