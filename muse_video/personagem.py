"""Personagens billboard com expressões legíveis e movimento contínuo."""

import math

from PIL import ImageDraw


CORES = {
    "Leo": {"pele": "#b86f45", "cabelo": "#35251f", "roupa": "#5069e8", "calca": "#25365d"},
    "Mia": {"pele": "#e6a783", "cabelo": "#39251e", "roupa": "#f15f9b", "calca": "#673a74"},
    "Vovó": {"pele": "#e0ab86", "cabelo": "#e8e4de", "roupa": "#59a879", "calca": "#416e5c"},
}


class Personagem:
    def __init__(self, nome):
        self.nome = nome

    def mao_em(self, t, lado="A", x=0, y=0, escala=1):
        fase = t * 5.2
        return (x + (-0.55 if lado == "A" else 0.55) * escala,
                y + 1.35 * escala + math.sin(fase) * 0.05 * escala)

    def estado(self, t, fala=None, papel="apoio"):
        action = fala.acao if fala else "idle"
        u = 0.0 if fala is None else max(0.0, min(1.0, (t - fala.inicio) / max(0.1, fala.duracao)))
        x, y = {"Leo": -1.6, "Mia": 0.1, "Vovó": 2.4}[self.nome], 0.0
        if action == "segurar_escada":
            x = -3.2 if self.nome == "Mia" else (-2.0 if self.nome == "Leo" else x)
        if action == "subir_pegar" and self.nome in ("Leo", "Mia"):
            x = -3.2 if self.nome == "Mia" else -2.35
        if action == "subir_pegar" and self.nome == "Leo":
            y = 4.0 * min(1.0, u * 1.25)
            x = -2.4 + 0.30 * min(1.0, u)
        if action in ("abrir_bau", "sorvete_cta"):
            x = {"Leo": -0.9, "Mia": 0.1, "Vovó": 1.45}[self.nome]
            if action == "abrir_bau" and self.nome == "Leo":
                y = 4.0 * (1-min(1.0,u*1.8))
        if action == "anuncio":
            x = 0.0 if self.nome == "Leo" else (2.6 if self.nome == "Vovó" else 1.3)
        walking = action in ("descobrir", "subir_pegar", "abrir_bau", "sorvete_cta") and self.nome != "Vovó"
        speaking = fala is not None and fala.personagem == self.nome
        emotion = fala.emocao if speaking else ("feliz" if self.nome != "Vovó" else "sorriso")
        return {"x": x, "y": y, "u": u, "action": action, "walking": walking,
                "speaking": speaking, "emotion": emotion}

    def desenhar(self, scene, state, t, z=1.0, scale=1.0):
        p = scene.projetar((state["x"], state["y"], z))
        x, ground_y = p[0], p[1]
        s = scene.ss * scale
        d = scene.draw
        bob = math.sin(t * 9 + (0 if self.nome == "Leo" else 1.4)) * (2.5 if state["walking"] else 1.2)
        g = ground_y + bob * scene.ss
        colors = CORES[self.nome]
        # Soft contact shadow.
        d.ellipse((x-39*s, g-8*s, x+39*s, g+7*s), fill=(27, 38, 51, 65))
        leg_phase = math.sin(t * 10) * 10 * scene.ss if state["walking"] else math.sin(t * 2) * 1.5 * scene.ss
        torso_y = g - 88*s
        # Legs and shoes, drawn before torso for clear joints.
        for side, phase in ((-1, leg_phase), (1, -leg_phase)):
            hip = (x + side*10*s, g-48*s)
            knee = (x + side*12*s + phase*0.35, g-25*s)
            foot = (x + side*12*s + phase, g-5*s)
            d.line([hip, knee, foot], fill=colors["calca"], width=max(1, round(13*scene.ss)), joint="curve")
            d.ellipse((foot[0]-11*s, foot[1]-5*s, foot[0]+10*s, foot[1]+4*s), fill="#263448")
        d.rounded_rectangle((x-25*s, torso_y, x+25*s, g-43*s), radius=round(12*s),
                            fill=colors["roupa"], outline="#243044", width=max(1, round(2*scene.ss)))
        d.ellipse((x-5*s, torso_y+12*s, x+5*s, torso_y+22*s), fill="#fff2c9")

        # Arms stay visible. A hand-on-head gesture is offset to the side, not hidden behind the head.
        shoulder_y = torso_y + 12*s
        for side in (-1, 1):
            shoulder = (x + side*21*s, shoulder_y)
            wave = state["action"] == "descobrir" and self.nome == "Leo" and side == 1
            point = state["action"] in ("anuncio", "sorvete_cta") and side == 1
            head_touch = state["emotion"] in ("pensando", "susto") and side == 1
            if wave:
                elbow = (x + side*37*s, shoulder_y-15*s)
                hand = (x + side*37*s, shoulder_y-41*s + math.sin(t*7)*4*s)
            elif head_touch:
                elbow = (x + side*40*s, shoulder_y-4*s)
                hand = (x + side*34*s, g-143*s)
            elif point:
                elbow = (x + side*35*s, shoulder_y+4*s)
                hand = (x + side*60*s, shoulder_y-4*s)
            elif state["action"] == "segurar_escada" and self.nome == "Mia":
                elbow = (x-side*37*s, shoulder_y+5*s)
                hand = (x-side*52*s, shoulder_y-4*s)
            else:
                swing = math.sin(t*8 + side) * (8 if state["walking"] else 2) * scene.ss
                elbow = (x + side*34*s, shoulder_y+20*s+swing)
                hand = (x + side*35*s, shoulder_y+39*s+swing)
            d.line([shoulder, elbow, hand], fill=colors["pele"], width=max(1, round(10*scene.ss)), joint="curve")
            d.ellipse((hand[0]-6*s, hand[1]-6*s, hand[0]+6*s, hand[1]+6*s), fill=colors["pele"])

        # Rounded-square head with high-contrast, camera-facing face.
        head_w, head_h = 63*s, 61*s
        hx = x-head_w/2
        hy = g-155*s
        d.rounded_rectangle((hx, hy, hx+head_w, hy+head_h), radius=round(14*s),
                            fill=colors["pele"], outline="#38281f", width=max(1, round(2.2*scene.ss)))
        hair_h = 15*s
        d.rounded_rectangle((hx+2*s, hy-2*s, hx+head_w-2*s, hy+hair_h),
                            radius=round(10*s), fill=colors["cabelo"])
        eye_y = hy+29*s
        eye_dx = 13*s
        for ex in (x-eye_dx, x+eye_dx):
            r = 4.3*s
            d.ellipse((ex-r, eye_y-r, ex+r, eye_y+r), fill="#fffdf5")
            d.ellipse((ex-1.6*s, eye_y-2*s, ex+2.6*s, eye_y+2.6*s), fill="#241b1b")
            d.ellipse((ex+0.3*s, eye_y-1.7*s, ex+1.6*s, eye_y-0.4*s), fill="white")
        emotion = state["emotion"]
        mouth_x, mouth_y = x, hy+44*s
        if state["speaking"]:
            opening = 7*s*(0.45 + 0.55*abs(math.sin(t*13)))
            d.ellipse((mouth_x-6*s, mouth_y-opening/2, mouth_x+6*s, mouth_y+opening/2),
                      fill="#541d26", outline="#33151a", width=max(1, round(scene.ss)))
        elif emotion in ("sorriso", "feliz", "rindo"):
            d.arc((x-10*s, mouth_y-5*s, x+10*s, mouth_y+8*s), 8, 172, fill="#55232a", width=max(2, round(2.5*scene.ss)))
        elif emotion in ("triste", "chorando"):
            d.arc((x-9*s, mouth_y, x+9*s, mouth_y+9*s), 188, 350, fill="#55232a", width=max(2, round(2.5*scene.ss)))
            if emotion == "chorando":
                for side in (-1, 1):
                    tx = x+side*18*s
                    d.ellipse((tx-2*s, eye_y+6*s, tx+2*s, eye_y+15*s), fill="#69d8ff")
        elif emotion == "susto":
            d.ellipse((x-4*s, mouth_y-3*s, x+4*s, mouth_y+5*s), fill="#55232a")
        elif emotion == "bravo":
            d.line((x-8*s, mouth_y+2*s, x+8*s, mouth_y+2*s), fill="#55232a", width=max(2, round(2*scene.ss)))
            d.line((x-19*s, eye_y-8*s, x-8*s, eye_y-5*s), fill="#38251f", width=max(2, round(2*scene.ss)))
            d.line((x+8*s, eye_y-5*s, x+19*s, eye_y-8*s), fill="#38251f", width=max(2, round(2*scene.ss)))

        # Tiny nose highlights make the face readable at mobile-video size.
        d.ellipse((x-2*s, hy+36*s, x+2*s, hy+39*s), fill="#d88d68")
