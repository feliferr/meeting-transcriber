import shutil
import subprocess
import wave

import pytest

from meeting_transcriber.audio import build_extract_cmd, count_audio_tracks, extract_audio

needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe não instalados",
)


def test_build_extract_cmd_selects_track_and_format():
    cmd = build_extract_cmd("a.mp4", "a.wav", track=2)
    assert cmd[cmd.index("-map") + 1] == "0:a:2"
    assert cmd[cmd.index("-ar") + 1] == "16000"
    assert cmd[cmd.index("-ac") + 1] == "1"
    assert "-vn" in cmd
    assert cmd[-1] == "a.wav"


def test_extract_audio_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        extract_audio(tmp_path / "nao_existe.mp4", tmp_path / "out.wav")


@pytest.fixture
def video_with_two_tracks(tmp_path):
    path = tmp_path / "reuniao.mkv"
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=black:s=64x64:d=1",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-f", "lavfi", "-i", "sine=frequency=880:duration=1",
            "-map", "0:v", "-map", "1:a", "-map", "2:a", "-shortest", str(path),
        ],
        check=True,
    )  # fmt: skip
    return path


@needs_ffmpeg
def test_extract_audio_real_file(video_with_two_tracks, tmp_path):
    assert count_audio_tracks(video_with_two_tracks) == 2
    out = extract_audio(video_with_two_tracks, tmp_path / "saida" / "a.wav", track=1)
    with wave.open(str(out)) as wav:
        assert (wav.getnchannels(), wav.getframerate()) == (1, 16000)


@needs_ffmpeg
def test_extract_audio_invalid_track(video_with_two_tracks, tmp_path):
    with pytest.raises(ValueError, match="tem 2"):
        extract_audio(video_with_two_tracks, tmp_path / "a.wav", track=5)
