#!/usr/bin/env python3
"""Deploy do site VEXORA (Worker vexora-api + D1 vexora-db) na Cloudflare.

Token via cofre do Muse (surrogate), nunca impresso. Segredo de cifra
gerado uma vez e guardado só no D1 (app_secrets), reusado em redeploys.
Não toca no Worker/D1 do Pack Viral 3D. Sem plano pago.
"""
import json, secrets, sys, time, urllib.request, urllib.error, uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dynamic_credentials import add_surrogate_to_request, read_json_response
from adapt_index import adapted_html

API = "https://api.cloudflare.com/client/v4"
CLOUD = Path(__file__).resolve().parent
SCRIPT = "vexora-api"
DB_NAME = "vexora-db"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        raise RuntimeError("redirect refused")

OPENER = urllib.request.build_opener(NoRedirect())

def call(method, path, body=None, raw=None, content_type="application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(API + path, data=data, method=method)
    if data is not None:
        req.add_header("content-type", content_type)
    add_surrogate_to_request(req, "custom.cloudflare", allowed_hosts=["api.cloudflare.com"])
    try:
        with OPENER.open(req, timeout=60) as resp:
            return resp.status, read_json_response(resp)
    except urllib.error.HTTPError as e:
        try:
            payload = json.loads(e.read().decode())
        except Exception:
            payload = {}
        return e.code, payload

def must(status, payload, what):
    if not payload.get("success"):
        raise SystemExit(f"FAILED {what}: HTTP {status} {json.dumps(payload.get('errors') or payload)[:500]}")
    return payload.get("result")

def main():
    st, p = call("GET", "/user/tokens/verify")
    must(st, p, "token verify")
    print("token: active")
    st, p = call("GET", "/accounts")
    accounts = must(st, p, "list accounts")
    acct = accounts[0]["id"]
    print(f"account: {accounts[0].get('name')}")

    st, p = call("GET", f"/accounts/{acct}/d1/database")
    dbs = must(st, p, "list d1") or []
    db = next((d for d in dbs if d.get("name") == DB_NAME), None)
    if not db:
        st, p = call("POST", f"/accounts/{acct}/d1/database", {"name": DB_NAME})
        db = must(st, p, "create d1")
        print("d1: created")
    else:
        print("d1: reused")
    db_id = db["uuid"]
    print(f"d1 name: {DB_NAME} id: {db_id}")

    def d1(sql, params=None):
        body = {"sql": sql}
        if params:
            body["params"] = params
        st, p = call("POST", f"/accounts/{acct}/d1/database/{db_id}/query", body)
        return must(st, p, "d1 query")

    schema = (CLOUD / "schema.sql").read_text()
    for stmt in [s.strip() for s in schema.split(";") if s.strip()]:
        d1(stmt)
    print("schema: applied")
    # Promove a conexao Kaggle ja feita pelo dono a conexao compartilhada
    # do site (copia so o ciphertext; token nunca aparece).
    d1("INSERT OR IGNORE INTO shared_connection "
       "(id, username, token_ciphertext, token_iv, created_at) "
       "SELECT 1, username, token_ciphertext, token_iv, created_at "
       "FROM sessions ORDER BY created_at DESC LIMIT 1")
    rows = d1("SELECT username FROM shared_connection WHERE id = 1")
    shared = rows[0]["results"] if rows else []
    print("shared kaggle:", shared[0]["username"] if shared else "nenhuma sessao pra promover")

    rows = d1("SELECT value FROM app_secrets WHERE name = 'encryption_key'")
    vals = rows[0]["results"] if rows else []
    if vals:
        encryption_key = vals[0]["value"]
        print("encryption key: reused from D1")
    else:
        encryption_key = secrets.token_hex(32)
        d1("INSERT OR IGNORE INTO app_secrets (name, value, created_at) VALUES ('encryption_key', ?, ?)",
           [encryption_key, datetime.now(timezone.utc).isoformat()])
        rows = d1("SELECT value FROM app_secrets WHERE name = 'encryption_key'")
        encryption_key = rows[0]["results"][0]["value"]
        print("encryption key: created in D1")

    html = adapted_html()
    (CLOUD / "index.html").write_text(html, encoding="utf-8")
    worker = (CLOUD / "src/worker.js").read_text()
    assert "__VEXORA_HTML__" in worker
    bundle = worker.replace("__VEXORA_HTML__", json.dumps(html))
    metadata = {
        "main_module": "worker.js",
        "compatibility_date": "2025-01-01",
        "bindings": [
            {"type": "d1", "name": "DB", "database_id": db_id},
            {"type": "secret_text", "name": "ENCRYPTION_KEY", "text": encryption_key},
            {"type": "plain_text", "name": "SHARED_DAILY_LIMIT", "text": "20"},
        ],
    }
    boundary = "----vexora" + uuid.uuid4().hex
    parts = [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"metadata\"\r\nContent-Type: application/json\r\n\r\n{json.dumps(metadata)}\r\n",
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"worker.js\"; filename=\"worker.js\"\r\nContent-Type: application/javascript+module\r\n\r\n{bundle}\r\n",
        f"--{boundary}--\r\n",
    ]
    raw = "".join(parts).encode()
    st, p = call("PUT", f"/accounts/{acct}/workers/scripts/{SCRIPT}", raw=raw,
                 content_type=f"multipart/form-data; boundary={boundary}")
    must(st, p, "upload worker")
    print("worker: uploaded")

    st, p = call("GET", f"/accounts/{acct}/workers/subdomain")
    sub = (p.get("result") or {}).get("subdomain") if p.get("success") else None
    if not sub:
        raise SystemExit("subdomain workers.dev nao definido na conta")
    print(f"subdomain: {sub}")
    st, p = call("POST", f"/accounts/{acct}/workers/scripts/{SCRIPT}/subdomain",
                 {"enabled": True})
    must(st, p, "enable workers.dev")
    url = f"https://{SCRIPT}.{sub}.workers.dev"
    print(f"url: {url}")

    def req(method, path, body=None):
        r = urllib.request.Request(url + path, method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={**UA, "Accept": "application/json",
                     **({"content-type": "application/json"} if body is not None else {})})
        try:
            with urllib.request.urlopen(r, timeout=30) as resp:
                return resp.status, resp.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    ok = False
    for _ in range(12):
        code, body = req("GET", "/status")
        if code == 200 and "VEXORA" in body:
            ok = True
            break
        time.sleep(5)
    print(f"status: HTTP {code}, ok={ok}")
    if ok:
        stj = json.loads(body)
        print("models:", {k: v["ready"] for k, v in stj["models"].items()})
        print("kaggle connected (sem sessao):", stj["kaggle"]["connected"],
              "shared:", stj["kaggle"].get("shared"), "limits:", stj.get("limits"))
    code, body = req("GET", "/")
    print(f"site: HTTP {code}, vexora={'VEXORA' in body}, "
          f"mus-badge={'agentState' in body}, sem-localhost={'127.0.0.1' not in body}")
    code, body = req("POST", "/connect/kaggle",
                     {"username": "loudfelipefernande", "token": "KGAT_token-invalido-teste"})
    print(f"connect token invalido: HTTP {code} (expected 401), "
          f"token-nao-ecoado={'KGAT_token-invalido-teste' not in body}")
    code, body = req("POST", "/connector/connect", {"agent": "Mus"})
    print(f"presenca Mus: HTTP {code}, "
          f"conectado={json.loads(body).get('connected') if code == 200 else False}")
    code, body = req("GET", "/status")
    agent = json.loads(body).get("agent") if code == 200 else {}
    print(f"status agent: {agent}")
    # Sem sessao, gerar NAO pode recusar por falta de conexao. Modelo
    # invalido valida isso sem disparar geracao real (economiza a cota):
    # com a conexao compartilhada, a recusa e pelo modelo (409), nao 401.
    code, body = req("POST", "/generate",
                     {"model": "kling", "mode": "text", "prompt": "teste",
                      "format": "9:16", "duration": 5})
    print(f"generate sem sessao (modelo invalido): HTTP {code} (expected 409, nao 401)")
    print(json.dumps({"url": url, "subdomain": sub, "d1_name": DB_NAME, "d1_id": db_id}))

if __name__ == "__main__":
    main()
