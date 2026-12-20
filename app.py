import json
import importlib.util
import os
import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from engine import GenerationError, generate_video

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "outputs"
UPLOAD_DIR = ROOT / "uploads"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="Muse Video Generator",
    description="Gerador local de vídeos a partir de imagens.",
)


@app.get("/api/health")
def health():
    try:
        import torch

        cuda_available = torch.cuda.is_available()
        gpu_name = torch.cuda.get_device_name(0) if cuda_available else None
    except ImportError:
        cuda_available = False
        gpu_name = None

    return {
        "status": "ok",
        "wan_dependencies": (
            importlib.util.find_spec("diffusers") is not None
            and importlib.util.find_spec("torch") is not None
        ),
        "cuda": cuda_available,
        "gpu": gpu_name,
        "liveportrait": bool(os.getenv("LIVEPORTRAIT_SCRIPT")),
        "comfyui": bool(os.getenv("COMFYUI_API_URL")),
    }


@app.post("/api/generate")
def generate(
    image: UploadFile = File(...),
    prompt: str = Form(""),
    engine: str = Form("auto"),
    motion: str = Form("cinematic"),
    duration: int = Form(5),
    fps: int = Form(24),
    width: int = Form(720),
    height: int = Form(1280),
    driving_video: UploadFile | None = File(None),
):
    if duration < 1 or duration > 5:
        raise HTTPException(status_code=400, detail="duration deve ficar entre 1 e 5 segundos")
    if fps < 12 or fps > 60:
        raise HTTPException(status_code=400, detail="fps deve ficar entre 12 e 60")
    if width < 256 or height < 256 or width > 1920 or height > 1920:
        raise HTTPException(status_code=400, detail="dimensoes invalidas")

    job_id = uuid.uuid4().hex
    image_suffix = Path(image.filename or "image").suffix.lower()
    if image_suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise HTTPException(status_code=400, detail="envie uma imagem JPG, PNG ou WebP")

    image_path = UPLOAD_DIR / f"{job_id}{image_suffix}"
    with image_path.open("wb") as target:
        shutil.copyfileobj(image.file, target)

    driving_path = None
    if driving_video is not None:
        driving_suffix = Path(driving_video.filename or "driving.mp4").suffix.lower()
        driving_path = UPLOAD_DIR / f"{job_id}-driving{driving_suffix}"
        with driving_path.open("wb") as target:
            shutil.copyfileobj(driving_video.file, target)

    try:
        video_path = generate_video(
            image_path=image_path,
            prompt=prompt,
            engine=engine,
            motion=motion,
            duration=duration,
            fps=fps,
            width=width,
            height=height,
            job_id=job_id,
            output_dir=OUTPUT_DIR,
            driving_video=driving_path,
        )
    except GenerationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        image_path.unlink(missing_ok=True)
        if driving_path:
            driving_path.unlink(missing_ok=True)

    return {
        "job_id": job_id,
        "video_url": f"/api/videos/{video_path.name}",
    }


@app.get("/api/videos/{filename}")
def get_video(filename: str):
    video_path = OUTPUT_DIR / filename
    if not video_path.is_file() or video_path.suffix.lower() != ".mp4":
        raise HTTPException(status_code=404, detail="video nao encontrado")
    return FileResponse(video_path, media_type="video/mp4", filename=filename)


app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="static")
