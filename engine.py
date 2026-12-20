import json
import math
import os
import subprocess
import time
import uuid
from functools import lru_cache
from pathlib import Path

import httpx
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageEnhance


class GenerationError(RuntimeError):
    pass


def _cover(image: Image.Image, width: int, height: int) -> Image.Image:
    image = image.convert("RGB")
    scale = max(width / image.width, height / image.height)
    resized = image.resize(
        (max(1, round(image.width * scale)), max(1, round(image.height * scale))),
        Image.Resampling.LANCZOS,
    )
    left = (resized.width - width) // 2
    top = (resized.height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def _motion_frame(
    base: Image.Image,
    frame_number: int,
    total_frames: int,
    motion: str,
) -> np.ndarray:
    progress = frame_number / max(1, total_frames - 1)
    ease = progress * progress * (3 - 2 * progress)

    if motion == "zoom":
        zoom = 1.08 + 0.14 * ease
        pan_x = 0.0
        pan_y = 0.0
    elif motion == "pan":
        zoom = 1.10
        pan_x = (ease - 0.5) * 0.12
        pan_y = (0.5 - ease) * 0.04
    else:
        zoom = 1.08 + 0.10 * ease
        pan_x = (ease - 0.5) * 0.04
        pan_y = (ease - 0.5) * 0.04

    source_width = round(base.width / zoom)
    source_height = round(base.height / zoom)
    left = round((base.width - source_width) * (0.5 + pan_x))
    top = round((base.height - source_height) * (0.5 + pan_y))
    left = max(0, min(base.width - source_width, left))
    top = max(0, min(base.height - source_height, top))

    frame = base.crop((left, top, left + source_width, top + source_height))
    frame = frame.resize((base.width, base.height), Image.Resampling.LANCZOS)

    # A restrained cinematic grade keeps the default output close to social media presets.
    frame = ImageEnhance.Contrast(frame).enhance(1.04)
    frame = ImageEnhance.Color(frame).enhance(1.03)
    return np.asarray(frame)


def generate_motion_video(
    image_path: Path,
    output_path: Path,
    motion: str,
    duration: int,
    fps: int,
    width: int,
    height: int,
) -> None:
    image = Image.open(image_path)
    base = _cover(image, width, height)
    total_frames = duration * fps

    writer = imageio_ffmpeg.write_frames(
        str(output_path),
        (width, height),
        fps=fps,
        pix_fmt_in="rgb24",
        pix_fmt_out="yuv420p",
        quality=7,
        macro_block_size=1,
        output_params=["-movflags", "+faststart"],
    )
    writer.send(None)
    for frame_number in range(total_frames):
        writer.send(_motion_frame(base, frame_number, total_frames, motion).tobytes())
    writer.close()


@lru_cache(maxsize=1)
def _load_wan_pipeline():
    try:
        import torch
        from diffusers import WanImageToVideoPipeline
    except ImportError as exc:
        raise GenerationError(
            "Wan I2V nao esta instalado. Instale o PyTorch com suporte CUDA e "
            "execute: pip install -r requirements-ai.txt"
        ) from exc

    if not torch.cuda.is_available():
        raise GenerationError(
            "Wan I2V requer GPU NVIDIA com CUDA. Verifique a instalacao do PyTorch/CUDA "
            "ou configure um servidor ComfyUI com GPU."
        )

    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    model_id = os.getenv("WAN_MODEL_ID", "Wan-AI/Wan2.1-I2V-14B-480P-Diffusers")
    try:
        pipeline = WanImageToVideoPipeline.from_pretrained(
            model_id,
            torch_dtype=dtype,
        )
        pipeline.enable_model_cpu_offload()
        pipeline.vae.enable_tiling()
    except (OSError, RuntimeError, ValueError) as exc:
        raise GenerationError(
            f"Nao foi possivel carregar o modelo Wan ({model_id}): {exc}"
        ) from exc
    return pipeline


def generate_wan_video(
    image_path: Path,
    output_path: Path,
    prompt: str,
    duration: int,
    width: int,
    height: int,
    seed: int,
) -> None:
    pipeline = _load_wan_pipeline()
    import torch
    from diffusers.utils import export_to_video

    image = Image.open(image_path).convert("RGB")

    # Keep the requested aspect ratio while staying near the model's 480p pixel budget.
    scale = min(1.0, math.sqrt((832 * 480) / (width * height)))
    model_width = max(256, round(width * scale / 16) * 16)
    model_height = max(256, round(height * scale / 16) * 16)
    requested_frames = duration * 16
    num_frames = max(17, ((requested_frames - 1) // 4) * 4 + 1)

    try:
        result = pipeline(
            image=image,
            prompt=prompt or "Subtle natural movement, cinematic camera motion.",
            negative_prompt="blurry, distorted, low quality, unnatural motion, flicker",
            height=model_height,
            width=model_width,
            num_frames=num_frames,
            num_inference_steps=30,
            guidance_scale=5.0,
            generator=torch.Generator(device="cuda").manual_seed(seed),
        )
        export_to_video(result.frames[0], str(output_path), fps=16)
    except torch.cuda.OutOfMemoryError as exc:
        raise GenerationError(
            "A GPU ficou sem memoria. Feche outros processos, reduza a resolucao "
            "ou use uma GPU com mais VRAM."
        ) from exc
    except (OSError, RuntimeError, ValueError) as exc:
        raise GenerationError(f"A geracao Wan falhou: {exc}") from exc


def run_liveportrait(
    image_path: Path,
    driving_path: Path | None,
    output_path: Path,
    prompt: str,
) -> bool:
    script = os.getenv("LIVEPORTRAIT_SCRIPT")
    if not script:
        return False
    if driving_path is None:
        return False

    python = os.getenv("LIVEPORTRAIT_PYTHON", "python")
    script_path = Path(script)
    if not script_path.is_file():
        raise GenerationError(f"LIVEPORTRAIT_SCRIPT nao existe: {script_path}")

    command = [
        python,
        str(script_path),
        "-s",
        str(image_path),
        "-d",
        str(driving_path),
        "-o",
        str(output_path),
    ]
    extra_args = os.getenv("LIVEPORTRAIT_ARGS")
    if extra_args:
        command.extend(extra_args.split())

    try:
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=int(os.getenv("LIVEPORTRAIT_TIMEOUT", "1800")),
        )
    except subprocess.TimeoutExpired as exc:
        raise GenerationError("LivePortrait excedeu o tempo limite") from exc

    if result.returncode != 0:
        detail = (result.stderr or result.stdout)[-1500:]
        raise GenerationError(f"LivePortrait falhou: {detail}")
    return output_path.is_file()


def run_comfyui(
    image_path: Path,
    prompt: str,
    output_path: Path,
) -> bool:
    base_url = os.getenv("COMFYUI_API_URL")
    workflow_path = os.getenv("COMFYUI_WORKFLOW")
    if not base_url or not workflow_path:
        return False

    workflow_file = Path(workflow_path)
    if not workflow_file.is_file():
        raise GenerationError(f"COMFYUI_WORKFLOW nao existe: {workflow_file}")

    workflow = json.loads(workflow_file.read_text())
    workflow_text = json.dumps(workflow)
    workflow_text = workflow_text.replace("__PROMPT__", prompt.replace('"', '\\"'))

    upload_name = f"{uuid.uuid4().hex}{image_path.suffix}"
    with httpx.Client(base_url=base_url, timeout=60) as client:
        with image_path.open("rb") as image_file:
            response = client.post(
                "/upload/image",
                files={"image": (upload_name, image_file, "application/octet-stream")},
                data={"overwrite": "true"},
            )
        response.raise_for_status()
        workflow_text = workflow_text.replace("__IMAGE__", upload_name)
        prompt_response = client.post("/prompt", json={"prompt": json.loads(workflow_text)})
        prompt_response.raise_for_status()
        prompt_id = prompt_response.json()["prompt_id"]

        deadline = time.monotonic() + int(os.getenv("COMFYUI_TIMEOUT", "1800"))
        while time.monotonic() < deadline:
            history_response = client.get(f"/history/{prompt_id}")
            history_response.raise_for_status()
            history = history_response.json().get(prompt_id)
            if history and history.get("outputs"):
                for node_output in history["outputs"].values():
                    for output_type in ("images", "videos", "gifs"):
                        for item in node_output.get(output_type, []):
                            filename = item.get("filename")
                            if not filename:
                                continue
                            params = {
                                "filename": filename,
                                "subfolder": item.get("subfolder", ""),
                                "type": item.get("type", "output"),
                            }
                            download = client.get("/view", params=params)
                            download.raise_for_status()
                            with output_path.open("wb") as target:
                                target.write(download.content)
                            if output_path.stat().st_size:
                                return True
            time.sleep(2)

    raise GenerationError("ComfyUI excedeu o tempo limite")


def generate_video(
    image_path: Path,
    prompt: str,
    engine: str,
    motion: str,
    duration: int,
    fps: int,
    width: int,
    height: int,
    job_id: str,
    output_dir: Path,
    driving_video: Path | None,
) -> Path:
    output_path = output_dir / f"{job_id}.mp4"
    engine = engine.lower()

    if engine in {"wan", "auto"}:
        generate_wan_video(
            image_path=image_path,
            output_path=output_path,
            prompt=prompt,
            duration=duration,
            width=width,
            height=height,
            seed=int(job_id[:8], 16),
        )
        if output_path.is_file():
            return output_path

    if engine == "liveportrait":
        if driving_video is not None:
            if run_liveportrait(image_path, driving_video, output_path, prompt):
                return output_path

    if engine in {"comfyui", "auto"}:
        if run_comfyui(image_path, prompt, output_path):
            return output_path

    if engine == "liveportrait":
        raise GenerationError("LivePortrait precisa de um video de referencia")
    if engine == "comfyui":
        raise GenerationError("ComfyUI nao esta configurado")
    if engine == "camera":
        generate_motion_video(
            image_path=image_path,
            output_path=output_path,
            motion=motion,
            duration=duration,
            fps=fps,
            width=width,
            height=height,
        )
        return output_path
    if engine in {"wan", "auto"}:
        raise GenerationError("Nenhum motor real de geracao de video esta configurado")
    raise GenerationError(f"Motor desconhecido: {engine}")
