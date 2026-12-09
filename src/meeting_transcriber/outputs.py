"""Gravação dos arquivos de saída (json, txt, md, srt)."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path

from meeting_transcriber.formatting import (
    apply_names,
    merge_turns,
    render_md,
    render_srt,
    render_txt,
    segments_to_turns,
)

FORMATS = ("txt", "md", "srt", "json")


def parse_formats(value: str) -> list[str]:
    formats = [f.strip().lower() for f in value.split(",") if f.strip()]
    invalid = [f for f in formats if f not in FORMATS]
    if invalid or not formats:
        raise ValueError(
            f"Formato(s) inválido(s): {', '.join(invalid) or value!r}. Use: {', '.join(FORMATS)}"
        )
    return formats


def write_outputs(
    result: Mapping,
    out_dir: str | Path,
    stem: str,
    formats: Iterable[str],
    names: Mapping[str, str] | None = None,
) -> list[Path]:
    """Grava os arquivos pedidos em `out_dir`.

    O JSON guarda sempre os rótulos originais (SPEAKER_00...), para que dê para renomear depois
    com `meeting-transcriber render`. txt/md/srt já saem com os nomes aplicados.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    segments = apply_names(result["segments"], names or {})
    written = []

    for fmt in formats:
        path = out / f"{stem}.{fmt}"
        if fmt == "json":
            content = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        elif fmt == "txt":
            content = render_txt(merge_turns(segments))
        elif fmt == "md":
            content = render_md(merge_turns(segments), title=stem)
        elif fmt == "srt":
            content = render_srt(segments_to_turns(segments))
        else:
            raise ValueError(f"Formato desconhecido: {fmt}")
        path.write_text(content, encoding="utf-8")
        written.append(path)
    return written
