"""Smoke tests for agent build + end-to-end deterministic triage.

Written with the standard-library ``unittest`` framework (no pytest
required). The ADK-construction test is skipped when ``google-adk`` is
not installed, so the core verbatim-contract tests stay green in a
minimal interpreter. CI installs the full deps and exercises the ADK
path. These also run under pytest unchanged.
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

from gemini_gitlab_agent.agent import _ADK_AVAILABLE, build_agent  # noqa: E402
from gemini_gitlab_agent.runner import ask  # noqa: E402


class AgentConstructionTest(unittest.TestCase):
    @unittest.skipUnless(_ADK_AVAILABLE, "google-adk not installed")
    def test_agent_constructs_with_four_tools(self) -> None:
        agent = build_agent()
        self.assertIsNotNone(agent)
        self.assertEqual(agent.name, "gemini_gitlab_agent")
        tools = list(getattr(agent, "tools", []) or [])
        # Four FunctionTool wrappers in stub mode.
        self.assertEqual(len(tools), 4)


class TriageContractTest(unittest.TestCase):
    def test_block_verdict_quotes_verbatim_evidence(self) -> None:
        """The killer test: triaging !418 must BLOCK and quote the failing
        pipeline, the do-not-merge label, the secrets path, the owner team,
        and the diff counts byte-for-byte."""
        text = ask("Should I merge MR !418 into main?").final_text or ""
        upper = text.upper()
        for section in ("VERDICT", "WHY", "RISKS", "REVIEWERS", "NEXT STEP"):
            self.assertIn(section, upper, f"missing section: {section}")
        self.assertIn("BLOCK", upper)
        self.assertIn("!418", text)
        # Verbatim evidence.
        for evidence in (
            "failed",
            "do-not-merge",
            "config/secrets.yaml",
            "@acme/security-team",
            "14",
            "921",
        ):
            self.assertIn(evidence, text)

    def test_approve_verdict_for_clean_mr(self) -> None:
        text = ask("can I merge !412?").final_text or ""
        self.assertIn("APPROVE", text.upper())
        self.assertIn("!412", text)
        # The clean MR is owned by the payments team via CODEOWNERS.
        self.assertIn("@acme/payments-team", text)
        # Must NOT drag in the failing MR's evidence.
        self.assertNotIn("do-not-merge", text)
        self.assertNotIn("config/secrets.yaml", text)

    def test_no_hallucination_for_unknown_mr(self) -> None:
        """Negative test: an MR that does not exist must not get a verdict
        or invented evidence."""
        text = ask("should I merge !999?").final_text or ""
        upper = text.upper()
        self.assertIn("UNKNOWN", upper)
        self.assertIn("999", text)
        # Must not invent the canned evidence.
        self.assertNotIn("config/secrets.yaml", text)
        self.assertNotIn("do-not-merge", text)
        self.assertNotIn("@acme/security-team", text)
        self.assertNotIn("BLOCK", upper)
        self.assertNotIn("APPROVE", upper)


if __name__ == "__main__":
    unittest.main()
