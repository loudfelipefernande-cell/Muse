"""Adaptador LTX-Video 2B — roda como subprocesso no python do modelo.

Usa os pipelines oficiais via diffusers:
  LTXPipeline (texto→vídeo) e LTXImageToVideoPipeline (imagem→vídeo),
  do repositório https://github.com/Lightricks/LTX-Video
  (pip install -e .[inference-script] no repo, ou diffusers atualizado).

Pesos locais: pasta baixada de Lightricks/LTX-Video (huggingface-cli),
apontada em models.json -> ltx.weights_dir. Nada é baixado em tempo de
geração (local_files_only=True): se faltar peso, o erro é real e aparece.

Imprime linhas "PROGRESS <0-100>" para o motor mostrar progresso real
(baseado nos passos de difusão concluídos).
"""
import argparse
import sys

SIZES = {"9:16": (512, 768), "16:9": (768, 512), "1:1": (512, 512)}


def build_command(cfg, req, output_path, input_image, root):
    import os
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ltx_video.py")
    cmd = [
        cfg.get("python", "python"), script,
        "--weights", cfg["_weights_dir_abs"],
        "--mode", req["mode"],
        "--prompt", req["prompt"],
        "--format", req["format"],
        "--duration", str(req["duration"]),
        "--output", output_path,
    ]
    if req["mode"] == "image" and input_image:
        cmd += ["--image", input_image]
    return cmd, root, ("file", output_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--mode", choices=["text", "image"], required=True)
    ap.add_argument("--prompt", default="")
    ap.add_argument("--format", default="9:16")
    ap.add_argument("--duration", type=int, default=5)
    ap.add_argument("--image", default="")
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    try:
        import torch
        from diffusers import LTXImageToVideoPipeline, LTXPipeline
        from diffusers.utils import export_to_video, load_image
    except ImportError as e:
        print(f"ERRO: dependência do LTX-Video ausente no python do modelo: {e}",
              flush=True)
        print("Instale conforme o README oficial: "
              "https://github.com/Lightricks/LTX-Video", flush=True)
        return 2

    if not torch.cuda.is_available():
        print("ERRO: CUDA indisponível — LTX-Video precisa de GPU NVIDIA "
              "(~8GB VRAM no mínimo com offload, 12-16GB recomendado).",
              flush=True)
        return 3

    width, height = SIZES.get(args.format, SIZES["9:16"])
    frames = max(25, min(257, args.duration * 24 + 1))
    steps = 40
    print("PROGRESS 2", flush=True)
    print("Carregando pesos locais do LTX-Video...", flush=True)

    def on_step(pipe, step, timestep, kwargs):
        print(f"PROGRESS {5 + int(90 * (step + 1) / steps)}", flush=True)
        return kwargs

    common = dict(
        prompt=args.prompt or "a cinematic scene",
        negative_prompt="worst quality, inconsistent motion, blurry, jittery, distorted",
        width=width, height=height, num_frames=frames,
        num_inference_steps=steps, guidance_scale=3.0,
        callback_on_step_end=on_step,
    )
    if args.mode == "image":
        pipe = LTXImageToVideoPipeline.from_pretrained(
            args.weights, torch_dtype=torch.bfloat16, local_files_only=True)
        pipe.enable_model_cpu_offload()
        image = load_image(args.image)
        result = pipe(image=image, **common)
    else:
        pipe = LTXPipeline.from_pretrained(
            args.weights, torch_dtype=torch.bfloat16, local_files_only=True)
        pipe.enable_model_cpu_offload()
        result = pipe(**common)

    export_to_video(result.frames[0], args.output, fps=24)
    print("PROGRESS 100", flush=True)
    print(f"Vídeo salvo em {args.output}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
