# meeting-transcriber

Transcreve reuniões gravadas em vídeo (mesmo arquivos de vários GB) e identifica **quem está falando**.
Roda 100% local, usando [WhisperX](https://github.com/m-bain/whisperX) (Whisper + alinhamento por palavra) e
[pyannote](https://huggingface.co/pyannote/speaker-diarization-community-1) (separação de falantes).

O vídeo não é carregado inteiro: o `ffmpeg` extrai só o áudio (WAV mono 16 kHz, ~115 MB por hora de reunião).

## Requisitos

- Python 3.10 a 3.13
- [ffmpeg](https://ffmpeg.org/) no `PATH` (`sudo apt install ffmpeg`, `brew install ffmpeg`, `winget install ffmpeg`)
- GPU NVIDIA recomendada (na CPU funciona, mas é bem mais lento)
- Conta no Hugging Face, para a identificação de falantes:
  1. crie um token de leitura em <https://huggingface.co/settings/tokens>;
  2. aceite os termos de <https://huggingface.co/pyannote/speaker-diarization-community-1>.

## Instalação

```bash
git clone https://github.com/<seu-usuario>/meeting-transcriber.git
cd meeting-transcriber
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
```

A instalação baixa PyTorch e dependências do WhisperX (alguns GB).

## Uso

```bash
export HF_TOKEN=hf_...        # Windows (PowerShell): $env:HF_TOKEN="hf_..."

meeting-transcriber transcribe reuniao.mp4 --language pt --min-speakers 3 --max-speakers 6
```

Saída em `transcricao/`: `reuniao.txt`, `reuniao.md`, `reuniao.srt` e `reuniao.json`.

```
[00:00:03] SPEAKER_00: Bom dia, pessoal. Vamos começar pelo status do projeto.

[00:00:11] SPEAKER_01: Bom dia! Terminei a integração ontem.
```

### Trocar `SPEAKER_00` por nomes

Ao final, o programa lista cada falante com o tempo de fala e um trecho (com o instante) para você ouvir no vídeo.
Depois, gere os arquivos de novo **sem reprocessar** a reunião:

```bash
meeting-transcriber speakers transcricao/reuniao.json
meeting-transcriber render transcricao/reuniao.json --rename SPEAKER_00=Ana --rename SPEAKER_01=Bruno
```

O `.json` guarda sempre os rótulos originais, então dá para renomear quantas vezes quiser.

### Opções úteis

| Opção | Para quê |
|---|---|
| `--speakers N` | número exato de falantes, se você souber (melhora a separação) |
| `--audio-track N` | gravações com várias faixas de áudio (ex.: OBS); veja com `ffprobe` |
| `--prompt "..."` | nomes próprios, siglas e assunto da reunião, para reduzir erros de vocabulário |
| `--batch-size 4 --compute-type int8` | GPU com pouca memória |
| `--device cpu` | forçar CPU (o padrão é detectar) |
| `--no-diarize` | só transcrever, sem token do Hugging Face |
| `--keep-audio` | manter o WAV extraído |
| `--formats txt,srt` | escolher os arquivos gerados |

Em caso de erro no meio do processo, o WAV extraído fica na pasta de saída, para você não esperar a extração de novo.

## Limitações

- Falas sobrepostas e interjeições curtas ("aham", "sim") são atribuídas ao falante errado com mais frequência.
- Várias pessoas no mesmo microfone de sala pioram bastante a separação.
- O programa dá rótulos genéricos; quem é quem você confere ouvindo os trechos.
- Reuniões podem ter conteúdo sensível. Tudo roda na sua máquina, e o `.gitignore` já exclui vídeos, áudios e a pasta `transcricao/`. Nunca versione o token do Hugging Face.

## Desenvolvimento

```bash
pip install -e . pytest ruff     # ou: pip install --no-deps -e . pytest ruff, para não baixar o PyTorch
ruff check .
pytest
```

Os testes cobrem a lógica de formatação, a CLI e a extração de áudio (precisa do ffmpeg); não carregam modelos.
O CI do GitHub Actions roda lint e testes em Python 3.10, 3.12 e 3.13.

## Estrutura

```
src/meeting_transcriber/
  audio.py       extração do áudio com ffmpeg
  pipeline.py    WhisperX: transcrever -> alinhar -> identificar falantes
  formatting.py  juntar falas, renomear, gerar txt/md/srt (lógica pura)
  speakers.py    leitura de --rename e resumo dos falantes
  outputs.py     gravação dos arquivos
  cli.py         comandos transcribe | render | speakers
```

## Licença

MIT
