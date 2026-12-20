"""Roteiro original com falas que correspondem a ações visíveis."""

from dataclasses import dataclass

from . import config


@dataclass
class Fala:
    personagem: str
    texto: str
    voz: str
    emocao: str
    acao: str
    duracao: float = 0.0
    inicio: float = 0.0
    u: float = 0.0


def criar_roteiro():
    return [
        Fala("Leo", "A bola caiu no telhado da escola. Vamos buscar!", config.VOICE_LEO, "susto", "descobrir"),
        Fala("Mia", "Eu seguro a escada. Pode subir, Leo!", config.VOICE_MIA, "feliz", "segurar_escada"),
        Fala("Leo", "Subindo... peguei a bola e uma chave misteriosa!", config.VOICE_LEO, "feliz", "subir_pegar"),
        Fala("Vovó", "Essa chave abre meu baú de sorvetes!", config.VOICE_VOVO, "feliz", "abrir_bau"),
        Fala("Mia", "Conseguimos! Escolhe um sabor. Curta e siga pra parte 2!", config.VOICE_MIA, "rindo", "sorvete_cta"),
        Fala("Leo", "Se vocês querem aprender a fazer esses vídeos, tá tudo na bio.", config.VOICE_LEO, "sorriso", "anuncio"),
    ]
