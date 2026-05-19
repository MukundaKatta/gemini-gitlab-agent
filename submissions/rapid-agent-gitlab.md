# Google Cloud Rapid Agent — GitLab Track submission

**Project name**: gemini-gitlab-agent

**Tagline**: A Gemini 2.0 Flash agent that uses the official GitLab Duo MCP server to score open merge requests for AI-generated content risk and posts reviewer-ready audit summaries.

**Track**: GitLab

## What it does

The agent is an AI-content audit assistant for GitLab merge requests. Every question is answered against real GitLab data through the official Duo MCP server. The agent picks the right MCP tools (list MRs, get diffs, list pipelines, post notes) and Gemini renders the final answer with project / MR-iid / file-path citations.

When asked to score an MR, the agent runs a per-hunk heuristic across the diff — checking for the signals that distinguish AI-generated patches from human-written ones — and surfaces the two strongest reasons behind every score.

A second, optional MCP layer (`agent-safety-mcp`) is attached over Streamable HTTP. When configured, every call the agent emits can be validated and policy-checked before it reaches GitLab.

## How it uses Google Cloud + GitLab

- **Vertex AI**: Gemini 2.0 Flash is the planner / responder. `GOOGLE_GENAI_USE_VERTEXAI=TRUE` routes through Vertex.
- **Google Cloud Agent Builder (ADK)**: the agent is wired with `google.adk.agents.Agent` + `McpToolset` + `StreamableHTTPConnectionParams`. `adk deploy cloud_run --with_ui` produces a hosted chat URL judges can open and try.
- **GitLab Duo MCP**: the official MCP endpoint shipped in GitLab 18.6 (beta). Reached at `<gitlab-host>/api/v4/mcp` with a bearer PAT (`api` scope). Exposes the full surface a reviewer needs: list MRs, get diffs, post notes, inspect pipelines.

## Why GitLab

GitLab is one of the few code-collaboration platforms that ships a first-party MCP server. That makes it the natural place to test "AI-content audit in the merge-request review path." The agent fits straight into a maintainer's existing workflow: ask a question in chat, get cited evidence pulled from real GitLab records, post a structured summary as a review note.

## What the agent will be asked

In the 3-min demo video:

1. "List the 5 open MRs in `mygroup/myproject`. For each, score the diff for AI-generated content."
2. "For MR !127, post a review-summary note citing the highest-risk hunks."
3. "Which contributor has the highest AI-content ratio in their MRs this month?"

The judge sees Gemini decide between GitLab MCP tools, run real reads against the project, and post a real review note that shows up in GitLab.

## Stack

- Google Cloud: **Vertex AI** (Gemini 2.0 Flash) + **Cloud Run** (hosted via `adk deploy cloud_run`)
- GitLab: **GitLab Duo MCP server** (`/api/v4/mcp`, 18.6 beta) with PAT bearer auth
- Python 3.12, google-adk 1.33, mcp 1.x
- Optional second MCP: agent-safety-mcp (validate_args / check_egress / diff_snapshot)

## Links

- Repo: https://github.com/MukundaKatta/gemini-gitlab-agent
- Hosted demo URL: *<filled after Cloud Run deploy>*
- 3-min demo video: *<filled when recorded>*

## Originality

This project was newly created during the contest period. It does not modify any earlier project. It uses the official GitLab Duo MCP server as a third-party dependency, and optionally the author's `agent-safety-mcp` HTTP service, also created within the contest period. No code from earlier projects is forked or embedded; both MCP services are accessed only via their public protocol interfaces.
