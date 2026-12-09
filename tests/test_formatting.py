import pytest

from meeting_transcriber.formatting import (
    UNKNOWN,
    apply_names,
    format_timestamp,
    merge_turns,
    render_md,
    render_srt,
    render_txt,
    segments_to_turns,
)

SEGMENTS = [
    {"start": 0.0, "end": 2.0, "text": " Bom dia, pessoal.", "speaker": "SPEAKER_00"},
    {"start": 2.5, "end": 4.0, "text": "Vamos começar.", "speaker": "SPEAKER_00"},
    {"start": 4.2, "end": 6.0, "text": "Bom dia!", "speaker": "SPEAKER_01"},
    {"start": 20.0, "end": 22.0, "text": "Pergunta rápida.", "speaker": "SPEAKER_00"},
    {"start": 22.5, "end": 23.0, "text": "Sem falante."},
    {"start": 24.0, "end": 25.0, "text": "   "},
]


def test_format_timestamp():
    assert format_timestamp(0) == "00:00:00"
    assert format_timestamp(3725.9) == "01:02:05"
    assert format_timestamp(3725.9, srt=True) == "01:02:05,900"
    assert format_timestamp(-3) == "00:00:00"


def test_segments_to_turns_skips_empty_and_labels_unknown():
    turns = segments_to_turns(SEGMENTS)
    assert len(turns) == 5
    assert turns[0].text == "Bom dia, pessoal."
    assert turns[-1].speaker == UNKNOWN


def test_merge_turns_joins_same_speaker_within_gap():
    turns = merge_turns(SEGMENTS, max_gap=1.5)
    assert [t.speaker for t in turns] == ["SPEAKER_00", "SPEAKER_01", "SPEAKER_00", UNKNOWN]
    assert turns[0].text == "Bom dia, pessoal. Vamos começar."
    assert (turns[0].start, turns[0].end) == (0.0, 4.0)


def test_merge_turns_respects_gap():
    turns = merge_turns(SEGMENTS[:2], max_gap=0.1)
    assert len(turns) == 2


def test_merge_turns_sorts_input():
    turns = merge_turns(list(reversed(SEGMENTS[:3])))
    assert turns[0].start == 0.0


def test_apply_names_does_not_mutate_and_keeps_unmapped():
    renamed = apply_names(SEGMENTS, {"SPEAKER_00": "Ana"})
    assert renamed[0]["speaker"] == "Ana"
    assert renamed[2]["speaker"] == "SPEAKER_01"
    assert renamed[4]["speaker"] == UNKNOWN
    assert SEGMENTS[0]["speaker"] == "SPEAKER_00"


def test_render_txt():
    text = render_txt(merge_turns(apply_names(SEGMENTS, {"SPEAKER_00": "Ana"})))
    assert text.startswith("[00:00:00] Ana: Bom dia, pessoal. Vamos começar.\n\n")
    assert "[00:00:04] SPEAKER_01: Bom dia!" in text


def test_render_srt():
    srt = render_srt(segments_to_turns(SEGMENTS[:2]))
    assert srt.startswith("1\n00:00:00,000 --> 00:00:02,000\nSPEAKER_00: Bom dia, pessoal.\n")
    assert "\n2\n00:00:02,500 --> 00:00:04,000\n" in srt


def test_render_md():
    md = render_md(merge_turns(SEGMENTS[:3]), title="reuniao")
    assert md.startswith("# reuniao\n")
    assert "**SPEAKER_01** · `00:00:04`" in md


@pytest.mark.parametrize("seconds", [0.0004, 59.9996])
def test_format_timestamp_rounding_never_overflows(seconds):
    assert format_timestamp(seconds, srt=True).count(":") == 2
