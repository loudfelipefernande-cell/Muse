"""Configuração do gerador narrativo Muse."""

from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "outputs"
ASSETS_DIR = ROOT / "assets"
FPS = 24
WIDTH = 576
HEIGHT = 1024
SUPERSAMPLE = 1.5
SITE_ANUNCIO = "pack-viral-3d.pages.dev"
FONTES_BOLD = (
    ASSETS_DIR / "fonts" / "Poppins-ExtraBold.ttf",
    ASSETS_DIR / "fonts" / "Poppins-Bold.ttf",
    Path("/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
)
VOICE_RATE = os.getenv("MUSE_VOICE_RATE", "+18%")
VOICE_LEO = os.getenv("MUSE_VOICE_LEO", "pt-BR-AntonioNeural")
VOICE_MIA = os.getenv("MUSE_VOICE_MIA", "pt-BR-FranciscaNeural")
VOICE_VOVO = os.getenv("MUSE_VOICE_VOVO", "pt-BR-ThalitaNeural")


def achar_fonte() -> str:
    for font in FONTES_BOLD:
        if font.is_file():
            return str(font)
    raise FileNotFoundError(
        "Fonte bold ausente. Instale DejaVu Sans ou coloque Poppins-Bold.ttf em assets/fonts."
    )
