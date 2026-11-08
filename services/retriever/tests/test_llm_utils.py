"""The client factory: Claude behind the OpenAI call shape, and the knobs each
model takes (docs/plans/done/model-bench.md step 9)."""

from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from openai import OpenAI

from agent.utils import llm_utils
from agent.utils.llm_utils import AnthropicChat, get_openai_client, sampling


def _claude(text):
    client = Mock()
    client.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="text", text=text)]
    )
    return client


def test_system_prompt_moves_out_and_a_later_system_message_stays():
    client = _claude("{}")
    messages = [
        {"role": "system", "content": "be brief"},
        {"role": "user", "content": "hi"},
        {"role": "system", "content": "context"},
    ]
    AnthropicChat(client).chat.completions.create(
        model="claude-haiku-5-5", messages=messages, temperature=0
    )
    kwargs = client.messages.create.call_args.kwargs
    assert kwargs["system"] == "be brief"
    assert kwargs["messages"] == messages[1:]
    assert kwargs["thinking"] == {"type": "disabled"}
    assert "temperature" not in kwargs


def test_json_is_cut_out_of_a_fence():
    reply = AnthropicChat(_claude('```json\n{"a": 1}\n```')).create(
        model="claude-haiku-5-5",
        messages=[{"role": "user", "content": "x"}],
        response_format={"type": "json_object"},
    )
    assert reply.choices[0].message.content == '{"a": 1}'


def test_plain_text_is_left_alone():
    reply = AnthropicChat(_claude("see {this}.")).create(
        model="claude-haiku-5-5", messages=[{"role": "user", "content": "x"}]
    )
    assert reply.choices[0].message.content == "see {this}."


def test_no_streaming():
    with pytest.raises(NotImplementedError):
        AnthropicChat(_claude("")).create(model="m", messages=[], stream=True)


@patch.object(
    llm_utils.settings, "anthropic_api_key", "test-key"
)  # pragma: allowlist secret
def test_factory_routes_by_model_name():
    assert isinstance(get_openai_client("claude-haiku-5-5"), AnthropicChat)
    assert isinstance(get_openai_client("gpt-6-luna"), OpenAI)
    assert isinstance(get_openai_client(), OpenAI)


def test_claude_without_a_key_fails_at_startup():
    with patch.object(llm_utils.settings, "anthropic_api_key", ""):
        with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
            get_openai_client("claude-haiku-5-5")


def test_sampling():
    assert sampling("", 0) == {"temperature": 0}
    assert sampling("none", 0.7) == {"reasoning_effort": "none", "temperature": 0.7}
    assert sampling("low", 0) == {"reasoning_effort": "low"}
