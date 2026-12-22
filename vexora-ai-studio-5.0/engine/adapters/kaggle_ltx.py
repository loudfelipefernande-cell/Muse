"""Adaptador LTX-Video via Kaggle (GPU grátis da conta do usuário).

Mesmo contrato dos outros adaptadores: build_command() devolve o comando
do subprocesso; rodando como script, ele faz push de um kernel privado
GPU+internet que instala diffusers e roda o LTX-Video 2B oficial
(Lightricks/LTX-Video, texto→vídeo e imagem→vídeo) numa Tesla T4 15GB
(fp16 + model CPU offload + VAE tiling), salva o MP4 no output do kernel,
e este processo faz poll do status real e baixa o vídeo.

Sem token no código/ZIP/log: ver kaggle_backend.credentials().
"""
import argparse
import base64
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kaggle_backend as kb  # noqa: E402

SIZES = {"9:16": (512, 768), "16:9": (768, 512), "1:1": (512, 512)}
MAX_FRAMES = 257  # ~10,7s a 24fps; acima disso a T4 sofre demais


def build_command(cfg, req, output_path, input_image, root):
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "kaggle_ltx.py")
    cmd = [cfg.get("python", "python"), script,
           "--root", root,
           "--mode", req["mode"],
           "--prompt", req["prompt"],
           "--format", req["format"],
           "--duration", str(req["duration"]),
           "--output", output_path]
    if req["mode"] == "image" and input_image:
        cmd += ["--image", input_image]
    return cmd, root, ("file", output_path)


def kernel_script(prompt, mode, fmt, duration, image_b64=""):
    width, height = SIZES.get(fmt, SIZES["9:16"])
    frames = max(25, min(MAX_FRAMES, duration * 24 + 1))
    frames = ((frames - 1) // 8) * 8 + 1  # LTX pede 8n+1
    params = {"prompt": prompt or "a cinematic scene", "mode": mode,
              "width": width, "height": height, "frames": frames,
              "image_b64": image_b64}
    return '''
import json, subprocess, sys
P = json.loads(%r)
print("VEXORA LTX-Video no Kaggle: instalando diffusers...", flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q",
                "diffusers>=0.32", "transformers", "accelerate",
                "sentencepiece", "protobuf", "imageio[ffmpeg]"],
               check=True)
import torch
print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available()
      else "SEM GPU", flush=True)
assert torch.cuda.is_available(), "kernel sem GPU (ative GPU no Kaggle)"
from diffusers import LTXImageToVideoPipeline, LTXPipeline
from diffusers.utils import export_to_video, load_image
print("Baixando pesos Lightricks/LTX-Video e carregando (fp16+offload)...",
      flush=True)
cls = LTXImageToVideoPipeline if P["mode"] == "image" else LTXPipeline
pipe = cls.from_pretrained("Lightricks/LTX-Video", torch_dtype=torch.float16)
pipe.enable_model_cpu_offload()
try:
    pipe.vae.enable_tiling()
except Exception:
    pass
common = dict(
    prompt=P["prompt"],
    negative_prompt="worst quality, inconsistent motion, blurry, jittery, distorted",
    width=P["width"], height=P["height"], num_frames=P["frames"],
    num_inference_steps=30, guidance_scale=3.0)
print("Gerando", P["frames"], "frames", P["width"], "x", P["height"], flush=True)
if P["mode"] == "image":
    import base64
    with open("/kaggle/working/vexora-input.png", "wb") as f:
        f.write(base64.b64decode(P["image_b64"]))
    image = load_image("/kaggle/working/vexora-input.png")
    result = pipe(image=image, **common)
else:
    result = pipe(**common)
export_to_video(result.frames[0], "/kaggle/working/vexora-output.mp4", fps=24)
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
    ap.add_argument("--timeout", type=int, default=3600)
    args = ap.parse_args()

    cred = kb.credentials(args.root)
    status = kb.connection_status(args.root)
    if not status["connected"]:
        print("ERRO: Kaggle não conectado. Falta: "
              + "; ".join(status["missing"]), flush=True)
        return 2
    image_b64 = ""
    if args.mode == "image":
        if not args.image or not os.path.isfile(args.image):
            print("ERRO: imagem de entrada não encontrada", flush=True)
            return 2
        with open(args.image, "rb") as f:
            image_b64 = base64.b64encode(f.read()).decode()
        if len(image_b64) > 6_000_000:
            print("ERRO: imagem grande demais para enviar ao kernel "
                  "(reduza para menos de ~4 MB)", flush=True)
            return 2
    slug = "vexora-ltx-" + uuid.uuid4().hex[:8]
    script = kernel_script(args.prompt, args.mode, args.format,
                           args.duration, image_b64)
    try:
        kb.run_kernel_job(cred, slug, "VEXORA LTX-Video " + slug[-8:],
                          script, args.output, timeout_s=args.timeout)
    except kb.KaggleError as e:
        print("ERRO: " + str(e), flush=True)
        return 3
    print(f"Vídeo salvo em {args.output}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
