"""Gera vídeo original 9:16: cenário contínuo, atuação, fala, legenda e anúncio."""

import math
from pathlib import Path

import imageio_ffmpeg
import numpy as np

from . import config
from .cidade import Cidade
from .legendas import desenhar as desenhar_legenda
from .montagem import montar
from .objetos import Objetos
from .personagem import Personagem
from .render3d import Camera, Cenario
from .roteiro import criar_roteiro
from .voz import gerar_vozes


def _fala_atual(falas, t):
    for fala in falas:
        if fala.inicio <= t < fala.inicio+fala.duracao:
            return fala
    return None


def gerar(destino=None, musica=None, sem_voz=False):
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    work = config.OUTPUT_DIR / "muse-demo-work"
    work.mkdir(parents=True, exist_ok=True)
    falas = criar_roteiro()
    duracoes, voz_wav = gerar_vozes(falas, work, sem_voz=sem_voz)
    tempo = 0.0
    for fala, duracao in zip(falas, duracoes):
        fala.inicio = tempo
        fala.duracao = duracao
        tempo += fala.duracao
    total = tempo + 0.25

    silent = work / "muse-demo-silent.mp4"
    scene = Cenario()
    city = Cidade()
    city.garantir({"escola", "sorveteria", "casa_vovo", "telao", "rua", "carro", "arvores"})
    objects = Objetos()
    actors = {name: Personagem(name) for name in ("Leo", "Mia", "Vovó")}

    writer = imageio_ffmpeg.write_frames(
        str(silent), (config.WIDTH, config.HEIGHT), fps=config.FPS,
        pix_fmt_in="rgb24", pix_fmt_out="yuv420p", quality=7,
        output_params=["-movflags", "+faststart"],
    )
    writer.send(None)
    total_frames = math.ceil(total*config.FPS)
    for frame_index in range(total_frames):
        t = frame_index/config.FPS
        active = _fala_atual(falas, t)
        if active:
            active.u = (t-active.inicio)/active.duracao
        beat = t*2*math.pi/7.5
        scene.camera = Camera(
            x=0.12*math.sin(beat),
            lift=5.0*math.sin(beat*0.72),
            zoom=1.0+0.025*math.sin(beat*0.83),
            yaw=0.025*math.sin(beat*0.61),
        )
        city.desenhar(scene, t)
        objects.desenhar(scene, t, active)

        # Actions are time-driven continuously: climbing, reaching, opening the chest,
        # handing out ice cream, then presenting the live billboard.
        for name, actor in actors.items():
            state = actor.estado(t, active)
            actor_scale = 1.0 if name != "Vovó" else 0.94
            actor.desenhar(scene, state, t, scale=actor_scale)
            point = scene.projetar((state["x"], state["y"], 1.0))
            label_y = point[1]/scene.ss-172
            scene.text((point[0]/scene.ss, label_y), name, 13, "#fff7dc",
                       stroke_width=2, stroke_fill="#26334b")

        if active:
            desenhar_legenda(scene, active.texto)
        if active and active.acao == "anuncio":
            scene.draw.rounded_rectangle(
                (scene.W*.08, scene.H*.30, scene.W*.92, scene.H*.38),
                radius=round(12*scene.ss), fill=(28,34,61,225), outline=(255,222,128,255),
                width=max(1, round(2*scene.ss)),
            )
            scene.text((config.WIDTH/2, config.HEIGHT*.34), config.SITE_ANUNCIO,
                       22, "#ffe68a", stroke_width=1)
        frame = scene.finish()
        writer.send(np.asarray(frame, dtype=np.uint8).tobytes())
    writer.close()

    final = Path(destino) if destino else config.OUTPUT_DIR/"muse-demo.mp4"
    return montar(silent, voz_wav, final, total, musica)
