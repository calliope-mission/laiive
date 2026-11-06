from unittest.mock import Mock

from laiive_shared.genres import guess_genres


def _client(content: str) -> Mock:
    reply = Mock()
    reply.choices = [Mock()]
    reply.choices[0].message.content = content
    client = Mock()
    client.chat.completions.create.return_value = reply
    return client


def test_only_a_sure_guess_with_a_reason_is_kept():
    client = _client(
        '{"genres": ['
        '{"i": 0, "genre": "Techno", "confidence": "high", "why": "known act: techno"},'
        '{"i": 1, "genre": "rock", "confidence": "low", "why": "venue"},'
        '{"i": 2, "genre": "jazz", "confidence": "high", "why": ""},'
        '{"i": 3, "genre": "live", "confidence": "high", "why": "stated: live"},'
        '{"i": 9, "genre": "pop", "confidence": "high", "why": "known act: pop"}]}'
    )
    events = [{"name": n} for n in ("Carl Craig", "Eva", "Trio", "Live!")]
    assert guess_genres(client, "m", events) == {0: "techno"}


def test_a_failed_call_guesses_nothing():
    client = Mock()
    client.chat.completions.create.side_effect = RuntimeError("down")
    assert guess_genres(client, "m", [{"name": "x"}]) == {}
