# gemini-gitlab-agent

A Gemini 2.0 Flash agent on Vertex AI that audits **GitLab** merge requests for AI-generated content via the official **GitLab Duo MCP server**, with an optional **agent-safety-mcp** guardrail layer.

Built for the Google Cloud Rapid Agent Hackathon — GitLab track.

## Architecture

```
+--------------+          +---------------------+
|   Browser    |  chat    |  ADK web UI on      |
|  (judge)     +--------->|  Cloud Run          |
+--------------+          +----------+----------+
                                     |
                                     | function-calling loop
                                     v
                          +----------+----------+
                          |  Gemini 2.0 Flash   |
                          |  on Vertex AI       |
                          +----------+----------+
                                     |
                  HTTP MCP           |        HTTP MCP
        +------------------+         |         +-----------------------+
        | GitLab Duo MCP   |<--------+-------->| agent-safety-mcp      |
        | /api/v4/mcp      |                   | (optional guardrails) |
        +--------+---------+                   +-----------------------+
                 |
                 | Personal access token (api scope)
                 v
        +--------+---------+
        | GitLab           |
        | projects + MRs   |
        +------------------+
```

- **Official MCP**: targets the GitLab Duo MCP endpoint (beta in GitLab 18.6+).
- **AI-content audit**: the system prompt forces a per-hunk heuristic scan with cited evidence.
- **Safety layer**: validate_args / check_egress / diff_snapshot live in a separate MCP service for layered defense.

## Local dev

Requires Python 3.11+. Create a GitLab personal access token with `api` scope at `<gitlab-host>/-/user_settings/personal_access_tokens`.

```bash
pip install -e .
export GITLAB_HOST='https://gitlab.com'   # or your self-hosted host
export GITLAB_TOKEN='glpat-...'
export GOOGLE_GENAI_USE_VERTEXAI=TRUE
export GOOGLE_CLOUD_PROJECT=<your-project>
export GOOGLE_CLOUD_LOCATION=us-central1
# Optional: layer on the safety guardrails
export AGENT_SAFETY_MCP_URL=https://agent-safety-mcp-444075785245.us-central1.run.app/mcp

adk web .
```

Then open http://localhost:8000.

## Deploy to Cloud Run

```bash
adk deploy cloud_run --project="$GOOGLE_CLOUD_PROJECT" \
  --region=us-central1 --service_name=gitlab-agent \
  --with_ui --allow_origins='*' .
```

Set the following on the Cloud Run service:
- `GOOGLE_GENAI_USE_VERTEXAI=TRUE`
- `GOOGLE_CLOUD_PROJECT`
- `GOOGLE_CLOUD_LOCATION`
- `GITLAB_HOST`
- `GITLAB_TOKEN`
- `AGENT_SAFETY_MCP_URL` (optional)

## What to ask it

Once deployed against a GitLab project with open MRs:

- "List the 5 open MRs in `mygroup/myproject`. For each, score the diff for AI-generated content."
- "For MR !127, post a review-summary note citing the highest-risk hunks."
- "Which contributor has the highest AI-content ratio in their MRs this month?"

The agent calls the GitLab Duo MCP's MR + project + diff tools and grounds every finding in real GitLab data.

## Why this isn't an extension of pre-existing work

The Rapid Agent rules require projects to be newly created during the contest period, not modifications or extensions of earlier work. The agent in this repo is brand new: every Python file in `agent/` was written from scratch during the contest window, and the git history starts inside that window. The two MCP servers it talks to (the GitLab Duo MCP server, published by GitLab, and `agent-safety-mcp`) are consumed strictly over their public MCP protocol interface. There is no fork, no vendored copy, and no source-level modification of either. They are runtime dependencies, in the same sense a Cloud Run service depends on Vertex AI. The novel contribution is the agent itself: the prompt, the AI-content heuristic, the Cloud Run packaging, and the safety-layer composition.

## License

Apache 2.0
