"""The one client factory: OpenAI, or Claude behind the same call shape."""

from types import SimpleNamespace

import anthropic
from openai import OpenAI

from config import settings

# Attempts per call, not retries on top of them. This used to be a tenacity
# ladder around two wrapper functions, retrying RateLimitError, APITimeoutError
# and APIConnectionError with exponential backoff - which is exactly what the
# SDK does for those three when max_retries is set, so the ladder was a second
# one nested inside the first. The wrappers were also the seam the tests
# patched; they inject a Mock client instead now.
MAX_RETRIES = 3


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
        reply = self.client.messages.create(
            model=model,
            max_tokens=4096,
            thinking={"type": "disabled"},
            messages=messages,
            **kwargs,
        )
        text = "".join(b.text for b in reply.content if b.type == "text")
        # json_object has no Claude twin: the prompts ask for JSON, and this
        # cuts any fence or sentence around the object.
        if response_format and (start := text.find("{")) >= 0:
            text = text[start : text.rfind("}") + 1]
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=text))]
        )


def get_openai_client(model: str = "") -> OpenAI | AnthropicChat:
    """The client every call in this service is made with; a `claude-` model
    gets Claude, anything else OpenAI (an OpenRouter slug in the bench too:
    tests/bench_plugin.py patches `OpenAI` here).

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
                api_key=settings.anthropic_api_key, max_retries=MAX_RETRIES
            )
        )
    return OpenAI(api_key=settings.openai_api_key, max_retries=MAX_RETRIES)


def sampling(effort: str, temperature: float) -> dict:
    """The knobs a model takes: a reasoning model gets `reasoning_effort` and
    refuses a temperature unless the effort is "none"; an empty effort (gpt-4o,
    the rollback) gets the temperature alone."""
    if not effort:
        return {"temperature": temperature}
    if effort == "none":
        return {"reasoning_effort": effort, "temperature": temperature}
    return {"reasoning_effort": effort}
