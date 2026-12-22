"""Adaptador HunyuanVideo — chama o sample_video.py oficial do repositório
https://github.com/Tencent-Hunyuan/HunyuanVideo

Comando oficial (single GPU, mínimo 45GB VRAM em 544x960 / 60GB em 720x1280,
recomendado 80GB; Linux + CUDA):
  python3 sample_video.py --video-size 720 1280 --video-length 129 \
      --infer-steps 50 --prompt "..." --flow-reverse --use-cpu-offload \
      --save-path ./results

Observações honestas:
- O HunyuanVideo público é TEXT-to-video; o image-to-video não foi lançado
  nesse repositório. Por isso o modo imagem é recusado para este modelo.
- Tamanhos suportados (720p): 9:16=720x1280, 16:9=1280x720, 1:1=960x960
  (aqui --video-size é ALTURA LARGURA).
- Comprimento: 65 ou 129 frames (~2,7s ou ~5,4s a 24fps). A duração pedida
  é aproximada para o valor suportado mais próximo.
- Os pesos ficam em <repo>/ckpts (MODEL_BASE). O script salva o MP4 dentro
  de --save-path com nome próprio; o motor recolhe o MP4 mais novo de lá.
"""
import os

# (largura, altura) seguindo o exemplo oficial: 720p 9:16 = --video-size 720 1280
SIZES = {"9:16": ("720", "1280"), "16:9": ("1280", "720"), "1:1": ("960", "960")}


def build_command(cfg, req, output_path, input_image, root):
    repo = cfg["_repo_dir_abs"]
    save_dir = os.path.join(os.path.dirname(output_path),
                            "hunyuan-" + os.path.splitext(os.path.basename(output_path))[0])
    os.makedirs(save_dir, exist_ok=True)
    length = 129 if int(req["duration"]) >= 5 else 65
    h_w = SIZES[req["format"]]
    cmd = [
        cfg.get("python", "python"),
        os.path.join(repo, "sample_video.py"),
        "--video-size", h_w[0], h_w[1],
        "--video-length", str(length),
        "--infer-steps", str(cfg.get("infer_steps", 50)),
        "--prompt", req["prompt"],
        "--save-path", save_dir,
    ]
    cmd += list(cfg.get("extra_args", ["--flow-reverse", "--use-cpu-offload"]))
    return cmd, repo, ("newest_in", save_dir)
