"""Cut a recording before it is paid for.

Whisper bills by the second, and the size cap in laiive_shared.speech does not
bound seconds: 8 MiB of low-bitrate audio is hours of it
(docs/plans/done/chat-and-voice-limits.md, step 3).
"""

import subprocess
import tempfile
from pathlib import Path

# The chat's recorder stops at 60 s; the rest is slack for its timer.
MAX_SECONDS = 90
TIMEOUT_SECONDS = 20

# What laiive_shared.speech.ALLOWED_AUDIO_SUFFIXES lets in, as ffmpeg's demuxers.
# The bytes are a stranger's: without the list, a playlist named .webm would make
# ffmpeg open the files and addresses it names.
FORMATS = "matroska,webm,ogg,mp3,mov,mp4,m4a,3gp,3g2,mj2,wav,mpeg,flac"


def first_seconds(audio: bytes, seconds: int = MAX_SECONDS) -> bytes:
    """The start of a recording, as 16 kHz mono WAV (what Whisper works on).

    Decoded, not cut by the file's own timestamps: a file can lie about those,
    so the length is counted in samples. Raises ValueError for bytes that are no
    recording. A missing ffmpeg raises too: no cut, no paid call.
    """
    with tempfile.TemporaryDirectory() as folder:
        # Files, not pipes: an .m4a can keep its index at the end, and a WAV
        # header needs its length written back.
        source, target = Path(folder, "in"), Path(folder, "out.wav")
        source.write_bytes(audio)
        command = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "1"]
        command += ["-protocol_whitelist", "file", "-format_whitelist", FORMATS]
        command += ["-i", str(source), "-map", "0:a:0"]
        command += ["-af", "aresample=16000,asetpts=N/SR/TB", "-ac", "1"]
        command += ["-t", str(seconds), "-c:a", "pcm_s16le", str(target)]
        try:
            subprocess.run(
                command, check=True, capture_output=True, timeout=TIMEOUT_SECONDS
            )
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            raise ValueError("Could not read the recording") from e
        return target.read_bytes()
