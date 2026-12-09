"""Lógica pura de formatação: juntar falas, renomear falantes e gerar txt/md/srt.

Nada aqui importa whisperx/torch, então tudo é testável sem GPU nem modelos.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Turn:
    start: float
    end: float
    speaker: str
    text: str


def format_timestamp(seconds: float, *, srt: bool = False) -> str:
    """`HH:MM:SS` (ou `HH:MM:SS,mmm` no formato SRT)."""
    total_ms = max(0, round(seconds * 1000))
    hours, rest = divmod(total_ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, ms = divmod(rest, 1000)
    if srt:
        return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"
    return f"{hours:02}:{minutes:02}:{secs:02}"


def segments_to_turns(segments: Iterable[Mapping]) -> list[Turn]:
    """Um `Turn` por segmento, sem juntar nada (bom para legendas SRT)."""
    turns = []
    for seg in sorted(segments, key=lambda s: s["start"]):
        text = str(seg.get("text", "")).strip()
        if not text:
            continue
        turns.append(
            Turn(
                start=float(seg["start"]),
                end=float(seg["end"]),
                speaker=seg.get("speaker") or UNKNOWN,
                text=text,
            )
        )
    return turns


def merge_turns(segments: Iterable[Mapping], max_gap: float = 1.5) -> list[Turn]:
    """Junta segmentos consecutivos do mesmo falante quando a pausa é <= `max_gap` segundos."""
    merged: list[Turn] = []
    for turn in segments_to_turns(segments):
        prev = merged[-1] if merged else None
        if prev and prev.speaker == turn.speaker and turn.start - prev.end <= max_gap:
            merged[-1] = Turn(
                prev.start, max(prev.end, turn.end), prev.speaker, f"{prev.text} {turn.text}"
            )
        else:
            merged.append(turn)
    return merged


def apply_names(segments: Iterable[Mapping], names: Mapping[str, str]) -> list[dict]:
    """Devolve cópias dos segmentos com `speaker` trocado conforme `names`."""
    out = []
    for seg in segments:
        copy = dict(seg)
        speaker = copy.get("speaker") or UNKNOWN
        copy["speaker"] = names.get(speaker, speaker)
        out.append(copy)
    return out


def render_txt(turns: Iterable[Turn]) -> str:
    lines = [f"[{format_timestamp(t.start)}] {t.speaker}: {t.text}" for t in turns]
    return "\n\n".join(lines) + "\n"


def render_md(turns: Iterable[Turn], title: str = "Transcrição") -> str:
    parts = [f"# {title}\n"]
    for t in turns:
        parts.append(f"**{t.speaker}** · `{format_timestamp(t.start)}`\n\n{t.text}\n")
    return "\n".join(parts)


def render_srt(turns: Iterable[Turn]) -> str:
    blocks = []
    for i, t in enumerate(turns, start=1):
        start, end = format_timestamp(t.start, srt=True), format_timestamp(t.end, srt=True)
        blocks.append(f"{i}\n{start} --> {end}\n{t.speaker}: {t.text}\n")
    return "\n".join(blocks)
