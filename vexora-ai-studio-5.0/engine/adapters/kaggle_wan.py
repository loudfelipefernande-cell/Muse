"""Adaptador Wan 2.2 TI2V-5B via Kaggle — backend ativo.

Mesmo mecanismo do kaggle_ltx.py (kernel privado GPU+internet na conta
do usuário), rodando o Wan2.2-TI2V-5B via diffusers com offload. O
comando oficial do Wan pede GPU >=24GB; a T4 grátis tem 15GB, então
Receita validada nesta conta Kaggle (T4 15GB): fp16 + model CPU
offload + ftfy, resolução reduzida 480x832. bf16 estoura a T4.
Erros são reais, nada é simulado.
"""
import argparse
import base64
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kaggle_backend as kb  # noqa: E402

SIZES = {"9:16": (480, 832), "16:9": (832, 480), "1:1": (640, 640)}


def build_command(cfg, req, output_path, input_image, root):
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "kaggle_wan.py")
    cmd = [cfg.get("python", "python"), script,
           "--root", root, "--mode", req["mode"],
           "--prompt", req["prompt"], "--format", req["format"],
           "--duration", str(req["duration"]), "--output", output_path]
    if req["mode"] == "image" and input_image:
        cmd += ["--image", input_image]
    return cmd, root, ("file", output_path)


def kernel_script(prompt, mode, fmt, duration, image_b64=""):
    width, height = SIZES.get(fmt, SIZES["9:16"])
    frames = max(25, min(81, duration * 16 + 1))
    params = {"prompt": prompt or "a cinematic scene", "mode": mode,
              "width": width, "height": height, "frames": frames,
              "image_b64": image_b64}
    return '''
import json, subprocess, sys
P = json.loads(%r)
print("VEXORA Wan2.2 no Kaggle: instalando diffusers...",
      flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q",
                "diffusers>=0.35", "transformers", "accelerate", "ftfy",
                "imageio[ffmpeg]"], check=True)
import torch
print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available()
      else "SEM GPU", flush=True)
assert torch.cuda.is_available(), "kernel sem GPU"
from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanPipeline
from diffusers.utils import export_to_video, load_image
print("Baixando Wan-AI/Wan2.2-TI2V-5B-Diffusers...", flush=True)
vae = AutoencoderKLWan.from_pretrained(
    "Wan-AI/Wan2.2-TI2V-5B-Diffusers", subfolder="vae",
    torch_dtype=torch.float16)
cls = WanImageToVideoPipeline if P["mode"] == "image" else WanPipeline
pipe = cls.from_pretrained("Wan-AI/Wan2.2-TI2V-5B-Diffusers", vae=vae,
                           torch_dtype=torch.float16)
pipe.enable_model_cpu_offload()
common = dict(prompt=P["prompt"], height=P["height"], width=P["width"],
              num_frames=P["frames"], num_inference_steps=30,
              guidance_scale=5.0)
if P["mode"] == "image":
    import base64
    with open("/kaggle/working/vexora-input.png", "wb") as f:
        f.write(base64.b64decode(P["image_b64"]))
    result = pipe(image=load_image("/kaggle/working/vexora-input.png"),
                  **common)
else:
    result = pipe(**common)
export_to_video(result.frames[0], "/kaggle/working/vexora-output.mp4", fps=16)
print("VEXORA_OK video salvo", flush=True)
''' % json.dumps(params)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--mode", choices=["text", "image"], required=True)
    ap.add_argument("--prompt", default="")
    ap.add_argument("--format", default="9:16")
    ap.add_argument("--duration", type=int, default=5)
    ap.add_argument("--image", default="")
    ap.add_argument("--output", required=True)
    ap.add_argument("--timeout", type=int, default=5400)
    args = ap.parse_args()
    cred = kb.credentials(args.root)
    if not kb.connection_status(args.root)["connected"]:
        print("ERRO: Kaggle não conectado", flush=True)
        return 2
    image_b64 = ""
    if args.mode == "image" and args.image and os.path.isfile(args.image):
        with open(args.image, "rb") as f:
            image_b64 = base64.b64encode(f.read()).decode()
    slug = "vexora-wan-" + uuid.uuid4().hex[:8]
    try:
        kb.run_kernel_job(
            cred, slug, "VEXORA Wan2.2 " + slug[-8:],
            kernel_script(args.prompt, args.mode, args.format,
                          args.duration, image_b64),
            args.output, timeout_s=args.timeout)
    except kb.KaggleError as e:
        print("ERRO: " + str(e), flush=True)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
