#!/usr/bin/env python3
"""VEXORA AI STUDIO 5.0 — motor local de IA (só biblioteca padrão).

Sobe um servidor HTTP em 127.0.0.1:8765 que:
  GET  /status          -> detecção REAL: GPU (nvidia-smi), python/torch/
                           diffusers de cada modelo, repo e pesos no disco.
  POST /generate        -> cria job real chamando o adaptador do modelo
                           (subprocesso). Se faltar algo, recusa com a lista
                           exata do que falta — nunca simula geração.
  GET  /jobs/<id>       -> estado, progresso e log reais do subprocesso.
  GET  /outputs/<arq>   -> serve o MP4 gerado.

Uma geração por vez. Sem API externa, sem chave, sem custo.
Configuração: ../models.json (ou variável VEXORA_MODELS_JSON).
"""
import base64
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ENGINE_DIR)
sys.path.insert(0, ENGINE_DIR)

from adapters import (hunyuan, kaggle_backend, kaggle_ltx,
                      kaggle_wan, ltx_video, wan22)  # noqa: E402

ADAPTERS = {"wan22": wan22, "ltx": ltx_video, "hunyuan": hunyuan,
            "ltx_kaggle": kaggle_ltx, "wan_kaggle": kaggle_wan}
REPO_SCRIPTS = {"wan22": "generate.py", "hunyuan": "sample_video.py"}
MODEL_PACKAGES = {"wan22": ["torch"], "ltx": ["torch", "diffusers"],
                  "hunyuan": ["torch"]}
FORMATS = ("9:16", "16:9", "1:1")
MAX_IMAGE_BYTES = 8 * 1024 * 1024


def config_path():
    return os.environ.get("VEXORA_MODELS_JSON") or os.path.join(ROOT, "models.json")


def load_config():
    with open(config_path(), "r", encoding="utf-8") as f:
        cfg = json.load(f)
    for model in cfg.get("models", {}).values():
        # "python" no Windows, "python3" no Linux: usa o que existir
        py = model.get("python", "python")
        if os.sep not in py and not shutil.which(py):
            alt = "python3" if py == "python" else "python"
            if shutil.which(alt):
                model["python"] = alt
        for key in ("repo_dir", "weights_dir"):
            if model.get(key):
                model["_" + key + "_abs"] = resolve_path(model[key])
    return cfg


def resolve_path(p):
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(ROOT, p))


def outputs_dir(cfg):
    d = resolve_path(cfg.get("engine", {}).get("outputs_dir", "outputs"))
    os.makedirs(d, exist_ok=True)
    return d


# ---------------------------------------------------------------- detecção
def detect_gpu():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return {"present": False, "name": None, "vram_gb": None,
                "detail": "nvidia-smi não encontrado (sem GPU NVIDIA detectada)"}
    try:
        out = subprocess.run(
            [exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=15)
        line = out.stdout.strip().splitlines()[0]
        name, mem = [x.strip() for x in line.rsplit(",", 1)]
        return {"present": True, "name": name,
                "vram_gb": round(int(mem) / 1024, 1), "detail": "ok"}
    except Exception as e:  # nvidia-smi existe mas falhou: reporta de verdade
        return {"present": False, "name": None, "vram_gb": None,
                "detail": f"nvidia-smi falhou: {e}"}


_pkg_cache = {}


def python_has_package(python_exe, package):
    """Verifica no python DO MODELO se o pacote existe (sem importar pesado)."""
    key = (python_exe, package)
    if key in _pkg_cache:
        return _pkg_cache[key]
    exe = shutil.which(python_exe) if os.sep not in python_exe else python_exe
    if not exe or not os.path.exists(exe):
        result = False
    elif os.path.abspath(exe) == os.path.abspath(sys.executable):
        result = importlib.util.find_spec(package) is not None
    else:
        try:
            r = subprocess.run(
                [exe, "-c",
                 "import importlib.util,sys;"
                 f"sys.exit(0 if importlib.util.find_spec({package!r}) else 1)"],
                capture_output=True, timeout=30)
            result = r.returncode == 0
        except Exception:
            result = False
    _pkg_cache[key] = result
    return result


def dir_nonempty(path):
    return bool(path) and os.path.isdir(path) and bool(os.listdir(path))


def model_status(key, cfg, gpu):
    model = cfg["models"][key]
    if model.get("backend") == "closed":
        return {
            "label": model.get("label", key),
            "ready": False,
            "missing": ["modelo fechado — só via conta/API oficial do "
                        "Kling (paga); não roda local nem vem no ZIP"],
            "modes": model.get("modes", ["text"]),
            "min_vram_gb": 0,
            "backend": "closed",
            "detail": model.get("detail", ""),
        }
    if model.get("backend") == "kaggle":
        conn = kaggle_backend.connection_status(ROOT)
        return {
            "label": model.get("label", key),
            "ready": conn["connected"],
            "missing": conn["missing"],
            "modes": model.get("modes", ["text"]),
            "min_vram_gb": 0,
            "backend": "kaggle",
            "kaggle_username": conn["username"],
            "detail": ("roda na GPU grátis do Kaggle (Tesla T4 15GB, "
                       "cota ~30h/semana da sua conta); demora minutos"),
        }
    missing = []
    python_exe = model.get("python", "python")
    if os.sep in python_exe:
        python_ok = os.path.exists(python_exe)
    else:
        python_ok = shutil.which(python_exe) is not None
    if not python_ok:
        missing.append(f"python do modelo não encontrado: {python_exe} "
                       "(ajuste em models.json)")
    repo = model.get("_repo_dir_abs")
    if repo:
        script = REPO_SCRIPTS.get(key)
        if not os.path.isdir(repo):
            missing.append(f"repositório oficial não clonado em {model['repo_dir']}")
        elif script and not os.path.isfile(os.path.join(repo, script)):
            missing.append(f"{script} não encontrado em {model['repo_dir']} "
                           "(clone incompleto?)")
    weights = model.get("_weights_dir_abs")
    if weights and not dir_nonempty(weights):
        missing.append(f"pesos do modelo não encontrados em {model['weights_dir']} "
                       "(baixe conforme models/README.md)")
    if python_ok:
        for pkg in MODEL_PACKAGES.get(key, []):
            if not python_has_package(python_exe, pkg):
                missing.append(f"pacote '{pkg}' não instalado no python do modelo")
    min_vram = model.get("min_vram_gb", 0)
    if not gpu["present"]:
        missing.append(f"GPU NVIDIA não detectada ({gpu['detail']}); "
                       f"este modelo pede >= {min_vram}GB de VRAM")
    elif gpu["vram_gb"] is not None and gpu["vram_gb"] < min_vram:
        missing.append(f"VRAM insuficiente: GPU tem {gpu['vram_gb']}GB, "
                       f"modelo pede >= {min_vram}GB")
    detail = ""
    if key == "hunyuan":
        detail = ("não roda na GPU grátis do Kaggle (Tesla T4 15GB): "
                  "HunyuanVideo pede >= 45GB de VRAM; só ativa numa "
                  "máquina com GPU >= 45GB + pesos locais")
    return {
        "label": model.get("label", key),
        "ready": not missing,
        "missing": missing,
        "modes": model.get("modes", ["text"]),
        "min_vram_gb": min_vram,
        "detail": detail,
    }


def connector_manifest(cfg=None):
    """Manifesto do conector VEXORA: como um agente (ex.: Mus) opera o estúdio."""
    cfg = cfg or load_config()
    eng = cfg.get("engine", {})
    base = f"http://{eng.get('host', '127.0.0.1')}:{eng.get('port', 8765)}"
    return {
        "name": "VEXORA AI STUDIO Connector",
        "version": "5.0",
        "base_url": base,
        "description": ("Conector local do estúdio VEXORA. Um agente se "
                        "conecta lendo este manifesto, checa /status, gera "
                        "com POST /generate, acompanha /jobs/<id> e baixa "
                        "o MP4 em /outputs/<arquivo>. Sem API paga."),
        "endpoints": [
            {"method": "GET", "path": "/connector",
             "description": "este manifesto + status resumido"},
            {"method": "POST", "path": "/connector/connect",
             "body": {"agent": "Mus"},
             "description": "agente se conecta ao estúdio; presença aparece no site e no /status"},
            {"method": "GET", "path": "/status",
             "description": "GPU local, modelos prontos/faltando, Kaggle conectado"},
            {"method": "GET", "path": "/models",
             "description": "só a lista de modelos com ready/missing/modes"},
            {"method": "POST", "path": "/connect/kaggle",
             "body": {"username": "seu_usuario_kaggle", "token": "KGAT_..."},
             "description": ("valida o token com leitura real e guarda só "
                             "no config local do motor (fora do ZIP)")},
            {"method": "POST", "path": "/disconnect/kaggle",
             "description": "apaga o token guardado localmente"},
            {"method": "POST", "path": "/generate",
             "body": {"model": "ltx_kaggle|wan_kaggle|wan22|ltx|hunyuan (kling é fechado, não gera aqui)",
                      "mode": "text|image", "prompt": "descrição da cena",
                      "format": "9:16|16:9|1:1", "duration": "3-30 (s)",
                      "image": "data:image/png;base64,... (só mode=image)"},
             "description": "cria job real; 202 {job_id} ou 409 com o que falta"},
            {"method": "GET", "path": "/jobs/<id>",
             "description": "state running|done|error, progress, log_tail, output"},
            {"method": "GET", "path": "/outputs/<arquivo>",
             "description": "baixa o MP4 gerado"},
        ],
        "models": list(cfg.get("models", {}).keys()),
        "resources": {"modelstudio": MODELSTUDIO_RESOURCES},
        "notes": [
            "ltx_kaggle e wan_kaggle rodam na GPU grátis do Kaggle do usuário conectado "
            "(demora minutos, cota ~30h/semana).",
            "Modelos locais (wan22/ltx/hunyuan) exigem GPU+pesos nesta máquina.",
            "Nenhuma geração é simulada: sem modelo pronto, /generate "
            "responde 409 com a lista exata do que falta.",
            "Uma geração por vez.",
        ],
    }


MODELSTUDIO_RESOURCES=[
 {"name":"cli","url":"https://github.com/modelstudioai/cli","status":"precisa chave Model Studio (paga)"},
 {"name":"skills","url":"https://github.com/modelstudioai/skills","status":"precisa chave Model Studio (paga)"},
 {"name":"OpenAgentPack","url":"https://github.com/modelstudioai/OpenAgentPack","status":"codigo aberto; nuvem pede conta/chave"},
 {"name":"openwork","url":"https://github.com/modelstudioai/openwork","status":"app aberto; modelos pedem chave"},
 {"name":"livetranslatedemo","url":"https://github.com/modelstudioai/livetranslatedemo","status":"precisa chave DashScope (paga)"},
 {"name":"awesome-happyhorse-prompts","url":"https://github.com/modelstudioai/awesome-happyhorse-prompts","status":"repo nao encontrado (404)"},
 {"name":"modelstudioai.github.io","url":"https://github.com/modelstudioai/modelstudioai.github.io","status":"so site/documentacao"},
 {"name":"blog","url":"https://github.com/modelstudioai/blog","status":"so leitura"},
 {"name":".github","url":"https://github.com/modelstudioai/.github","status":"so perfil da org"},
]
AGENT_PRESENCE={"connected":False,"agent":None,"since":None}

def full_status(cfg=None):
    cfg = cfg or load_config()
    gpu = detect_gpu()
    return {
        "engine": "VEXORA AI STUDIO 5.0",
        "gpu": gpu,
        "kaggle": kaggle_backend.connection_status(ROOT),
        "agent": dict(AGENT_PRESENCE),
        "models": {k: model_status(k, cfg, gpu) for k in cfg.get("models", {})},
    }


# ---------------------------------------------------------------- validação
def validate_request(data, cfg):
    """Retorna (req, erro). Não cria nada se inválido."""
    if not isinstance(data, dict):
        return None, "corpo JSON inválido"
    model = data.get("model")
    if model not in cfg.get("models", {}):
        return None, f"modelo desconhecido: {model!r} (use {sorted(cfg['models'])})"
    mode = data.get("mode", "text")
    if mode not in ("text", "image"):
        return None, f"modo inválido: {mode!r}"
    modes = cfg["models"][model].get("modes", ["text"])
    if mode not in modes:
        label = cfg["models"][model].get("label", model)
        return None, (f"{label} não suporta o modo imagem neste repositório "
                      "oficial (só texto→vídeo). Escolha outro modelo.")
    prompt = str(data.get("prompt") or "").strip()[:500]
    if mode == "text" and not prompt:
        return None, "escreva uma ideia (prompt) primeiro"
    fmt = data.get("format", "9:16")
    if fmt not in FORMATS:
        return None, f"formato inválido: {fmt!r} (use 9:16, 16:9 ou 1:1)"
    try:
        duration = int(data.get("duration", 5))
    except (TypeError, ValueError):
        return None, "duração inválida"
    if not 3 <= duration <= 30:
        return None, "duração deve ficar entre 3 e 30 segundos"
    image_bytes = None
    if mode == "image":
        raw = str(data.get("image") or "")
        m = re.match(r"^data:image/(png|jpeg|jpg|webp);base64,(.+)$", raw, re.S)
        if not m:
            return None, "imagem ausente ou inválida (PNG, JPG ou WEBP)"
        try:
            image_bytes = base64.b64decode(m.group(2), validate=True)
        except Exception:
            return None, "imagem base64 inválida"
        if len(image_bytes) > MAX_IMAGE_BYTES:
            return None, "imagem acima de 8 MB"
    req = {"model": model, "mode": mode, "prompt": prompt, "format": fmt,
           "duration": duration, "_image_bytes": image_bytes}
    return req, None


# ---------------------------------------------------------------- jobs
JOBS = {}
JOBS_LOCK = threading.Lock()


def running_job():
    for job in JOBS.values():
        if job["state"] == "running":
            return job
    return None


def start_job(req, cfg):
    job_id = uuid.uuid4().hex[:12]
    out_dir = outputs_dir(cfg)
    output_path = os.path.join(out_dir, f"vexora-{req['model']}-{job_id}.mp4")
    input_image = None
    if req.get("_image_bytes"):
        input_image = os.path.join(out_dir, f"input-{job_id}.png")
        with open(input_image, "wb") as f:
            f.write(req["_image_bytes"])
    job = {"id": job_id, "model": req["model"], "mode": req["mode"],
           "state": "running", "progress": 0, "log": [], "error": None,
           "output": None, "created": time.time()}
    with JOBS_LOCK:
        JOBS[job_id] = job
    thread = threading.Thread(target=_run_job,
                              args=(job, req, cfg, output_path, input_image),
                              daemon=True)
    thread.start()
    return job


def _run_job(job, req, cfg, output_path, input_image):
    try:
        adapter = ADAPTERS[req["model"]]
        model_cfg = cfg["models"][req["model"]]
        cmd, cwd, expected = adapter.build_command(
            model_cfg, req, output_path, input_image, ROOT)
        job["log"].append("Comando: " + " ".join(str(c) for c in cmd))
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True,
                                bufsize=1)
        for line in proc.stdout:
            line = line.rstrip()
            if not line:
                continue
            m = re.search(r"PROGRESS\s+(\d{1,3})", line)
            if m:
                job["progress"] = max(job["progress"], min(100, int(m.group(1))))
            pct = re.search(r"(\d{1,3})%\|", line)  # tqdm dos modelos
            if pct:
                job["progress"] = max(job["progress"], min(99, int(pct.group(1))))
            job["log"].append(line)
            job["log"] = job["log"][-80:]
        code = proc.wait()
        final = _collect_output(expected, output_path)
        if code != 0:
            job["state"] = "error"
            job["error"] = (f"o modelo terminou com código {code}. "
                            "Últimas linhas do log:\n" +
                            "\n".join(job["log"][-12:]))
        elif not final:
            job["state"] = "error"
            job["error"] = ("o modelo terminou sem gerar MP4. "
                            "Últimas linhas do log:\n" +
                            "\n".join(job["log"][-12:]))
        else:
            job["state"] = "done"
            job["progress"] = 100
            job["output"] = os.path.basename(final)
    except Exception as e:
        job["state"] = "error"
        job["error"] = f"falha ao executar o modelo: {e}"
    finally:
        if input_image and os.path.exists(input_image):
            try:
                os.unlink(input_image)
            except OSError:
                pass


def _collect_output(expected, output_path):
    kind, path = expected
    if kind == "file":
        return path if os.path.isfile(path) and os.path.getsize(path) > 0 else None
    if kind == "newest_in" and os.path.isdir(path):
        mp4s = [os.path.join(path, f) for f in os.listdir(path)
                if f.lower().endswith(".mp4")]
        if not mp4s:
            return None
        newest = max(mp4s, key=os.path.getmtime)
        if os.path.abspath(newest) != os.path.abspath(output_path):
            shutil.copyfile(newest, output_path)
        return output_path
    return None


def public_job(job):
    return {k: job[k] for k in
            ("id", "model", "mode", "state", "progress", "error", "output")}
    # log vai separado para não pesar: incluído abaixo no handler


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "VexoraEngine/5.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("[vexora] " + fmt % args + "\n")

    def _send_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/connector":
            try:
                data = connector_manifest()
                data["status"] = full_status()
                self._send_json(200, data)
            except Exception as e:
                self._send_json(500, {"error": f"erro no conector: {e}"})
            return
        if path == "/models":
            try:
                self._send_json(200, {"models": full_status()["models"]})
            except Exception as e:
                self._send_json(500, {"error": f"erro ao listar modelos: {e}"})
            return
        if path in ("/", "/status"):
            try:
                self._send_json(200, full_status())
            except Exception as e:
                self._send_json(500, {"error": f"erro ao ler configuração: {e}"})
            return
        m = re.match(r"^/jobs/([a-f0-9]+)$", path)
        if m:
            job = JOBS.get(m.group(1))
            if not job:
                self._send_json(404, {"error": "job não encontrado"})
                return
            data = public_job(job)
            data["log_tail"] = job["log"][-15:]
            self._send_json(200, data)
            return
        m = re.match(r"^/outputs/([\w.\-]+)$", path)
        if m and m.group(1).lower().endswith(".mp4"):
            cfg = load_config()
            file_path = os.path.join(outputs_dir(cfg),
                                     os.path.basename(m.group(1)))
            if os.path.isfile(file_path):
                size = os.path.getsize(file_path)
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Content-Length", str(size))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                with open(file_path, "rb") as f:
                    shutil.copyfileobj(f, self.wfile)
                return
            self._send_json(404, {"error": "arquivo não encontrado"})
            return
        self._send_json(404, {"error": "rota não encontrada"})

    def do_POST(self):
        path = self.path.split("?")[0]
        if path not in ("/generate", "/connect/kaggle",
                        "/disconnect/kaggle", "/connector/connect"):
            self._send_json(404, {"error": "rota não encontrada"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            self._send_json(400, {"error": "JSON inválido"})
            return
        if path == "/connector/connect":
            import time as _t
            AGENT_PRESENCE.update({"connected": True,
                                   "agent": str(data.get("agent") or "agente")[:40],
                                   "since": _t.strftime("%Y-%m-%d %H:%M:%S")})
            self._send_json(200, {"connected": True, "agent": AGENT_PRESENCE["agent"],
                                  "message": AGENT_PRESENCE["agent"] + " conectado à VEXORA ✓",
                                  "status": full_status()})
            return
        if path == "/disconnect/kaggle":
            local = kaggle_backend.read_local_config(ROOT)
            local.pop("kaggle_token", None)
            kaggle_backend.write_local_config(ROOT, local)
            self._send_json(200, {"connected": False,
                                  "message": "token apagado do motor local"})
            return
        if path == "/connect/kaggle":
            username = str(data.get("username") or "").strip()
            token = str(data.get("token") or "").strip()
            if not username or not token:
                self._send_json(400, {"error": "informe usuário e token do "
                                               "Kaggle"})
                return
            ok, message = kaggle_backend.test_token(username, token)
            if not ok:
                self._send_json(401, {"connected": False, "error": message})
                return
            local = kaggle_backend.read_local_config(ROOT)
            local["kaggle_username"] = username
            local["kaggle_token"] = token
            kaggle_backend.write_local_config(ROOT, local)
            # nunca devolve o token
            self._send_json(200, {"connected": True, "username": username,
                                  "message": "Kaggle conectado ✓ token "
                                             "guardado só no motor local"})
            return
        try:
            cfg = load_config()
        except Exception as e:
            self._send_json(500, {"error": f"erro ao ler models.json: {e}"})
            return
        req, error = validate_request(data, cfg)
        if error:
            self._send_json(400, {"error": error})
            return
        with JOBS_LOCK:
            busy = running_job()
        if busy:
            self._send_json(409, {
                "error": "já existe uma geração em andamento "
                         f"(job {busy['id']}); aguarde terminar"})
            return
        status = model_status(req["model"], cfg, detect_gpu())
        if not status["ready"]:
            self._send_json(409, {
                "error": f"{status['label']} ainda não está pronto nesta máquina",
                "missing": status["missing"],
            })
            return
        job = start_job(req, cfg)
        self._send_json(202, {"job_id": job["id"], "state": "running"})


def make_server(host=None, port=None):
    cfg = load_config()
    eng = cfg.get("engine", {})
    host = host or os.environ.get("VEXORA_ENGINE_HOST") or eng.get("host", "127.0.0.1")
    port = port if port is not None else int(
        os.environ.get("VEXORA_ENGINE_PORT") or eng.get("port", 8765))
    return ThreadingHTTPServer((host, port), Handler)


def main():
    server = make_server()
    host, port = server.server_address[:2]
    print(f"VEXORA AI STUDIO 5.0 — motor local em http://{host}:{port}")
    print("Status dos modelos: GET /status · Gerar: POST /generate")
    print("Deixe esta janela aberta e use o index.html. Ctrl+C para parar.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nMotor parado.")


if __name__ == "__main__":
    main()
