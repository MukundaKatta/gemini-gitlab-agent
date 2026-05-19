# Cloud Run image: Python only — the GitLab Duo MCP is reached over HTTP at
# https://<gitlab.host>/api/v4/mcp, no local server process required.
FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml ./
COPY agent ./agent
RUN pip install --no-cache-dir .

ENV PORT=8080
EXPOSE 8080

CMD ["adk", "web", "--host=0.0.0.0", "--port=8080", "."]
