"""Interface de linha de comando: transcribe | render | speakers."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from meeting_transcriber import __version__
from meeting_transcriber.outputs import FORMATS, parse_formats, write_outputs
from meeting_transcriber.speakers import format_summary, parse_rename, summarize_speakers


def _log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _add_rename(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--rename",
        action="append",
        default=[],
        metavar="RÓTULO=NOME",
        help="troca um rótulo por um nome (repita para cada pessoa), ex.: --rename SPEAKER_00=Ana",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="meeting-transcriber",
        description="Transcreve reuniões gravadas e identifica quem está falando.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    t = sub.add_parser("transcribe", help="transcreve um vídeo/áudio")
    t.add_argument("input", type=Path, help="vídeo ou áudio (mp4, mkv, mov, wav, ...)")
    t.add_argument("-o", "--out-dir", type=Path, default=Path("transcricao"))
    t.add_argument("-l", "--language", help="código do idioma (pt, en, ...); padrão: detectar")
    t.add_argument("--model", default="large-v3", help="modelo Whisper (padrão: large-v3)")
    t.add_argument("--audio-track", type=int, default=0, help="faixa de áudio a usar (padrão: 0)")
    t.add_argument("--speakers", type=int, help="número exato de falantes, se você souber")
    t.add_argument("--min-speakers", type=int)
    t.add_argument("--max-speakers", type=int)
    t.add_argument("--no-diarize", action="store_true", help="não identificar falantes")
    t.add_argument("--hf-token", help="token do Hugging Face (ou use a variável HF_TOKEN)")
    t.add_argument("--prompt", help="dica de vocabulário: nomes próprios, siglas, assunto")
    t.add_argument("--device", default="auto", help="auto, cuda ou cpu")
    t.add_argument(
        "--compute-type", help="float16, int8, ... (padrão: float16 na GPU, int8 na CPU)"
    )
    t.add_argument("--batch-size", type=int, default=16, help="reduza (ex.: 4) se faltar memória")
    t.add_argument("--formats", default="txt,md,srt,json", help=f"lista de: {', '.join(FORMATS)}")
    t.add_argument("--keep-audio", action="store_true", help="não apagar o WAV extraído")
    _add_rename(t)

    r = sub.add_parser("render", help="gera txt/md/srt de novo a partir de um JSON, com nomes")
    r.add_argument("transcript", type=Path, help="JSON gerado por `transcribe`")
    r.add_argument("-o", "--out-dir", type=Path, help="padrão: a mesma pasta do JSON")
    r.add_argument("--formats", default="txt,md,srt")
    _add_rename(r)

    s = sub.add_parser(
        "speakers", help="lista os falantes com tempo de fala e um trecho para ouvir"
    )
    s.add_argument("transcript", type=Path)

    return parser


def _load_transcript(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _cmd_transcribe(args: argparse.Namespace) -> int:
    from meeting_transcriber import pipeline
    from meeting_transcriber.audio import extract_audio

    if args.speakers and (args.min_speakers or args.max_speakers):
        raise ValueError("Use --speakers OU --min-speakers/--max-speakers, não os dois.")
    formats = parse_formats(args.formats)
    names = parse_rename(args.rename)
    token = args.hf_token or os.environ.get("HF_TOKEN")
    diarize = not args.no_diarize
    if diarize and not token:  # falha antes de gastar tempo extraindo áudio
        raise ValueError(
            "Falta o token do Hugging Face (--hf-token ou variável HF_TOKEN). "
            "Para transcrever sem falantes, use --no-diarize."
        )

    stem = args.input.stem
    wav = args.out_dir / f"{stem}.wav"
    _log(f"Extraindo áudio de {args.input.name}...")
    extract_audio(args.input, wav, track=args.audio_track)

    result = pipeline.transcribe(
        wav,
        model_name=args.model,
        language=args.language,
        device=args.device,
        compute_type=args.compute_type,
        batch_size=args.batch_size,
        diarize=diarize,
        hf_token=token,
        num_speakers=args.speakers,
        min_speakers=args.min_speakers,
        max_speakers=args.max_speakers,
        initial_prompt=args.prompt,
        log=_log,
    )

    written = write_outputs(result, args.out_dir, stem, formats, names)
    if not args.keep_audio:
        wav.unlink(missing_ok=True)

    for path in written:
        _log(f"Gerado: {path}")
    if diarize and not names:
        _log(
            "\nFalantes encontrados:\n"
            + format_summary(summarize_speakers(result["segments"]))
            + f"\n\nPara trocar os rótulos por nomes:\n  meeting-transcriber render "
            f"{args.out_dir / (stem + '.json')} --rename SPEAKER_00=Nome ..."
        )
    return 0


def _cmd_render(args: argparse.Namespace) -> int:
    result = _load_transcript(args.transcript)
    formats = [f for f in parse_formats(args.formats) if f != "json"]
    out_dir = args.out_dir or args.transcript.parent
    written = write_outputs(
        result, out_dir, args.transcript.stem, formats, parse_rename(args.rename)
    )
    for path in written:
        print(path)
    return 0


def _cmd_speakers(args: argparse.Namespace) -> int:
    result = _load_transcript(args.transcript)
    print(format_summary(summarize_speakers(result["segments"])))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    handlers = {"transcribe": _cmd_transcribe, "render": _cmd_render, "speakers": _cmd_speakers}
    try:
        return handlers[args.command](args)
    except (ValueError, RuntimeError, FileNotFoundError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\ninterrompido", file=sys.stderr)
        return 130
