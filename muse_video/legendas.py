"""Legendas de alto contraste com as mesmas falas renderizadas na animação."""

import textwrap

from . import config


def _linhas(texto, limite=35):
    return textwrap.wrap(texto, width=limite, break_long_words=False, break_on_hyphens=False) or [""]


def desenhar(scene, texto, y=842):
    lines = _linhas(texto)
    d, ss = scene.draw, scene.ss
    line_height = 30
    box_h = len(lines)*line_height + 20
    top = y-box_h/2
    d.rounded_rectangle(
        (scene.W*0.055, top*ss, scene.W*0.945, (top+box_h)*ss),
        radius=12*ss,
        fill=(18, 24, 39, 222),
        outline=(255, 255, 255, 95),
        width=max(1, round(1.2*ss)),
    )
    for i, line in enumerate(lines):
        scene.text((config.WIDTH/2, top+14+i*line_height+line_height/2), line,
                   21, "#fff5d8", stroke_width=1, stroke_fill="#172438")
