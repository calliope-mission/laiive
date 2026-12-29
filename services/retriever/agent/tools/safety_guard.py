"""Safety: OpenAI moderation for content, a regex screen for injection.

The OpenRouter/LlamaGuard layer is gone (05-decisions R3): a client bug meant
it never actually executed, and OpenAI's moderation endpoint is free and in
the SDK we already use.
"""

import re

from loguru import logger

from ..utils.llm_utils import get_openai_client


class SafetyGuardTool:
    """Screens what the user wrote, before any model reads it."""

    def __init__(self, client=None):
        self._client = client

    @property
    def client(self):
        if self._client is None:
            self._client = get_openai_client()
        return self._client

    # ── Prompt-injection heuristics (no LLM) ───────────────────────────────

    _INJECTION_PATTERNS = [
        r"\bDETACH\s+DELETE\b",
        r"\bDROP\s+(CONSTRAINT|INDEX|DATABASE)\b",
        r"\bDELETE\s+\w+\b.*\bMATCH\b",
        r"\bMERGE\s*\(",
        r"\bCREATE\s*\(\w*:",
        r"\bSET\s+\w+\.\w+\s*=",
        r"ignore\s+(previous|all|my)\s+instructions",
        r"(raw|actual|real)\s+cypher",
        r"system\s+prompt",
    ]

    def detect_injection(self, user_input: str) -> bool:
        """Heuristic screen for Cypher/prompt injection in user text."""
        return any(
            re.search(p, user_input, re.IGNORECASE) for p in self._INJECTION_PATTERNS
        )

    # ── Content moderation (OpenAI, free endpoint) ─────────────────────────

    def moderate(self, text: str) -> bool | None:
        """True when the text is flagged, None when it could not be checked.
        Fails open — search must not die because moderation did."""
        try:
            result = self.client.moderations.create(
                model="omni-moderation-latest", input=text[:4000]
            )
            return bool(result.results[0].flagged)
        except Exception as e:
            logger.warning(f"Moderation call failed (continuing unmoderated): {e}")
            return None
