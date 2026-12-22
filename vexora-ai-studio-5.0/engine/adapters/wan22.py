"""Adaptador Wan 2.2 (TI2V-5B) — chama o generate.py oficial do repositório
https://github.com/Wan-Video/Wan2.2 (Apache 2.0).

Comando oficial (single GPU >= 24GB VRAM):
  python generate.py --task ti2v-5B --size 1280*704 \
      --ckpt_dir ./Wan2.2-TI2V-5B --offload_model True \
      --convert_model_dtype --t5_cpu --prompt "..." [--image foto.png] \
      --save_file saida.mp4
"""
import os

SIZES = {"9:16": "704*1280", "16:9": "1280*704", "1:1": "704*704"}


def build_command(cfg, req, output_path, input_image, root):
    repo = cfg["_repo_dir_abs"]
    weights = cfg["_weights_dir_abs"]
    frames = int(req["duration"]) * 24 + 1  # 24 fps, padrão do modelo
    cmd = [
        cfg.get("python", "python"),
        os.path.join(repo, "generate.py"),
        "--task", cfg.get("task", "ti2v-5B"),
        "--size", SIZES[req["format"]],
        "--ckpt_dir", weights,
        "--frame_num", str(frames),
        "--prompt", req["prompt"],
        "--save_file", output_path,
    ]
    if req["mode"] == "image" and input_image:
        cmd += ["--image", input_image]
    cmd += list(cfg.get("extra_args", []))
    return cmd, repo, ("file", output_path)
