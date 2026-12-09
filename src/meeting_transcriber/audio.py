"""Extração do áudio de um vídeo com ffmpeg.

O vídeo pode ter vários GB, mas só o áudio importa: em WAV mono 16 kHz são ~115 MB por hora.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


def build_extract_cmd(src: str | Path, dst: str | Path, track: int = 0) -> list[str]:
    """Monta o comando ffmpeg que gera WAV mono 16 kHz a partir da faixa de áudio `track`."""
    return [
        "ffmpeg",
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-vn",
        "-map",
        f"0:a:{track}",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(dst),
    ]


def _require(tool: str) -> None:
    if shutil.which(tool) is None:
        raise RuntimeError(
            f"'{tool}' não encontrado no PATH. Instale o ffmpeg "
            "(ex.: `sudo apt install ffmpeg`, `brew install ffmpeg` ou `winget install ffmpeg`)."
        )


def count_audio_tracks(src: str | Path) -> int:
    """Quantas faixas de áudio o arquivo tem (gravações do OBS costumam ter mais de uma)."""
    _require("ffprobe")
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a",
            "-show_entries",
            "stream=index",
            "-of",
            "json",
            str(src),
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return len(json.loads(out).get("streams", []))


def extract_audio(src: str | Path, dst: str | Path, track: int = 0) -> Path:
    """Extrai a faixa de áudio `track` de `src` para `dst` (WAV mono 16 kHz)."""
    src, dst = Path(src), Path(dst)
    if not src.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {src}")
    _require("ffmpeg")

    tracks = count_audio_tracks(src)
    if tracks == 0:
        raise RuntimeError(f"{src.name} não tem nenhuma faixa de áudio.")
    if not 0 <= track < tracks:
        raise ValueError(
            f"Faixa de áudio {track} não existe: o arquivo tem {tracks} (use 0 a {tracks - 1})."
        )

    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            build_extract_cmd(src, dst, track), check=True, capture_output=True, text=True
        )
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"ffmpeg falhou ao extrair o áudio:\n{exc.stderr.strip()}") from exc
    return dst
