"""Speech-to-text policy: the size cap and format guard both services rely on.

Voice is public (D7), so these limits are the only thing between an anonymous
caller and a metered Whisper bill — they are checked before the API call, not
after it.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from laiive_shared import speech
from laiive_shared.speech import (
    MAX_AUDIO_BYTES,
    AudioTooLarge,
    UnsupportedAudioFormat,
    transcribe,
    validate_audio,
)


def fake_client(text: str = "  jazz in madrid  ") -> MagicMock:
    client = MagicMock()
    client.audio.transcriptions.create.return_value = MagicMock(text=text)
    return client


class TestValidation:
    def test_accepts_a_normal_recording(self):
        validate_audio(b"x" * 1024, "audio.webm")

    def test_rejects_empty_audio(self):
        with pytest.raises(ValueError):
            validate_audio(b"", "audio.webm")

    def test_rejects_oversized_audio(self):
        with pytest.raises(AudioTooLarge):
            validate_audio(b"x" * (MAX_AUDIO_BYTES + 1), "audio.webm")

    def test_rejects_unknown_container(self):
        with pytest.raises(UnsupportedAudioFormat):
            validate_audio(b"x" * 10, "recording.aiff")

    @pytest.mark.parametrize("name", ["a.webm", "a.MP3", "a.m4a", "a.wav", "a.ogg"])
    def test_accepts_browser_and_mobile_containers(self, name):
        validate_audio(b"x" * 10, name)


class TestTranscribe:
    def test_returns_stripped_text(self):
        client = fake_client()
        text = transcribe(client, b"audio-bytes", "audio.webm", "whisper-1")
        assert text == "jazz in madrid"

    def test_passes_model_and_filename_through(self):
        client = fake_client()
        transcribe(client, b"audio-bytes", "note.m4a", "whisper-1")
        kwargs = client.audio.transcriptions.create.call_args.kwargs
        assert kwargs["model"] == "whisper-1"
        assert kwargs["file"] == ("note.m4a", b"audio-bytes")

    def test_a_recording_gets_a_minute_not_the_chat_models_limit(self):
        client = fake_client()
        transcribe(client, b"audio-bytes", "note.m4a", "whisper-1")
        kwargs = client.audio.transcriptions.create.call_args.kwargs
        assert kwargs["timeout"] == 60.0

    def test_does_not_call_the_api_when_validation_fails(self):
        client = fake_client()
        with pytest.raises(AudioTooLarge):
            transcribe(client, b"x" * (MAX_AUDIO_BYTES + 1), "audio.webm", "whisper-1")
        client.audio.transcriptions.create.assert_not_called()

    def test_puts_size_and_billed_seconds_on_its_span(self, monkeypatch):
        # whisper-1 answers with seconds, not tokens (a real reply of
        # 2026-12-18: UsageDuration(seconds=2.0, type='duration')). Each started
        # second becomes one prompt token for the whisper-1 price in PRICES.
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
            InMemorySpanExporter,
        )

        exporter = InMemorySpanExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        monkeypatch.setattr(speech, "tracer", provider.get_tracer("test"))
        client = fake_client()
        client.audio.transcriptions.create.return_value.usage = SimpleNamespace(
            type="duration", seconds=8.2
        )

        transcribe(client, b"audio-bytes", "audio.webm", "whisper-1")

        (span,) = exporter.get_finished_spans()
        assert span.attributes["llm.model_name"] == "whisper-1"
        assert span.attributes["laiive.audio.bytes"] == len(b"audio-bytes")
        assert span.attributes["laiive.audio.seconds"] == 8.2
        assert span.attributes["llm.token_count.prompt"] == 9
