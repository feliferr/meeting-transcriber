"""Nomes de falantes: ler `SPEAKER_00=Ana` e resumir quem é quem para facilitar a conferência."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from meeting_transcriber.formatting import UNKNOWN, format_timestamp, segments_to_turns


def parse_rename(pairs: Iterable[str]) -> dict[str, str]:
    """Converte ['SPEAKER_00=Ana', 'SPEAKER_01=Bruno'] em {'SPEAKER_00': 'Ana', ...}."""
    mapping: dict[str, str] = {}
    for pair in pairs:
        label, sep, name = pair.partition("=")
        label, name = label.strip(), name.strip()
        if not sep or not label or not name:
            raise ValueError(f"Formato inválido: {pair!r}. Use RÓTULO=Nome, ex.: SPEAKER_00=Ana")
        mapping[label] = name
    return mapping


@dataclass(frozen=True)
class SpeakerSummary:
    label: str
    seconds: float
    first_start: float
    sample: str


def summarize_speakers(segments: Iterable[Mapping], sample_chars: int = 90) -> list[SpeakerSummary]:
    """Tempo total de fala e um trecho de exemplo (com o instante) de cada falante."""
    stats: dict[str, dict] = {}
    for turn in segments_to_turns(segments):
        info = stats.setdefault(
            turn.speaker, {"seconds": 0.0, "first": turn.start, "sample": turn.text}
        )
        info["seconds"] += max(0.0, turn.end - turn.start)
        if len(info["sample"]) < 30 and len(turn.text) > len(info["sample"]):
            info["sample"], info["first"] = turn.text, turn.start

    summaries = [
        SpeakerSummary(label, v["seconds"], v["first"], v["sample"][:sample_chars])
        for label, v in stats.items()
    ]
    return sorted(summaries, key=lambda s: (s.label == UNKNOWN, -s.seconds))


def format_summary(summaries: Iterable[SpeakerSummary]) -> str:
    lines = []
    for s in summaries:
        minutes = s.seconds / 60
        lines.append(
            f"{s.label:<12} {minutes:6.1f} min   ouça em {format_timestamp(s.first_start)}: "
            f'"{s.sample}"'
        )
    return "\n".join(lines)
