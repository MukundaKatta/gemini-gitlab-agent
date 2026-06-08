"""Programmatic runner for the gemini-gitlab-agent.

Two paths:
- `ask(question, use_llm=True)`: full ADK Runner against Vertex AI
  Gemini 2.5 Flash. Requires GOOGLE_CLOUD_PROJECT and
  GOOGLE_GENAI_USE_VERTEXAI=true in the environment.
- `ask(question, use_llm=False)` (default for tests/smoke): a
  deterministic local tool-chain that walks list_merge_requests ->
  get_merge_request -> get_merge_request_diffs -> get_file_contents and
  renders the same 5-section verdict the LLM would produce. Runs with
  zero GitLab credentials and gives tests a stable assertion target.
"""

from __future__ import annotations

import asyncio
import os
import re
from dataclasses import dataclass, field
from typing import Any

from gemini_gitlab_agent.agent import AGENT_NAME, build_agent
from gemini_gitlab_agent import tools as agent_tools


try:
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types
    _ADK_RUNNER_AVAILABLE = True
except ImportError:  # pragma: no cover
    _ADK_RUNNER_AVAILABLE = False


@dataclass
class AgentResponse:
    final_text: str
    events: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None


# GitLab merge requests are referenced as "!NNN". Prefer an explicit
# bang-prefixed reference; only fall back to a bare integer when the
# question contains no "!NNN" token. This keeps an incidental number in
# the question (a year, a branch like "release-2024", an issue "#389")
# from being mistaken for the MR iid.
_BANG_IID_RE = re.compile(r"!(\d{1,7})\b")
_BARE_IID_RE = re.compile(r"\b(\d{1,7})\b")


def _extract_iid(question: str) -> int | None:
    text = question or ""
    m = _BANG_IID_RE.search(text)
    if m is None:
        m = _BARE_IID_RE.search(text)
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# CODEOWNERS parsing (GitLab last-pattern-wins semantics)
# ---------------------------------------------------------------------------


def _parse_codeowners(content: str) -> list[tuple[str, list[str], str]]:
    """Return (pattern, owners, raw_line) in file order."""
    rules: list[tuple[str, list[str], str]] = []
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        rules.append((parts[0], parts[1:], line))
    return rules


def _codeowners_match(pattern: str, path: str) -> bool:
    """Match a CODEOWNERS pattern against a changed file path.

    Supports the forms that appear in real GitLab CODEOWNERS files:

    - ``*`` catch-all.
    - ``dir/*`` matches everything under ``dir/`` (e.g. ``src/auth/*``).
    - ``dir/`` (trailing slash, no glob) also matches everything under
      ``dir/`` -- GitLab treats a trailing-slash pattern as a directory
      prefix, so ``config/`` owns ``config/secrets.yaml``.
    - an exact path match otherwise.
    """
    if pattern == "*":
        return True
    if pattern.endswith("/*"):
        return path.startswith(pattern[:-1])  # "src/auth/*" -> "src/auth/"
    if pattern.endswith("/"):
        return path.startswith(pattern)  # "config/" -> any path under config/
    return path == pattern


def _match_owner_rule(path: str, rules: list[tuple[str, list[str], str]]):
    """Last matching rule wins (GitLab CODEOWNERS semantics)."""
    matched = None
    for rule in rules:
        if _codeowners_match(rule[0], path):
            matched = rule
    return matched


# ---------------------------------------------------------------------------
# Deterministic local chain (no LLM). Also used as the no-LLM smoke path.
# ---------------------------------------------------------------------------


def _render_no_iid() -> str:
    return (
        "VERDICT: UNKNOWN. No merge request number was provided.\n"
        "WHY: Name a merge request like \"!418\" so I can read its diff, "
        "pipeline, and CODEOWNERS before deciding.\n"
        "RISKS: Not assessed.\n"
        "REVIEWERS: None.\n"
        "NEXT STEP: Re-ask with an MR iid, for example \"should I merge !418?\"."
    )


def _render_not_found(iid: int, open_iids: list[int]) -> str:
    open_str = ", ".join(f"!{i}" for i in open_iids)
    return (
        f"VERDICT: UNKNOWN. No open merge request !{iid} was found in "
        f"{agent_tools.DEFAULT_PROJECT}.\n"
        f"WHY: list_merge_requests returned {open_str} only; !{iid} is not "
        "among the open merge requests, so there is nothing to triage.\n"
        "RISKS: Not assessed; the merge request does not exist or is not open.\n"
        "REVIEWERS: None; there are no changed files to map to CODEOWNERS.\n"
        f"NEXT STEP: Re-check the MR number, or call list_merge_requests to "
        "list the open MRs."
    )


def _assess(mr: dict[str, Any], diffs: dict[str, Any]):
    pipeline = (mr.get("head_pipeline") or {}).get("status", "")
    draft = bool(mr.get("draft"))
    labels = list(mr.get("labels") or [])
    description = (mr.get("description") or "").strip()
    files = diffs.get("changes", []) if diffs.get("found") else []
    paths = [f["new_path"] for f in files]
    total_add = diffs.get("total_additions", 0)
    files_changed = diffs.get("files_changed", len(files))
    sensitive = [p for p in paths if p.startswith("config/")]

    blockers: list[str] = []
    if pipeline and pipeline != "success":
        blockers.append(f'the head pipeline status is "{pipeline}"')
    if draft:
        blockers.append("the merge request is marked Draft")
    if "do-not-merge" in labels:
        blockers.append('it carries the "do-not-merge" label')
    if not description:
        blockers.append("the description is empty")
    if sensitive:
        blockers.append(f"it changes {sensitive[0]}")

    if blockers:
        verdict = "BLOCK"
    elif files_changed > 10 or total_add > 400:
        verdict = "REVIEW"
    else:
        verdict = "APPROVE"
    return verdict, blockers, sensitive, pipeline, files, total_add, files_changed


def _render_reviewers(files: list[dict[str, Any]], codeowners: str) -> str:
    rules = _parse_codeowners(codeowners)
    order: list[str] = []
    by_team: dict[str, dict[str, list[str]]] = {}
    for f in files:
        path = f["new_path"]
        rule = _match_owner_rule(path, rules)
        if rule is None:
            continue
        _, owners, raw_line = rule
        for team in owners:
            if team not in by_team:
                by_team[team] = {"paths": [], "lines": []}
                order.append(team)
            entry = by_team[team]
            entry["paths"].append(path)
            if raw_line not in entry["lines"]:
                entry["lines"].append(raw_line)
    if not order:
        return "REVIEWERS: None matched in CODEOWNERS."
    bullets = []
    for team in order:
        paths = by_team[team]["paths"]
        shown = ", ".join(paths[:3]) + ("..." if len(paths) > 3 else "")
        lines = "; ".join(f'"{ln}"' for ln in by_team[team]["lines"])
        bullets.append(f"- {team} owns {shown} via CODEOWNERS {lines}")
    return "REVIEWERS:\n" + "\n".join(bullets)


def _render_triage(question: str) -> str:
    iid = _extract_iid(question)
    if iid is None:
        return _render_no_iid()

    listing = agent_tools.list_merge_requests()
    open_iids = [m["iid"] for m in listing.get("merge_requests", [])]
    if iid not in open_iids:
        return _render_not_found(iid, open_iids)

    mr = agent_tools.get_merge_request(merge_request_iid=iid)
    if not mr.get("found"):
        return _render_not_found(iid, open_iids)
    diffs = agent_tools.get_merge_request_diffs(merge_request_iid=iid)
    codeowners_res = agent_tools.get_file_contents(file_path="CODEOWNERS")
    codeowners = codeowners_res.get("content", "") if codeowners_res.get("found") else ""

    verdict, blockers, sensitive, pipeline, files, total_add, files_changed = _assess(mr, diffs)
    title = mr.get("title", "")
    pipeline_id = (mr.get("head_pipeline") or {}).get("id", "")

    # WHY
    if verdict == "BLOCK":
        why = (
            "This merge request should not merge because "
            + "; ".join(blockers)
            + f". The diff spans {files_changed} files and {total_add} additions."
        )
    elif verdict == "REVIEW":
        why = (
            f'The head pipeline status is "{pipeline}" and no blocking labels '
            f"are set, but the diff is large ({files_changed} files, "
            f"{total_add} additions), so it needs a human pass before merge."
        )
    else:
        why = (
            f'This merge request is safe to merge: the head pipeline status is '
            f'"{pipeline}", it is not Draft, it has a description, and the diff '
            f"is small ({files_changed} files, {total_add} additions). No "
            "blocking labels are set."
        )

    # RISKS
    risks: list[str] = []
    for p in sensitive:
        f = next((ff for ff in files if ff["new_path"] == p), None)
        if f:
            risks.append(
                f"{p} is modified (+{f['additions']}, -{f['deletions']}); changes "
                "under config/ touch secrets and policy and need security review."
            )
    if pipeline and pipeline != "success":
        risks.append(
            f'Pipeline {pipeline_id} is "{pipeline}"; merging would land code '
            "that did not pass CI."
        )
    if files_changed > 10 or total_add > 400:
        biggest = max(files, key=lambda f: f["additions"]) if files else None
        if biggest:
            risks.append(
                f"Large diff: {files_changed} files, {total_add} additions "
                f"(largest: {biggest['new_path']} +{biggest['additions']}, "
                f"-{biggest['deletions']})."
            )
    if not risks:
        risks.append(
            f'No blocking risks: pipeline "{pipeline}", {files_changed} files, '
            f"{total_add} additions."
        )
    risks_block = "RISKS:\n" + "\n".join(f"- {r}" for r in risks)

    reviewers_block = _render_reviewers(files, codeowners)

    # NEXT STEP
    if verdict == "BLOCK":
        next_step = (
            f"Take !{iid} out of Draft only after pipeline {pipeline_id} is green, "
            "then request review from the CODEOWNERS teams above."
        )
    elif verdict == "REVIEW":
        next_step = (
            f"Ask the CODEOWNERS teams above to review !{iid}, focusing on the "
            "largest files, before merging."
        )
    else:
        next_step = (
            f"Request review from the CODEOWNERS teams above, then merge !{iid} "
            "once they approve."
        )

    return (
        f'VERDICT: {verdict} !{iid} - "{title}"\n'
        f"WHY: {why}\n"
        f"{risks_block}\n"
        f"{reviewers_block}\n"
        f"NEXT STEP: {next_step}"
    )


# ---------------------------------------------------------------------------
# Full ADK Runner path (real Vertex AI Gemini call)
# ---------------------------------------------------------------------------


async def _ainvoke_llm(question: str, *, model: str) -> AgentResponse:
    agent = build_agent(model=model)
    if agent is None or not _ADK_RUNNER_AVAILABLE:
        return AgentResponse(
            final_text="(offline) google-adk not installed; cannot run LLM path.",
            events=[],
            error="ADK not available",
        )
    session_service = InMemorySessionService()
    app_name = AGENT_NAME
    user_id = os.getenv("USER", "demo")
    session = await session_service.create_session(app_name=app_name, user_id=user_id)
    runner = Runner(agent=agent, app_name=app_name, session_service=session_service)
    content = types.Content(role="user", parts=[types.Part(text=question)])
    events: list[dict[str, Any]] = []
    final_text = ""
    async for event in runner.run_async(
        user_id=user_id, session_id=session.id, new_message=content
    ):
        ev = {
            "author":   getattr(event, "author", None),
            "is_final": event.is_final_response() if hasattr(event, "is_final_response") else False,
        }
        if hasattr(event, "content") and event.content is not None:
            parts = getattr(event.content, "parts", []) or []
            ev["text"] = "".join(getattr(p, "text", "") or "" for p in parts)
            if ev["is_final"]:
                final_text = ev["text"]
        events.append(ev)
    return AgentResponse(final_text=final_text, events=events)


def ask(
    question: str,
    *,
    use_llm: bool = False,
    model: str = "gemini-2.5-flash",
) -> AgentResponse:
    """Run the agent on a question.

    use_llm=False (default): deterministic local tool-chain. No cloud
    credentials needed. Used by tests and the smoke script.

    use_llm=True: full Vertex AI Gemini 2.5 Flash call via ADK Runner.
    Requires GOOGLE_CLOUD_PROJECT + GOOGLE_GENAI_USE_VERTEXAI=true.
    """
    if use_llm:
        return asyncio.run(_ainvoke_llm(question, model=model))
    return AgentResponse(final_text=_render_triage(question), events=[])
