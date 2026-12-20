"""Objetos de história com estados temporais explícitos e sem teleporte."""

from dataclasses import dataclass
import math


@dataclass
class Objeto:
    nome: str
    x: float
    y: float
    estado: str = "parado"
    inicio: float = 0.0
    fim: float = 0.0

    def em(self, estado, inicio, fim):
        self.estado, self.inicio, self.fim = estado, inicio, fim

    def progresso(self, t):
        if self.fim <= self.inicio:
            return 1.0 if t >= self.inicio else 0.0
        u = max(0.0, min(1.0, (t-self.inicio)/(self.fim-self.inicio)))
        return u*u*(3-2*u)

    def posicao(self, t):
        u = self.progresso(t)
        if self.estado == "na_mao":
            return (self.x + 0.12*u, self.y + 0.08*math.sin(math.pi*u))
        if self.estado == "voo":
            return (self.x + 0.5*u, self.y + 0.8*math.sin(math.pi*u))
        return self.x, self.y


class Objetos:
    def __init__(self):
        self.bola = Objeto("bola", -2.38, 2.75, "parado", 0, 3.2)
        self.escada = Objeto("escada", -2.5, 0.0)
        self.chave = Objeto("chave", -1.88, 2.72, "parado", 0, 3.35)
        self.sorvetes = [Objeto("sorvete", -0.35, 0.72), Objeto("sorvete", 0.15, 0.72), Objeto("sorvete", 0.65, 0.72)]

    def desenhar(self, scene, t, fala):
        d, ss = scene.draw, scene.ss
        # Ladder remains in place for the whole climb.
        base_x, base_y = scene.W*0.29, scene.H*0.675
        top_x, top_y = scene.W*0.34, scene.H*0.475
        d.line((base_x-13*ss,base_y,top_x-13*ss,top_y), fill="#aa7445", width=max(1, round(7*ss)))
        d.line((base_x+13*ss,base_y,top_x+13*ss,top_y), fill="#aa7445", width=max(1, round(7*ss)))
        for i in range(7):
            p=(i+1)/8
            yy=base_y+(top_y-base_y)*p
            xx=base_x+(top_x-base_x)*p
            d.line((xx-12*ss,yy,xx+12*ss,yy), fill="#dfb274", width=max(1, round(4*ss)))
        # ball and key are visible on the school roof before the actor reaches them
        later = fala is not None and fala.acao in ("abrir_bau", "sorvete_cta", "anuncio")
        collected = later or (fala is not None and fala.acao == "subir_pegar" and fala.u >= 0.72)
        if not collected:
            bx, by = scene.W*0.285, scene.H*0.47
            d.ellipse((bx-17*ss,by-17*ss,bx+17*ss,by+17*ss), fill="#ffb434", outline="#9c4e27", width=max(1, round(2*ss)))
            d.arc((bx-13*ss,by-13*ss,bx+13*ss,by+13*ss), 25, 155, fill="#fff0c2", width=max(1, round(2*ss)))
            kx, ky = scene.W*0.325, scene.H*0.47
            d.ellipse((kx-7*ss,ky-7*ss,kx+7*ss,ky+7*ss), outline="#f8db6b", width=max(1, round(4*ss)))
            d.line((kx+6*ss,ky+4*ss,kx+19*ss,ky+16*ss), fill="#f8db6b", width=max(1, round(4*ss)))
            d.line((kx+14*ss,ky+12*ss,kx+12*ss,ky+18*ss), fill="#f8db6b", width=max(1, round(3*ss)))
        # treasure chest is present at grandma's house; lid opens when key is used.
        cx, cy = scene.W*0.52, scene.H*0.66
        d.rounded_rectangle((cx-48*ss,cy-35*ss,cx+48*ss,cy+23*ss), radius=round(8*ss), fill="#805132", outline="#f0c77b", width=max(1, round(3*ss)))
        opening = (
            fala is not None and (
                (fala.acao == "abrir_bau" and fala.u >= 0.62)
                or fala.acao in ("sorvete_cta", "anuncio")
            )
        )
        lid_offset = -26*ss if opening else 0
        d.rectangle((cx-48*ss,cy-41*ss+lid_offset,cx+48*ss,cy-27*ss+lid_offset), fill="#a96e3e", outline="#f0c77b", width=max(1, round(2*ss)))
        d.ellipse((cx-5*ss,cy-21*ss,cx+5*ss,cy-11*ss), fill="#f6db75")
        if opening:
            for i, color in enumerate(("#f18aaf","#83d8e6","#f5c955")):
                sx = cx+(-25+25*i)*ss
                sy = cy-56*ss
                d.polygon([(sx,sy-19*ss),(sx-10*ss,sy+3*ss),(sx+10*ss,sy+3*ss)], fill=color, outline="#fff4d8")
                d.ellipse((sx-10*ss,sy-4*ss,sx+10*ss,sy+8*ss), fill="#fff4d8")
        if fala is not None and fala.acao == "sorvete_cta":
            # Mia presents an ice cream after the chest has opened.
            mx, my, _ = scene.projetar((0.1, 0, 1.0))
            sx, sy = mx+47*ss, my-113*ss
            d.polygon([(sx,sy+20*ss),(sx-11*ss,sy-6*ss),(sx+11*ss,sy-6*ss)], fill="#d79c58")
            d.ellipse((sx-12*ss,sy-19*ss,sx+12*ss,sy+2*ss), fill="#f28aad", outline="#fff2d6", width=max(1, round(2*ss)))
        # Show handled props near the lead actor once retrieved, maintaining visibility.
        if collected:
            x, y = scene.W*0.43, scene.H*0.52
            d.ellipse((x-12*ss,y-12*ss,x+12*ss,y+12*ss), fill="#ffb434", outline="#803d22", width=max(1, round(2*ss)))
            if later:
                kx, ky = scene.W*0.47, scene.H*0.52
                d.ellipse((kx-7*ss,ky-7*ss,kx+7*ss,ky+7*ss), outline="#f8db6b", width=max(1, round(3*ss)))
