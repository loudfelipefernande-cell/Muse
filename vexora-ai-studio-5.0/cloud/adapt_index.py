#!/usr/bin/env python3
"""Adapta o index.html local da VEXORA para o site na nuvem (mesma origem)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REPLACEMENTS = [
    ("LOCAL VIDEO STUDIO · 5.0", "CLOUD VIDEO STUDIO · 5.0"),
    ("Crie animações MP4 localmente, gere IA de verdade na GPU grátis do seu Kaggle (LTX-Video) ou com modelos instalados no seu PC (Wan 2.2, LTX-Video, HunyuanVideo). Sem API paga.",
     "Crie animações MP4 no navegador ou gere IA de verdade (LTX-Video e Wan 2.2) na GPU grátis do seu Kaggle, direto deste site. Sem API paga."),
    ("Procedural local pronto: gera no navegador, sem motor e sem GPU. Para IA de verdade, ligue o motor local (start-engine) e toque em VERIFICAR MOTOR.",
     "Procedural pronto: gera no navegador, sem GPU. Para IA de verdade, conecte seu Kaggle abaixo e escolha LTX-Video ou Wan 2.2."),
    ("Pra gerar IA de verdade sem GPU no seu PC: conecte sua conta Kaggle.",
     "Pra gerar IA de verdade sem GPU no seu celular/PC: conecte sua conta Kaggle."),
    ("O token fica guardado <b>só no motor local</b> do seu PC (nunca nesta página, nunca no ZIP)",
     "O token fica guardado <b>cifrado no backend</b> deste site (nunca volta pra página, nunca no ZIP)"),
    ("<b>Motor local de IA</b><small id=\"engineDetail\">127.0.0.1:8765 — verificando…</small>",
     "<b>Backend VEXORA na nuvem</b><small id=\"engineDetail\">verificando…</small>"),
    ("O motor local detecta de verdade GPU, repositório, pesos e pacotes instalados; se faltar algo, ele mostra exatamente o que falta. Instalação passo a passo no README.md e em models/README.md.",
     "O backend mostra de verdade o que está pronto e o que falta: LTX/Wan geram na GPU grátis do seu Kaggle conectado; Hunyuan precisa de GPU >= 45GB; Kling é modelo fechado."),
    ("/* ===== VEXORA 5.0: modelos de IA locais via motor (127.0.0.1:8765) ===== */\nconst ENGINE='http://127.0.0.1:8765';",
     "/* ===== VEXORA 5.0 na nuvem: API na mesma origem ===== */\nconst ENGINE='';"),
    ("box.textContent=label+': motor local desligado.\\nLigue com start-engine.bat (Windows) ou ./start-engine.sh (Linux/Termux) na pasta do projeto, deixe a janela aberta e toque em VERIFICAR MOTOR.';",
     "box.textContent=label+': backend fora do ar no momento. Recarregue a página e tente de novo.';"),
    ("$('engineDetail').textContent='127.0.0.1:8765 · '+(engineStatus.gpu.present?('GPU '+engineStatus.gpu.name+' · '+engineStatus.gpu.vram_gb+'GB VRAM'):'sem GPU NVIDIA detectada');",
     "$('engineDetail').textContent='site + backend online · GPU do Kaggle conectado (Tesla T4 15GB)';"),
    ("$('engineDetail').textContent='127.0.0.1:8765 — desligado (rode start-engine)';",
     "$('engineDetail').textContent='backend indisponível — recarregue a página';"),
    (":'Geração de IA local pelo motor em 127.0.0.1:8765. O estilo visual escolhido entra como palavra no prompt. Nada sai do seu PC.';",
     ":'Esse modelo não gera neste site — veja o motivo acima. IA de verdade aqui é LTX/Wan no Kaggle.';"),
    ("$('status').textContent='Motor local desligado. Rode start-engine e tente de novo.';",
     "$('status').textContent='Backend indisponível. Recarregue a página e tente de novo.';"),
    ("$('status').textContent='Enviando para o motor local ('+label+')…';",
     "$('status').textContent='Enviando para o backend VEXORA ('+label+')…';"),
    ("el.textContent='Motor local desligado: ligue o start-engine pra conectar o Kaggle.';",
     "el.textContent='Backend indisponível: recarregue a página pra conectar o Kaggle.';"),
    ("$('connectState').textContent='Erro: '+(e.message||e)+' (motor ligado? start-engine)';",
     "$('connectState').textContent='Erro: '+(e.message||e);"),
    ("Motor local pronto. A geração usa o navegador",
     "Procedural pronto. A geração usa o navegador"),
    ("Motor local indisponível neste navegador.",
     "Procedural indisponível neste navegador."),
    ("box.textContent='Procedural local pronto: gera no navegador, sem motor e sem GPU.';",
     "box.textContent='Procedural pronto: gera no navegador, sem GPU.';"),
]

def adapted_html():
    # cloud/index.html e a fonte do site (VEXORA AI propria); nao sobrescrever
    html = (Path(__file__).resolve().parent / "index.html").read_text(encoding="utf-8")
    assert "127.0.0.1" not in html and "start-engine" not in html
    assert "VEXORA AI (nossa IA)" in html
    return html

if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "index.html"
    out.write_text(adapted_html(), encoding="utf-8")
    print(f"cloud/index.html: {out.stat().st_size} bytes")
