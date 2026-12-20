"""Trilha original sintetizada e montagem final do vídeo com áudio."""

import math
from pathlib import Path
import subprocess
import wave

import imageio_ffmpeg
import numpy as np


def criar_trilha_original(path, duration, sample_rate=44100):
    """Cria beat instrumental original; não reproduz nem sampleia faixa comercial."""
    count = round(duration*sample_rate)
    t = np.arange(count, dtype=np.float64)/sample_rate
    bpm = 112
    beat = 60/bpm
    audio = np.zeros(count, dtype=np.float64)
    # Soft chord pad.
    chord_notes = (261.63, 329.63, 392.00, 523.25)
    for n, freq in enumerate(chord_notes):
        audio += 0.022*np.sin(2*np.pi*freq*t + n*0.25)
    # Simple original kick/snare/hat pattern with short decays.
    for beat_index in range(math.ceil(duration/beat)):
        start = beat_index*beat
        a = round(start*sample_rate)
        if a >= count:
            break
        length = min(round(0.18*sample_rate), count-a)
        local = np.arange(length)/sample_rate
        if beat_index % 4 in (0, 2):
            audio[a:a+length] += 0.18*np.sin(2*np.pi*(78-35*local)*local)*np.exp(-local*24)
        if beat_index % 4 == 2:
            audio[a:a+length] += 0.045*np.sin(2*np.pi*180*local)*np.exp(-local*18)
        for half in (0.0, 0.5):
            hstart = start+half*beat
            h = round(hstart*sample_rate)
            if h < count:
                hlen = min(round(0.035*sample_rate), count-h)
                noise = np.random.default_rng(beat_index*2 + int(half)).standard_normal(hlen)
                audio[h:h+hlen] += 0.012*noise*np.exp(-np.arange(hlen)/sample_rate*90)
    fade = min(round(0.4*sample_rate), count//2)
    if fade:
        audio[:fade] *= np.linspace(0, 1, fade)
        audio[-fade:] *= np.linspace(1, 0, fade)
    audio = np.clip(audio, -0.8, 0.8)
    stereo = (np.column_stack((audio, audio))*32767).astype("<i2")
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(sample_rate)
        out.writeframes(stereo.tobytes())


def montar(video_silencioso, voz_wav, saida, duracao, musica=None):
    musica_path = Path(musica) if musica else Path(saida).with_name("trilha-original.wav")
    if not musica:
        criar_trilha_original(musica_path, duracao)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(video_silencioso), "-i", str(voz_wav), "-i", str(musica_path),
        "-filter_complex",
        "[1:a]volume=1.0[voice];[2:a]volume=0.70[music];"
        "[voice][music]amix=inputs=2:duration=first:dropout_transition=0[a]",
        "-map", "0:v:0", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
        "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(saida),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return Path(saida)
