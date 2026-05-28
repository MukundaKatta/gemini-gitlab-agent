"""Smoke tests for agent build + end-to-end deterministic triage.

The ADK-construction tests are skipped when google-adk is not installed
so the core verbatim-contract tests stay green in a minimal venv. CI
installs the full deps and exercises the ADK path.
"""

import pytest

from gemini_gitlab_agent.agent import build_agent, _ADK_AVAILABLE
from gemini_gitlab_agent.runner import ask


adk_required = pytest.mark.skipif(
    not _ADK_AVAILABLE, reason="google-adk not installed"
)


@adk_required
def test_agent_constructs_with_four_tools():
    agent = build_agent()
    assert agent is not None
    assert agent.name == "gemini_gitlab_agent"
    tools = list(getattr(agent, "tools", []) or [])
    # Four FunctionTool wrappers in stub mode.
    assert len(tools) == 4


def test_block_verdict_quotes_verbatim_evidence():
    """The killer test: triaging !418 must BLOCK and quote the failing
    pipeline, the do-not-merge label, the secrets path, the owner team,
    and the diff counts byte-for-byte."""
    resp = ask("Should I merge MR !418 into main?")
    text = resp.final_text or ""
    upper = text.upper()
    for section in ("VERDICT", "WHY", "RISKS", "REVIEWERS", "NEXT STEP"):
        assert section in upper, f"missing section: {section}"
    assert "BLOCK" in upper
    assert "!418" in text
    # Verbatim evidence.
    assert "failed" in text
    assert "do-not-merge" in text
    assert "config/secrets.yaml" in text
    assert "@acme/security-team" in text
    assert "14" in text
    assert "921" in text


def test_approve_verdict_for_clean_mr():
    resp = ask("can I merge !412?")
    text = resp.final_text or ""
    assert "APPROVE" in text.upper()
    assert "!412" in text
    # The clean MR is owned by the payments team via CODEOWNERS.
    assert "@acme/payments-team" in text
    # Must NOT drag in the failing MR's evidence.
    assert "do-not-merge" not in text
    assert "config/secrets.yaml" not in text


def test_no_hallucination_for_unknown_mr():
    """Negative test: an MR that does not exist must not get a verdict or
    invented evidence."""
    resp = ask("should I merge !999?")
    text = resp.final_text or ""
    assert "UNKNOWN" in text.upper()
    assert "999" in text
    # Must not invent the canned evidence.
    assert "config/secrets.yaml" not in text
    assert "do-not-merge" not in text
    assert "@acme/security-team" not in text
    assert "BLOCK" not in text.upper()
    assert "APPROVE" not in text.upper()
