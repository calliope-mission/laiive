"""The one client factory: OpenAI, or Claude behind the same call shape."""

import json
from types import SimpleNamespace

import anthropic
from laiive_shared.llm import sampling  # noqa: F401  the callers import it from here
from openai import OpenAI

from config import settings

# Retries the SDK makes after the first try, and how long each try may wait. The
# slowest of 248 production turns' model calls took 6.6 s (2026-12-22). On a
# streamed reply the limit is the wait for the next piece, not the whole reply.
#
# This used to be a tenacity ladder around two wrapper functions, retrying
# RateLimitError, APITimeoutError and APIConnectionError with exponential
# backoff - which is exactly what the SDK does for those three when max_retries
# is set, so the ladder was a second one nested inside the first. The wrappers
# were also the seam the tests patched; they inject a Mock client instead now.
MAX_RETRIES = 1
TIMEOUT_S = 20.0
OFFLINE_TIMEOUT_S = 600.0

# json_object's Claude twin. A forced call of this tool is always a JSON object,
# never prose: on "perfetto!!" Haiku 5.5 answered an Italian sentence 22 times in
# 30 classifications, and the retry then ran a search
# (docs/plans/done/evals-and-monitoring.md E6).
# Not structured outputs: they want every field of every object listed, and the
# classifier's schema is "too complex" for them (2026-11-11). One named field:
# with none, Haiku sometimes wrapped the answer in a made-up key
# ({"$PARAMETER_NAME": {...}}). About 500 more input tokens a call.
JSON_TOOL = {
    "name": "answer",
    "description": "Return the JSON object the system prompt asks for, as `json`.",
    "input_schema": {
        "type": "object",
        "properties": {"json": {"type": "object"}},
        "required": ["json"],
    },
}


def _json_text(block) -> str:
    """The answer tool's `json`, as text; a string is already JSON text."""
    answer = (block.input or {}).get("json", "")
    return answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)


class AnthropicChat:
    """Claude behind the one call the roles make: `chat.completions.create(...)`
    and `.choices[0].message.content` (docs/plans/done/model-bench.md step 9).

    Thinking off and no temperature: that is how the bench measured Haiku 5.5,
    and it refuses a temperature anyway. The first system message is the system
    prompt; a later one stays in place (the clarifier's context), which Claude
    takes as a mid-conversation system message. No streaming: the composer is
    not on Claude.
    """

    def __init__(self, client: anthropic.Anthropic):
        self.client = client
        self.chat = SimpleNamespace(completions=self)

    def create(self, *, model, messages, response_format=None, stream=False, **_):
        if stream:
            raise NotImplementedError("no streaming through AnthropicChat")
        kwargs = {}
        if messages and messages[0]["role"] == "system":
            kwargs["system"], messages = messages[0]["content"], messages[1:]
        if response_format:
            kwargs["tools"] = [JSON_TOOL]
            kwargs["tool_choice"] = {"type": "tool", "name": JSON_TOOL["name"]}
        reply = self.client.messages.create(
            model=model,
            max_tokens=4096,
            thinking={"type": "disabled"},
            messages=messages,
            **kwargs,
        )
        if response_format:
            # No tool call (a cut-off reply) reads as invalid JSON: the caller retries.
            text = next(
                (_json_text(b) for b in reply.content if b.type == "tool_use"), ""
            )
        else:
            text = "".join(b.text for b in reply.content if b.type == "text")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=text))]
        )


def get_openai_client(
    model: str = "", timeout: float = TIMEOUT_S
) -> OpenAI | AnthropicChat:
    """The client every call in this service is made with; a `claude-` model
    gets Claude, anything else OpenAI (an OpenRouter slug in the bench too:
    tests/support/bench_plugin.py patches `OpenAI` here). `timeout` is for the
    offline scripts, whose calls are long; a chat turn never passes it.

    Tracing is not a property of the client:
    `laiive_shared.tracing.setup_tracing` instruments the openai
    module once at startup, so a plain client is traced and the pusher's
    module-level clients are too; the anthropic module the same way.
    """
    if model.startswith("claude-"):
        if not settings.anthropic_api_key:
            raise RuntimeError(f"{model} needs ANTHROPIC_API_KEY")
        return AnthropicChat(
            anthropic.Anthropic(
                api_key=settings.anthropic_api_key,
                max_retries=MAX_RETRIES,
                timeout=timeout,
            )
        )
    return OpenAI(
        api_key=settings.openai_api_key, max_retries=MAX_RETRIES, timeout=timeout
    )
