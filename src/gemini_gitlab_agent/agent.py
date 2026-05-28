"""ADK Gemini 2.5 Flash agent that triages GitLab merge requests.

Two modes (toggled by env var GEMINI_GITLAB_STUB):
- "1" (default): the four tools return hand-written fixtures from
  `stubs.py`. Lets reviewers reproduce the demo with zero GitLab setup.
- "0": the agent is wired to the live GitLab MCP server
  (@zereight/mcp-gitlab) over stdio, read-only, via an ADK McpToolset.

Either way the agent's job is identical: read an MR, its diff, its
pipeline, and CODEOWNERS, then return a merge VERDICT with verbatim
evidence.
"""

from __future__ import annotations

from typing import Any

from gemini_gitlab_agent.prompt import SYSTEM_PROMPT
from gemini_gitlab_agent.tools import build_tools


try:
    from google.adk.agents import LlmAgent
    _ADK_AVAILABLE = True
except ImportError:  # pragma: no cover
    _ADK_AVAILABLE = False


AGENT_NAME = "gemini_gitlab_agent"


def build_agent(model: str = "gemini-2.5-flash") -> Any:
    """Build the ADK LlmAgent with the GitLab review tools attached."""
    if not _ADK_AVAILABLE:
        return None
    return LlmAgent(
        model=model,
        name=AGENT_NAME,
        instruction=SYSTEM_PROMPT,
        tools=build_tools(),
    )
