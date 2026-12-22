"""Backend Kaggle da VEXORA — GPU grátis da conta do próprio usuário.

Roda um kernel PRIVADO (GPU + internet) na conta Kaggle do usuário via
API oficial (www.kaggle.com/api/v1/kernels/*), faz poll do status real,
baixa o MP4 do output e entrega no outputs/ do motor. Sem API paga:
usa a cota gratuita de GPU do Kaggle (~30h/semana, 2x Tesla T4 15GB).

Autenticação (nunca grave token em código/ZIP/log):
  1. variável de ambiente KAGGLE_API_TOKEN (+ KAGGLE_USERNAME), ou
  2. arquivo local .vexora-local.json na raiz do projeto (criado pelo
     botão "Conectar Kaggle" da interface, fora do ZIP, permissão 600), ou
  3. helper do conector Muse (só quando rodando dentro do Muse):
     ~/workspace/custom-connectors/custom.kaggle/bin/kaggle_api.py
     (a credencial fica no cofre do Muse; nenhum token passa por aqui).
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

API = "https://www.kaggle.com/api/v1"
LOCAL_CONFIG_NAME = ".vexora-local.json"
HELPER_DEFAULT = os.path.expanduser(
    "~/workspace/custom-connectors/custom.kaggle/bin/kaggle_api.py")


def local_config_path(root):
    return os.path.join(root, LOCAL_CONFIG_NAME)


def read_local_config(root):
    try:
        with open(local_config_path(root), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def write_local_config(root, data):
    path = local_config_path(root)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def credentials(root):
    """Retorna dict {username, token, helper, source} sem expor o token."""
    local = read_local_config(root)
    username = (os.environ.get("KAGGLE_USERNAME")
                or local.get("kaggle_username") or "")
    token = os.environ.get("KAGGLE_API_TOKEN") or local.get("kaggle_token") or ""
    helper = os.environ.get("VEXORA_KAGGLE_HELPER") or ""
    if helper and not os.path.isfile(helper):
        helper = ""
    if not helper and not token and os.path.isfile(HELPER_DEFAULT):
        helper = HELPER_DEFAULT
    source = None
    if token:
        source = "ambiente" if os.environ.get("KAGGLE_API_TOKEN") else "config local"
    elif helper:
        source = "conector Muse"
    return {"username": username.strip(), "token": token,
            "helper": helper, "source": source}


def connection_status(root):
    cred = credentials(root)
    connected = bool(cred["username"] and (cred["token"] or cred["helper"]))
    missing = []
    if not cred["username"]:
        missing.append("usuário do Kaggle não conectado (use o botão "
                       "Conectar Kaggle na interface)")
    if not (cred["token"] or cred["helper"]):
        missing.append("token do Kaggle não conectado: pegue em "
                       "kaggle.com/settings → API → Create New Token e cole "
                       "no campo Conectar Kaggle da interface")
    return {"connected": connected, "username": cred["username"] or None,
            "source": cred["source"], "missing": missing}


class KaggleError(Exception):
    pass


def _api_direct(cred, method, path, payload=None, timeout=60):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header("Authorization", "Bearer " + cred["token"])
    req.add_header("Accept", "application/json")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:500]
        return e.code, {"error": body}
    except Exception as e:
        raise KaggleError(f"falha de rede falando com o Kaggle: {e}")


def _api_helper(cred, method, path, payload=None, timeout=120):
    """Usa o helper do conector Muse (credencial no cofre, sem token aqui)."""
    cmd = [sys.executable, cred["helper"], method, "/api/v1" + path]
    tmp = None
    if payload is not None:
        tmp = os.path.join("/tmp", f"vexora-kaggle-{uuid.uuid4().hex}.json")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        cmd.append(tmp)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
    lines = (r.stdout or "").strip().splitlines()
    if not lines:
        raise KaggleError("helper do Kaggle não respondeu: "
                          + (r.stderr or "")[:300])
    try:
        code = int(lines[0].strip())
        data = json.loads("\n".join(lines[1:]) or "{}")
    except Exception:
        raise KaggleError("resposta inesperada do helper do Kaggle: "
                          + r.stdout[:300])
    return code, data


def api(cred, method, path, payload=None, timeout=60):
    if cred.get("token"):
        return _api_direct(cred, method, path, payload, timeout)
    if cred.get("helper"):
        return _api_helper(cred, method, path, payload,
                           timeout=max(timeout, 120))
    raise KaggleError("Kaggle não conectado (sem token nem conector)")


def test_token(username, token):
    """Valida de verdade com uma leitura real. Retorna (ok, mensagem)."""
    cred = {"username": username, "token": token, "helper": ""}
    try:
        code, data = _api_direct(
            cred, "GET",
            f"/kernels/list?user={urllib.parse.quote(username)}&pageSize=1")
    except KaggleError as e:
        return False, str(e)
    if code == 200:
        return True, "token válido"
    return False, (f"Kaggle recusou o token (HTTP {code}). Confira o usuário "
                   "e gere um token novo em kaggle.com/settings → API.")


def push_kernel(cred, slug_name, title, script):
    payload = {
        "slug": f"{cred['username']}/{slug_name}",
        "newTitle": title,
        "text": script,
        "language": "python",
        "kernelType": "script",
        "isPrivate": True,
        "enableGpu": True,
        "enableTpu": False,
        "enableInternet": True,
        "datasetDataSources": [],
        "kernelDataSources": [],
        "competitionDataSources": [],
        "modelDataSources": [],
        "categoryIds": [],
    }
    code, data = api(cred, "POST", "/kernels/push", payload, timeout=120)
    if code not in (200, 201) or (isinstance(data, dict) and data.get("error")):
        raise KaggleError(f"push do kernel recusado (HTTP {code}): "
                          f"{str(data)[:400]}")
    return data


def kernel_status(cred, slug_name):
    q = (f"/kernels/status?userName={urllib.parse.quote(cred['username'])}"
         f"&kernelSlug={urllib.parse.quote(slug_name)}")
    code, data = api(cred, "GET", q)
    if code != 200:
        raise KaggleError(f"status do kernel falhou (HTTP {code}): "
                          f"{str(data)[:300]}")
    return data


def kernel_output(cred, slug_name):
    q = (f"/kernels/output?userName={urllib.parse.quote(cred['username'])}"
         f"&kernelSlug={urllib.parse.quote(slug_name)}")
    code, data = api(cred, "GET", q, timeout=120)
    if code != 200:
        raise KaggleError(f"output do kernel falhou (HTTP {code}): "
                          f"{str(data)[:300]}")
    return data


def download_file(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "VexoraEngine/5.0"})
    with urllib.request.urlopen(req, timeout=300) as resp, \
            open(dest, "wb") as f:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)
    return os.path.getsize(dest)


def run_kernel_job(cred, slug_name, title, script, output_path,
                   timeout_s=3600, poll_s=20, log=print):
    """Push + poll real + download do MP4. Retorna segundos decorridos."""
    start = time.time()
    log("PROGRESS 3", flush=True)
    log(f"Enviando kernel privado {cred['username']}/{slug_name} "
        "para a GPU grátis do Kaggle...", flush=True)
    # O Kaggle deriva o slug do título; título = slug garante o endereço.
    result = push_kernel(cred, slug_name, slug_name, script)
    # O push devolve ref como URL ou "usuario/slug"; o slug real é o
    # ÚLTIMO segmento. Usar split("/",1)[1] gerava slug errado e o
    # status respondia 403 "Permission 'kernels.get' was denied"
    # (mesmo erro de slug inexistente).
    ref = str((result or {}).get("ref") or "").strip().rstrip("/")
    if ref:
        candidate = ref.rsplit("/", 1)[-1].strip()
        if candidate and candidate != cred["username"]:
            slug_name = candidate
    log(f"Kernel criado: {cred['username']}/{slug_name}", flush=True)
    log("Kernel enviado. Aguardando a GPU do Kaggle (pode levar minutos; "
        "usa a cota grátis ~30h/semana da sua conta)...", flush=True)
    log("PROGRESS 8", flush=True)
    last_status = ""
    while True:
        elapsed = int(time.time() - start)
        if elapsed > timeout_s:
            raise KaggleError(
                f"tempo limite de {timeout_s // 60} min esperando o Kaggle. "
                f"Veja o kernel em kaggle.com/code/{cred['username']}/{slug_name}")
        try:
            st = kernel_status(cred, slug_name)
        except KaggleError as e:
            log(f"(status temporariamente indisponível: {e})", flush=True)
            time.sleep(poll_s)
            continue
        status = str(st.get("status") or "").lower()
        if status != last_status:
            log(f"Kaggle: kernel {status or 'desconhecido'} "
                f"({elapsed}s decorridos)", flush=True)
            last_status = status
        if status in ("complete", "completed", "succeeded"):
            break
        if status in ("error", "failed", "cancelacknowledged", "cancelled"):
            msg = st.get("failureMessage") or ""
            log_tail = ""
            try:
                out = kernel_output(cred, slug_name)
                log_tail = str(out.get("log") or "")[-2500:]
            except Exception:
                pass
            raise KaggleError(
                f"kernel do Kaggle terminou com erro ({status}). {msg}\n"
                f"Log do kernel (final):\n{log_tail}")
        # progresso estimado pelo tempo (status real vai no log acima)
        est = min(90, 10 + int(80 * elapsed / max(600, timeout_s // 2)))
        log(f"PROGRESS {est}", flush=True)
        time.sleep(poll_s)
    log("PROGRESS 93", flush=True)
    log("Kernel concluído. Baixando o vídeo do output...", flush=True)
    out = kernel_output(cred, slug_name)
    files = out.get("files") or []
    # A API real usa "fileName" (não "name") e não traz totalBytes.
    def _fname(f):
        return str(f.get("fileName") or f.get("name") or "")
    mp4s = [f for f in files if _fname(f).lower().endswith(".mp4")
            and f.get("url")]
    if not mp4s:
        log_tail = str(out.get("log") or "")[-2500:]
        raise KaggleError("kernel concluiu sem MP4 no output. "
                          f"Arquivos: {[_fname(f) for f in files]}\n"
                          f"Log do kernel (final):\n{log_tail}")
    chosen = max(mp4s, key=lambda f: f.get("totalBytes") or 0)
    size = download_file(chosen["url"], output_path)
    if size <= 0:
        raise KaggleError("download do MP4 veio vazio")
    log("PROGRESS 100", flush=True)
    log(f"Vídeo baixado do Kaggle: {size} bytes em {int(time.time()-start)}s",
        flush=True)
    return int(time.time() - start)
