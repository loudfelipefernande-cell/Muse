"""Rua fixa com escola, sorveteria, casa da vovó, árvores e telão."""

import math

from PIL import ImageDraw

from .render3d import Cenario


class Cidade:
    def __init__(self):
        self.montada = set()
        self.geometria = []
        self.garantir({"escola", "sorveteria", "casa_vovo", "telao", "rua", "carro", "arvores"})

    def garantir(self, requisitos=None):
        presentes = {"escola", "sorveteria", "casa_vovo", "telao", "rua", "carro", "arvores"}
        self.montada.update(presentes)
        faltantes = set(requisitos or ()) - self.montada
        if faltantes:
            raise RuntimeError(f"Cidade sem elementos exigidos: {sorted(faltantes)}")
        return True

    @staticmethod
    def _placa(scene, x, y, label, fill, width=155):
        d, ss = scene.draw, scene.ss
        px, py = x*ss, y*ss
        d.rounded_rectangle((px-width*ss/2, py-18*ss, px+width*ss/2, py+18*ss),
                           radius=round(8*ss), fill=fill, outline="#fff4d8", width=max(1, round(2*ss)))
        scene.text((x, y), label, 13, "#fffdf1")

    def desenhar(self, scene: Cenario, t: float):
        self.garantir()
        # distant hills and stable sky set
        scene.gradient("#50b8f5", "#e7f7ff")
        d, ss = scene.draw, scene.ss
        horizon = scene.H*0.59
        d.ellipse((-100*ss, horizon-120*ss, 300*ss, horizon+120*ss), fill="#9bd990")
        d.ellipse((scene.W-300*ss, horizon-150*ss, scene.W+80*ss, horizon+130*ss), fill="#8bd18a")
        # sun and drifting clouds
        sun_x = (scene.W*0.83 + (t*5*ss)) % (scene.W+180*ss)-50*ss
        d.ellipse((sun_x-40*ss, 120*ss, sun_x+40*ss, 200*ss), fill="#ffe17a")
        for i, cy in enumerate((165, 235, 125)):
            cx = ((i*270 + t*(7+i*2))*ss) % (scene.W+220*ss)-100*ss
            for dx, dy, r in ((0,0,24),(24,-10,31),(55,0,23),(30,8,24)):
                d.ellipse((cx+(dx-r)*ss, cy+(dy-r)*ss, cx+(dx+r)*ss, cy+(dy+r)*ss),
                          fill=(255,255,255,210))
        # fixed town geometry
        self._building(scene, 150, 470, 190, 235, "#e5aa66", "ESCOLA", "#4265c7", roof=True)
        self._building(scene, 350, 515, 155, 190, "#fff1d2", "SORVETERIA", "#f05c95")
        self._building(scene, 510, 485, 130, 220, "#d98a63", "CASA DA VOVÓ", "#41865c")
        self._trees(scene)
        # road and curb remain continuous throughout the movie
        d.rectangle((0, scene.H*0.70, scene.W, scene.H), fill="#5b6573")
        d.rectangle((0, scene.H*0.70, scene.W, scene.H*0.73), fill="#e6d9bb")
        for x in range(-100, scene.W+100, 160):
            shift = (t*54*ss) % (160*ss)
            y = scene.H*0.86
            d.rounded_rectangle((x*ss-shift, y, x*ss+68*ss-shift, y+7*ss), radius=round(3*ss), fill="#f3e7ae")
        # moving car is a coherent actor, not a scene transition
        car_x = ((t*62*ss) % (scene.W+210*ss))-190*ss
        y = scene.H*0.78
        d.rounded_rectangle((car_x, y-24*ss, car_x+145*ss, y+15*ss), radius=round(13*ss), fill="#42a6c8", outline="#24516b", width=max(1, round(2*ss)))
        d.polygon([(car_x+25*ss,y-23*ss),(car_x+51*ss,y-47*ss),(car_x+104*ss,y-47*ss),(car_x+126*ss,y-23*ss)], fill="#66cee0")
        for wx in (car_x+32*ss, car_x+112*ss):
            d.ellipse((wx-13*ss,y+3*ss,wx+13*ss,y+29*ss), fill="#202c39")
            d.ellipse((wx-6*ss,y+10*ss,wx+6*ss,y+22*ss), fill="#cad3d9")
        # billboard preview used during the final in-story advertisement
        bx, by = scene.W*0.80, scene.H*0.46
        d.rounded_rectangle((bx-83*ss,by-67*ss,bx+83*ss,by+37*ss), radius=round(9*ss), fill="#1c2338", outline="#ffe8aa", width=max(1, round(3*ss)))
        d.rectangle((bx-71*ss,by-53*ss,bx+71*ss,by+20*ss), fill="#5164bd")
        for i, color in enumerate(("#f16b92","#51bb9c","#e7ae49")):
            d.rounded_rectangle((bx+(-54+51*i)*ss,by-42*ss,bx+(-12+51*i)*ss,by+9*ss),
                                radius=round(5*ss), fill=color)
        scene.text((bx/ss, by/ss+29), "MUSE STUDIO", 9, "#fff5d5")
        self._placa(scene, scene.W/2/ss, scene.H*0.365/ss, "RUA DAS ESTRELAS", "#315e9d", width=210)

    def _building(self, scene, center_x, top_y, width, height, wall, label, sign, roof=False):
        d, ss = scene.draw, scene.ss
        x = center_x*ss
        y = top_y*ss
        w, h = width*ss, height*ss
        d.rectangle((x-w/2, y, x+w/2, y+h), fill=wall, outline="#614638", width=max(1, round(3*ss)))
        # side wall and roof give simple solid perspective volume
        d.polygon([(x+w/2,y),(x+w/2+28*ss,y-18*ss),(x+w/2+28*ss,y+h-14*ss),(x+w/2,y+h)], fill="#ad7555")
        if roof:
            d.polygon([(x-w/2-15*ss,y),(x,y-75*ss),(x+w/2+22*ss,y)], fill="#8d4b52", outline="#63383b")
        else:
            d.polygon([(x-w/2-8*ss,y),(x+w/2+20*ss,y),(x+w/2+4*ss,y-28*ss),(x-w/2+10*ss,y-28*ss)], fill="#bc7652")
        self._placa(scene, center_x, top_y+30, label, sign, width=min(190, width-15))
        # windows and entrance
        for side in (-1,1):
            wx = x+side*w*0.29
            d.rounded_rectangle((wx-22*ss,y+75*ss,wx+22*ss,y+125*ss), radius=round(5*ss), fill="#9ee5f0", outline="#fff1d4", width=max(1, round(3*ss)))
            d.line((wx,y+77*ss,wx,y+123*ss), fill="#fff1d4", width=max(1, round(2*ss)))
        d.rounded_rectangle((x-24*ss,y+h-81*ss,x+24*ss,y+h), radius=round(7*ss), fill="#79523c")

    def _trees(self, scene):
        d, ss = scene.draw, scene.ss
        for x, y in ((65, 660),(500, 645),(456,690)):
            d.rectangle((x*ss,y*ss,(x+13)*ss,(y+94)*ss), fill="#79523b")
            for dx,dy,r,c in ((0,0,34,"#50a56c"),(-20,25,25,"#6dbf77"),(22,25,25,"#3d9863")):
                d.ellipse(((x+dx-r)*ss,(y+dy-r)*ss,(x+dx+r)*ss,(y+dy+r)*ss), fill=c)
