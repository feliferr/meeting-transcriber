import pytest

from meeting_transcriber.speakers import format_summary, parse_rename, summarize_speakers


def test_parse_rename():
    assert parse_rename(["SPEAKER_00=Ana", " SPEAKER_01 = Bruno Lima "]) == {
        "SPEAKER_00": "Ana",
        "SPEAKER_01": "Bruno Lima",
    }
    assert parse_rename([]) == {}


@pytest.mark.parametrize("bad", ["SPEAKER_00", "=Ana", "SPEAKER_00=", ""])
def test_parse_rename_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        parse_rename([bad])


def test_summarize_speakers_orders_by_talk_time_and_unknown_last():
    segments = [
        {"start": 0, "end": 10, "text": "Uma fala bem longa do primeiro.", "speaker": "A"},
        {"start": 10, "end": 70, "text": "Fala mais longa ainda do segundo.", "speaker": "B"},
        {
            "start": 70,
            "end": 200,
            "text": "Sem rótulo, mas é a que mais fala.",
            "speaker": "UNKNOWN",
        },
    ]
    summary = summarize_speakers(segments)
    assert [s.label for s in summary] == ["B", "A", "UNKNOWN"]
    assert summary[0].seconds == 60
    assert "ouça em 00:00:10" in format_summary(summary)
