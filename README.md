# gemini-gitlab-agent

A merge-request review agent built on **Google Cloud Agent Builder
(ADK)**, **Vertex AI Gemini 2.5 Flash**, and the **GitLab MCP server**
(`@zereight/mcp-gitlab`).

You name a merge request ("should I merge !418?"). The agent reads the
MR, its diff, its pipeline status, and the project `CODEOWNERS`, then
returns a merge **VERDICT** with byte-for-byte evidence: the exact
pipeline status, the exact labels, the exact changed file paths, and the
exact owner teams. No paraphrasing.

Built for the Google Cloud Rapid Agent Hackathon, GitLab partner track.
Deadline: 2026-06-11.

## What it does

The agent uses the four read-only operations the GitLab MCP server
exposes:

1. `list_merge_requests(project_id, state)` lists the open MRs.
2. `get_merge_request(project_id, merge_request_iid)` reads the title,
   description, draft flag, labels, `detailed_merge_status`,
   `changes_count`, and head pipeline status.
3. `get_merge_request_diffs(project_id, merge_request_iid)` lists every
   changed file with addition/deletion counts.
4. `get_file_contents(project_id, file_path)` reads `CODEOWNERS` so the
   agent can map each changed path to its owner team (GitLab's
   last-pattern-wins semantics, supporting `*`, `dir/*`, `dir/`, and
   exact-path patterns).

The answer is five labeled sections: **VERDICT**, **WHY**, **RISKS**,
**REVIEWERS**, **NEXT STEP**. Every pipeline status, label, count, file
path, and owner team is byte-for-byte from a tool result. The verdict is
**BLOCK** when the pipeline is not `success`, the MR is Draft, it carries
a `do-not-merge` label, the description is empty, or it touches a
sensitive `config/` path; **APPROVE** only when the pipeline is
`success`, it is not Draft, it has a description, and the diff is small;
otherwise **REVIEW**.

## Demo scenario

Ask: `Should I merge MR !418 into main?`

The agent:
1. Lists three open MRs (`!412`, `!418`, `!420`).
2. Reads `!418` ("Draft: refactor auth middleware"): pipeline `failed`,
   `draft: true`, labels include `do-not-merge`, empty description,
   `changes_count: 14`.
3. Reads the diff: 14 files, 921 additions, including
   `config/secrets.yaml` and `src/auth/middleware.js`.
4. Reads `CODEOWNERS` and maps `src/auth/*` and `config/*` to
   `@acme/security-team`.
5. Returns **VERDICT: BLOCK !418** with the failing pipeline, the
   `do-not-merge` label, `config/secrets.yaml`, and `@acme/security-team`
   all quoted verbatim.

**Live demo:** https://gemini-gitlab-agent-1030412920700.us-central1.run.app
(stub mode, no credentials needed; see `DEPLOY.md`).

## Quickstart (stub mode, zero cloud setup)

```sh
python -m venv .venv
.venv/bin/pip install -e ".[dev]"

# Run the deterministic smoke (no LLM call, no GitLab creds needed)
.venv/bin/python smoke.py

# Run the test suite
.venv/bin/pytest -q
```

Stub mode is the default. The four tools return hand-written fixtures
shaped exactly like the GitLab MCP server's responses, so agent behavior
is identical between stub and real mode.

### Tests with zero dependencies

The deterministic core path (tools, triage renderer, CODEOWNERS matching)
has no third-party imports, so the whole `tests/` suite also runs under
the standard-library test runner with nothing installed:

```sh
GEMINI_GITLAB_STUB=1 python -m unittest discover -s tests
```

The one test that builds the ADK `LlmAgent` self-skips when `google-adk`
is not present, so this command stays green in a bare interpreter. The
`ci` GitHub Actions workflow runs exactly this across Python 3.10-3.12.

## Real mode (live GitLab MCP server + Vertex AI Gemini)

In real mode the agent is wired to the live GitLab MCP server over stdio
via an ADK `McpToolset`. Set:

```sh
# Switch off stub mode -> the agent uses the GitLab MCP server
export GEMINI_GITLAB_STUB=0

# GitLab (the MCP server reads these)
export GITLAB_TOKEN="<personal-access-token, read_api scope>"
export GITLAB_API_URL="https://gitlab.com/api/v4"

# Vertex AI Gemini
export GOOGLE_CLOUD_PROJECT="my-gcp-project"
export GOOGLE_CLOUD_LOCATION="us-central1"
export GOOGLE_GENAI_USE_VERTEXAI=true
```

The MCP server itself is launched by ADK as:

```sh
npx -y @zereight/mcp-gitlab
```

with `GITLAB_READ_ONLY_MODE=true` so the agent can only read, never
write. Then:

```python
from gemini_gitlab_agent.runner import ask
print(ask("Should I merge MR !418 into main?", use_llm=True).final_text)
```

## Environment variables

| Variable                   | Purpose                                    | Default |
| -------------------------- | ------------------------------------------ | ------- |
| `GEMINI_GITLAB_STUB`       | `1` = fixtures, `0` = live GitLab MCP      | `1`     |
| `GITLAB_TOKEN`             | GitLab PAT (real mode only)                | unset   |
| `GITLAB_API_URL`           | GitLab API base (real mode only)           | `https://gitlab.com/api/v4` |
| `GOOGLE_CLOUD_PROJECT`     | Vertex AI project (LLM path only)          | unset   |
| `GOOGLE_CLOUD_LOCATION`    | Vertex AI region                           | unset   |
| `GOOGLE_GENAI_USE_VERTEXAI`| `true` to use Vertex AI Gemini             | unset   |

## Output contract

Five sections, in order, from `src/gemini_gitlab_agent/prompt.py`.

- **VERDICT**: `BLOCK` / `APPROVE` / `REVIEW` + the MR reference.
- **WHY**: 2-4 sentences, every status/label/count/path verbatim.
- **RISKS**: bulleted risks tied to verbatim file paths or labels.
- **REVIEWERS**: owner teams from CODEOWNERS with the matched path + line.
- **NEXT STEP**: one concrete action.

## Repo layout

```
src/gemini_gitlab_agent/
  __init__.py
  agent.py     # build_agent() -> ADK LlmAgent with GitLab tools
  prompt.py    # 5-section system prompt (VERDICT/WHY/RISKS/...)
  runner.py    # ask() with use_llm toggle for tests vs Vertex AI
  stubs.py     # fixtures shaped like the GitLab MCP server
  tools.py     # 4 tools + real-mode McpToolset wiring
  py.typed     # PEP 561 marker: this package ships type hints

tests/
  conftest.py
  test_tools.py          # the four tools (unittest)
  test_agent.py          # agent build + triage contract (unittest)
  test_unittest_core.py  # runner, iid parsing, CODEOWNERS matching (unittest)

smoke.py        # end-to-end stub-mode smoke test
main.py         # FastAPI entry for Cloud Run
Procfile
pyproject.toml
LICENSE         # MIT
```

## License

MIT, see `LICENSE`.
