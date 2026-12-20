"""CLI: python -m muse_video [output.mp4] [--music licensed-track.mp3]."""

import argparse

from .gerador import gerar


def main():
    parser = argparse.ArgumentParser(description="Gerador original de vídeo Muse")
    parser.add_argument("output", nargs="?", help="caminho do MP4 final")
    parser.add_argument("--music", help="música licenciada fornecida pelo usuário")
    parser.add_argument("--offline-preview", action="store_true",
                        help="renderiza sem narração, útil para testar sem internet")
    args = parser.parse_args()
    print(f"Vídeo salvo em: {gerar(args.output, args.music, args.offline_preview)}")


if __name__ == "__main__":
    main()
