"""Pipeline WhisperX: transcrição -> alinhamento por palavra -> identificação de falantes.

whisperx/torch só são importados dentro das funções, para que o resto do pacote (e os testes)
funcione sem as dependências pesadas instaladas.
"""

from __future__ import annotations

import gc
from collections.abc import Callable
from pathlib import Path

Log = Callable[[str], None]


def pick_device(requested: str | None = None) -> str:
    """`cuda` se houver GPU NVIDIA, senão `cpu` (faster-whisper não usa MPS/Apple GPU)."""
    if requested and requested != "auto":
        return requested
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def _free_memory(device: str) -> None:
    gc.collect()
    if device == "cuda":
        import torch

        torch.cuda.empty_cache()


def transcribe(
    audio_path: str | Path,
    *,
    model_name: str = "large-v3",
    language: str | None = None,
    device: str | None = None,
    compute_type: str | None = None,
    batch_size: int = 16,
    diarize: bool = True,
    hf_token: str | None = None,
    num_speakers: int | None = None,
    min_speakers: int | None = None,
    max_speakers: int | None = None,
    initial_prompt: str | None = None,
    log: Log = print,
) -> dict:
    """Transcreve `audio_path` e devolve `{"language": str, "segments": [...]}`.

    Cada segmento tem `start`, `end`, `text` e (com `diarize=True`) `speaker`.
    """
    if diarize and not hf_token:
        raise ValueError(
            "Identificar falantes exige um token do Hugging Face (--hf-token ou variável HF_TOKEN) "
            "e aceitar os termos de pyannote/speaker-diarization-community-1. "
            "Para transcrever sem falantes, use --no-diarize."
        )

    import whisperx
    from whisperx.diarize import DiarizationPipeline

    device = pick_device(device)
    compute_type = compute_type or ("float16" if device == "cuda" else "int8")
    log(f"Dispositivo: {device} ({compute_type}) · modelo: {model_name}")

    audio = whisperx.load_audio(str(audio_path))

    log("1/3 Transcrevendo (pode demorar em reuniões longas)...")
    asr_options = {"initial_prompt": initial_prompt} if initial_prompt else None
    model = whisperx.load_model(
        model_name,
        device,
        compute_type=compute_type,
        language=language,
        asr_options=asr_options,
    )
    result = model.transcribe(audio, batch_size=batch_size, language=language)
    detected = result.get("language") or language or "en"
    del model
    _free_memory(device)

    log(f"2/3 Alinhando palavras (idioma: {detected})...")
    try:
        align_model, metadata = whisperx.load_align_model(language_code=detected, device=device)
        result = whisperx.align(
            result["segments"], align_model, metadata, audio, device, return_char_alignments=False
        )
        del align_model
        _free_memory(device)
    except ValueError as exc:
        log(f"Aviso: alinhamento indisponível ({exc}); seguindo sem ele.")

    if diarize:
        log("3/3 Identificando falantes...")
        pipe = DiarizationPipeline(token=hf_token, device=device)
        diarization = pipe(
            audio,
            num_speakers=num_speakers,
            min_speakers=min_speakers,
            max_speakers=max_speakers,
        )
        result = whisperx.assign_word_speakers(diarization, result)
        del pipe
        _free_memory(device)
    else:
        log("3/3 Identificação de falantes desligada (--no-diarize).")

    segments = []
    for seg in result["segments"]:
        item = {
            "start": round(float(seg["start"]), 3),
            "end": round(float(seg["end"]), 3),
            "text": str(seg.get("text", "")).strip(),
        }
        if seg.get("speaker"):
            item["speaker"] = seg["speaker"]
        segments.append(item)
    return {"language": detected, "segments": segments}
