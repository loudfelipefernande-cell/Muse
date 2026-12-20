"""Vozes PT-BR via Edge TTS e conversão para WAV."""

import asyncio
from pathlib import Path
import subprocess
import wave

import edge_tts
import imageio_ffmpeg

from . import config


def _ffmpeg(*args):
    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", *map(str, args)]
    return subprocess.run(command, check=True, capture_output=True, text=True)


def _silence(path, duration, sample_rate=24000):
    frames = round(duration*sample_rate)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sample_rate)
        out.writeframes(b"\0\0"*frames)


async def _gerar_mp3(texto, voz, destino):
    communic = edge_tts.Communicate(
        texto,
        voz,
        rate=config.VOICE_RATE,
        volume="+0%",
    )
    await communic.save(str(destino))


def gerar_vozes(falas, pasta, sem_voz=False):
    """Gera arquivos de voz e devolve duração real em segundos para cada fala."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    duracoes = []
    for i, fala in enumerate(falas):
        mp3 = pasta / f"fala-{i:02d}.mp3"
        wav = pasta / f"fala-{i:02d}.wav"
        if sem_voz:
            duration = max(2.0, len(fala.texto)/13.0)
            _silence(wav, duration)
            duracoes.append(duration)
            continue
        try:
            asyncio.run(_gerar_mp3(fala.texto, fala.voz, mp3))
        except Exception as exc:
            raise RuntimeError(
                "Edge TTS não conseguiu acessar a voz online. Verifique a internet "
                f"e tente novamente. Falha na fala {fala.personagem}: {exc}"
            ) from exc
        _ffmpeg("-i", mp3, "-af", "apad=pad_dur=0.42", "-ac", "1", "-ar", "24000",
                "-c:a", "pcm_s16le", wav)
        with wave.open(str(wav), "rb") as audio:
            duracoes.append(audio.getnframes() / audio.getframerate())

    combinado = pasta / "narracao.wav"
    with wave.open(str(combinado), "wb") as out:
        with wave.open(str(pasta / "fala-00.wav"), "rb") as first:
            params = first.getparams()
        out.setparams(params)
        for i in range(len(falas)):
            with wave.open(str(pasta / f"fala-{i:02d}.wav"), "rb") as source:
                if (source.getframerate(), source.getnchannels(), source.getsampwidth()) != (
                    params.framerate, params.nchannels, params.sampwidth
                ):
                    raise RuntimeError("Os formatos das vozes geradas não coincidem.")
                out.writeframes(source.readframes(source.getnframes()))
    return duracoes, combinado
