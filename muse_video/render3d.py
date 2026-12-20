"""Renderizador 3D leve por projeção perspectiva e pintura ordenada."""

from dataclasses import dataclass
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import config


@dataclass(frozen=True)
class Camera:
    x: float = 0.0
    lift: float = 0.0
    zoom: float = 1.0
    yaw: float = 0.0


class Cenario:
    """Superfície de desenho supersampled com projeção de pontos 3D."""

    def __init__(self, width=config.WIDTH, height=config.HEIGHT, supersample=config.SUPERSAMPLE):
        self.width = width
        self.height = height
        self.ss = supersample
        self.W = round(width * supersample)
        self.H = round(height * supersample)
        self.camera = Camera()
        self.image = Image.new("RGB", (self.W, self.H), "#81d8ff")
        self.draw = ImageDraw.Draw(self.image, "RGBA")
        self._painter = []
        self._serial = 0

    def projetar(self, p, camera=None):
        cam = camera or self.camera
        x, y, z = (float(v) for v in p)
        cy, sy = math.cos(cam.yaw), math.sin(cam.yaw)
        x0, z0 = x - cam.x, z
        x = x0 * cy - z0 * sy
        z = x0 * sy + z0 * cy
        depth = max(8.0, 25.0 - z)
        perspective = 25.0 / depth * cam.zoom
        px = self.W * 0.5 + x * 64.0 * perspective * self.ss
        py = self.H * 0.76 - y * 62.0 * perspective * self.ss - cam.lift * self.ss
        return (px, py, depth)

    def poligono3d(self, vertices, fill, outline=None, camada=0):
        projected = [self.projetar(p) for p in vertices]
        self._serial += 1
        depth = sum(p[2] for p in projected) / len(projected)
        self._painter.append((camada, -depth, self._serial, [p[:2] for p in projected], fill, outline))

    def caixa(self, center, size, color, camada=0, outline=None):
        cx, cy, cz = center
        sx, sy, sz = (v / 2 for v in size)
        faces = [
            ([(cx-sx,cy-sy,cz-sz),(cx+sx,cy-sy,cz-sz),(cx+sx,cy+sy,cz-sz),(cx-sx,cy+sy,cz-sz)], -10),
            ([(cx+sx,cy-sy,cz-sz),(cx+sx,cy-sy,cz+sz),(cx+sx,cy+sy,cz+sz),(cx+sx,cy+sy,cz-sz)], 1),
            ([(cx-sx,cy+sy,cz-sz),(cx+sx,cy+sy,cz-sz),(cx+sx,cy+sy,cz+sz),(cx-sx,cy+sy,cz+sz)], 3),
            ([(cx-sx,cy-sy,cz+sz),(cx+sx,cy-sy,cz+sz),(cx+sx,cy+sy,cz+sz),(cx-sx,cy+sy,cz+sz)], 2),
        ]
        for face, shade in faces:
            self.poligono3d(face, self._shade(color, shade), outline, camada)

    @staticmethod
    def _shade(color, amount):
        rgb = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
        f = 1.0 + amount * 0.075
        return tuple(max(0, min(255, int(c * f))) for c in rgb) + (255,)

    def linha3d(self, points, fill, width=3, camera=None):
        coords = [self.projetar(p, camera)[:2] for p in points]
        self.draw.line(coords, fill=fill, width=max(1, round(width * self.ss)), joint="curve")

    def circulo3d(self, point, radius, fill, outline=None):
        x, y, _ = self.projetar(point)
        r = radius * self.ss
        self.draw.ellipse((x-r, y-r, x+r, y+r), fill=fill, outline=outline)

    def flush(self):
        for _, _, _, points, fill, outline in sorted(self._painter):
            self.draw.polygon(points, fill=fill)
            if outline:
                self.draw.line(points + [points[0]], fill=outline, width=max(1, round(self.ss * 1.2)), joint="curve")
        self._painter.clear()

    def text(self, xy, text, size, fill, anchor="mm", stroke_width=0, stroke_fill="#172438"):
        font = ImageFont.truetype(config.achar_fonte(), round(size * self.ss))
        self.draw.text((xy[0] * self.ss, xy[1] * self.ss), text, font=font, fill=fill,
                       anchor=anchor, stroke_width=round(stroke_width * self.ss), stroke_fill=stroke_fill)

    def gradient(self, top="#53b9f5", bottom="#e2f7ff"):
        top_rgb = np.array(ImageColor(top), dtype=np.float32)
        bottom_rgb = np.array(ImageColor(bottom), dtype=np.float32)
        arr = np.empty((self.H, self.W, 3), dtype=np.uint8)
        for y in range(self.H):
            f = y / max(1, self.H - 1)
            arr[y, :, :] = (top_rgb * (1 - f) + bottom_rgb * f).astype(np.uint8)
        self.image = Image.fromarray(arr, "RGB")
        self.draw = ImageDraw.Draw(self.image, "RGBA")

    def finish(self):
        if (self.W, self.H) != (self.width, self.height):
            return self.image.resize((self.width, self.height), Image.Resampling.LANCZOS)
        return self.image


def ImageColor(value):
    from PIL import ImageColor as _ImageColor
    return _ImageColor.getrgb(value)
