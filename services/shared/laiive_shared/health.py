"""The liveness probe, shared by every Python service.

Two endpoints, two audiences:

- ``/livez``   — Fly's machine checks and the compose healthchecks asking "is
  this process wedged?". Zero I/O, always 200. A liveness probe that touches a
  dependency turns *someone else's* outage into a failed check of your own.
- ``/health``  — a human or an uptime monitor asking for detail. Each service
  keeps its own, and it may be as expensive as it likes.

The retriever's ``/health`` calls ``openai.models.list()``; as a liveness probe
across replicas that was tens of needless authenticated API calls a minute, and
an OpenAI blip would have restarted machines that were serving fine.
"""

from fastapi import FastAPI

LIVENESS_PATH = "/livez"


def register_health(app: FastAPI, *, service: str) -> None:
    """Mount ``/livez`` on ``app``."""

    @app.get(LIVENESS_PATH, include_in_schema=False)
    def livez():
        """Process is up. Deliberately checks nothing."""
        return {"status": "ok", "service": service}
