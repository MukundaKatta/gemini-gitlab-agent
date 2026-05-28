"""gemini-gitlab-agent: ADK Gemini 2.5 Flash agent that triages GitLab
merge requests. It reads an MR, its diff, its pipeline status, and the
project CODEOWNERS, then returns a merge VERDICT with byte-for-byte
verbatim evidence (file paths, labels, pipeline status, owner teams)."""

__version__ = "0.1.0"
