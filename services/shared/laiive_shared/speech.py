"""Speech-to-text, shared by the retriever (public) and pusher (pro).

Both services turn a recording into plain text and then treat it exactly like
typed input, so the transcription call and — more importantly — the size policy
live here rather than being written twice with two different limits.

Like `neo4j_writer`, this module owns no API client: the caller passes its own,
which keeps each service's test patching in one place.
"""

import math
from typing import Any

from opentelemetry.trace import get_tracer

# whisper-1 bills a recording by its length ($0.006 a minute), so it reports no
# tokens and Phoenix costs it at $0. `transcribe` counts each started second as
# one prompt token on its own span, and the whisper-1 price in the retriever's
# agent/scripts/evals/traces.py turns that into dollars.
# ponytail: Phoenix's token totals then include voice seconds; a cost attribute
# Phoenix reads directly would end that, if one ever exists.
tracer = get_tracer("laiive.speech")

# Whisper's own hard limit is 25 MB. We stop well short of it: a minute of
# webm/opus from a browser is ~1 MB, and anonymous transcription is a metered
# cost the gateway quota alone does not bound (D7).
MAX_AUDIO_BYTES = 8 * 1024 * 1024

# How long one try may wait; the caller's client decides the retries. Set on the
# call because that client's own limit is a chat model's, too short for a recording.
TRANSCRIBE_TIMEOUT_S = 60.0

# Container formats the browser MediaRecorder and mobile clients actually send.
ALLOWED_AUDIO_SUFFIXES = (
    ".webm",
    ".ogg",
    ".oga",
    ".mp3",
    ".mp4",
    ".m4a",
    ".wav",
    ".mpga",
    ".mpeg",
    ".flac",
)


class AudioTooLarge(ValueError):
    """Recording exceeds MAX_AUDIO_BYTES."""


class UnsupportedAudioFormat(ValueError):
    """Filename does not carry a suffix Whisper accepts."""


def validate_audio(audio_bytes: bytes, filename: str) -> None:
    """Raise before spending an API call on something that cannot work."""
    if not audio_bytes:
        raise ValueError("Empty audio data")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise AudioTooLarge(
            f"Recording is {len(audio_bytes) // 1024} kB; the limit is "
            f"{MAX_AUDIO_BYTES // 1024} kB"
        )
    if not filename.lower().endswith(ALLOWED_AUDIO_SUFFIXES):
        raise UnsupportedAudioFormat(
            f"Unsupported audio format: {filename}. "
            f"Send one of {', '.join(ALLOWED_AUDIO_SUFFIXES)}"
        )


def transcribe(client: Any, audio_bytes: bytes, filename: str, model: str) -> str:
    """Validate, then transcribe. Returns the plain transcript."""
    validate_audio(audio_bytes, filename)
    with tracer.start_as_current_span("transcribe") as span:
        response = client.audio.transcriptions.create(
            model=model,
            file=(filename, audio_bytes),
            timeout=TRANSCRIBE_TIMEOUT_S,
        )
        span.set_attributes(
            {
                "openinference.span.kind": "LLM",
                "llm.model_name": model,
                "laiive.audio.bytes": len(audio_bytes),
            }
        )
        usage = getattr(response, "usage", None)
        if getattr(usage, "type", None) == "duration":
            billed = math.ceil(usage.seconds)
            span.set_attributes(
                {
                    "laiive.audio.seconds": usage.seconds,
                    "llm.token_count.prompt": billed,
                    "llm.token_count.total": billed,
                }
            )
    return response.text.strip()
