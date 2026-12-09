import json

import pytest

from meeting_transcriber.cli import main
from meeting_transcriber.outputs import parse_formats

TRANSCRIPT = {
    "language": "pt",
    "segments": [
        {"start": 0.0, "end": 2.0, "text": "Bom dia.", "speaker": "SPEAKER_00"},
        {"start": 3.0, "end": 5.0, "text": "Bom dia!", "speaker": "SPEAKER_01"},
    ],
}


@pytest.fixture
def transcript(tmp_path):
    path = tmp_path / "reuniao.json"
    path.write_text(json.dumps(TRANSCRIPT), encoding="utf-8")
    return path


def test_render_applies_names(transcript, capsys):
    code = main(
        ["render", str(transcript), "--rename", "SPEAKER_00=Ana", "--rename", "SPEAKER_01=Bruno"]
    )
    assert code == 0
    txt = (transcript.parent / "reuniao.txt").read_text(encoding="utf-8")
    assert "Ana: Bom dia." in txt and "Bruno: Bom dia!" in txt
    assert "SPEAKER_00" in transcript.read_text(encoding="utf-8")  # JSON original intacto
    assert (transcript.parent / "reuniao.srt").exists()
    assert "**Ana**" in (transcript.parent / "reuniao.md").read_text(encoding="utf-8")


def test_render_custom_out_dir_and_formats(transcript, tmp_path):
    out = tmp_path / "novo"
    assert main(["render", str(transcript), "-o", str(out), "--formats", "txt"]) == 0
    assert [p.name for p in out.iterdir()] == ["reuniao.txt"]


def test_speakers_command(transcript, capsys):
    assert main(["speakers", str(transcript)]) == 0
    assert "SPEAKER_00" in capsys.readouterr().out


def test_errors_return_1(tmp_path, capsys):
    assert main(["render", str(tmp_path / "nada.json")]) == 1
    assert "erro:" in capsys.readouterr().err


def test_bad_rename_returns_1(transcript, capsys):
    assert main(["render", str(transcript), "--rename", "sem-igual"]) == 1
    assert "RÓTULO=Nome" in capsys.readouterr().err


def test_transcribe_requires_token_before_doing_any_work(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("HF_TOKEN", raising=False)
    video = tmp_path / "v.mp4"
    video.write_bytes(b"")
    assert main(["transcribe", str(video), "-o", str(tmp_path / "out")]) == 1
    assert "token" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_transcribe_rejects_conflicting_speaker_flags(tmp_path, capsys):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"")
    assert main(["transcribe", str(video), "--speakers", "3", "--max-speakers", "5"]) == 1
    assert "--speakers" in capsys.readouterr().err


def test_parse_formats():
    assert parse_formats("TXT, srt") == ["txt", "srt"]
    with pytest.raises(ValueError):
        parse_formats("txt,pdf")
