"""agent/utils/audio.py with the real ffmpeg. It is in the image, not on every
laptop, so this file skips where it is missing."""

import io
import shutil
import wave
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

import agent.api as api_module
from agent.utils.audio import first_seconds

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="no ffmpeg")


def recording(seconds: int, rate: int = 8000) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x01" * rate * seconds)
    return out.getvalue()


def length(wav: bytes) -> float:
    with wave.open(io.BytesIO(wav)) as w:
        assert (w.getframerate(), w.getnchannels()) == (16000, 1)
        return w.getnframes() / w.getframerate()


def test_a_three_minute_recording_reaches_whisper_as_ninety_seconds():
    fake = MagicMock()
    fake.audio.transcriptions.create.return_value = MagicMock(text="jazz")
    with patch.object(api_module, "get_openai_client", return_value=fake):
        response = TestClient(api_module.app).post(
            "/transcribe", files={"file": ("note.wav", recording(180), "audio/wav")}
        )
    assert response.json() == {"text": "jazz"}
    name, sent = fake.audio.transcriptions.create.call_args.kwargs["file"]
    assert name.endswith(".wav")
    assert length(sent) == pytest.approx(90, abs=0.1)


def test_a_short_recording_keeps_its_length():
    assert length(first_seconds(recording(5))) == pytest.approx(5, abs=0.1)


@pytest.mark.parametrize(
    "body",
    [
        b"not audio at all",
        b"#EXTM3U\n#EXTINF:1,\nfile:///etc/passwd\n",
        b"ffconcat version 1.0\nfile /etc/passwd\n",
    ],
)
def test_bytes_that_are_no_recording_are_refused(body):
    with pytest.raises(ValueError):
        first_seconds(body)
