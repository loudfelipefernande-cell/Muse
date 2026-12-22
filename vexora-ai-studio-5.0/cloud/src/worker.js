// VEXORA AI STUDIO 5.0 — site + backend na nuvem (Cloudflare Worker + D1).
// Geração de IA de verdade na GPU grátis do Kaggle do dono do site,
// compartilhada com qualquer visitante (proteções de cota abaixo).
// Token Kaggle: validado, guardado CIFRADO (AES-GCM) no D1, nunca volta
// pra página, nunca em log. Sessão httpOnly, hash no D1. Nada simulado.
const HTML = __VEXORA_HTML__;
const KAGGLE = "https://www.kaggle.com/api/v1";
const MAX_SHARED_DURATION = 10;      // segundos, no modo compartilhado
const DEFAULT_DAILY_LIMIT = 20;      // gerações/dia no site inteiro
const JOB_TIMEOUT_MS = 45 * 60e3;    // job "running" além disso vira erro

const LTX_SIZES = { "9:16": [512, 768], "16:9": [768, 512], "1:1": [512, 512] };
const WAN_SIZES = { "9:16": [480, 832], "16:9": [832, 480], "1:1": [640, 640] };

function json(status, data, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8",
               "cache-control": "no-store", ...extraHeaders },
  });
}
function hex(buf) {
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, "0")).join("");
}
function unhex(s) {
  const out = new Uint8Array(s.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(s.substr(i * 2, 2), 16);
  return out;
}
async function sha256hex(text) {
  return hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)));
}
function randomHex(bytes) {
  const a = new Uint8Array(bytes); crypto.getRandomValues(a); return hex(a.buffer);
}
async function aesKey(env) {
  const raw = await crypto.subtle.digest("SHA-256",
    new TextEncoder().encode(env.ENCRYPTION_KEY || ""));
  return crypto.subtle.importKey("raw", raw, "AES-GCM", false, ["encrypt", "decrypt"]);
}
async function encryptToken(env, token) {
  const iv = new Uint8Array(12); crypto.getRandomValues(iv);
  const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv },
    await aesKey(env), new TextEncoder().encode(token));
  return { ciphertext: hex(ct), iv: hex(iv.buffer) };
}
async function decryptToken(env, ciphertext, iv) {
  const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: unhex(iv) },
    await aesKey(env), unhex(ciphertext));
  return new TextDecoder().decode(pt);
}
function sessionCookie(req) {
  const m = (req.headers.get("cookie") || "").match(/vexora_session=([a-f0-9]+)/);
  return m ? m[1] : null;
}
async function getSession(env, req) {
  const raw = sessionCookie(req);
  if (!raw) return null;
  const id = await sha256hex(raw);
  const row = await env.DB.prepare(
    "SELECT id, username, token_ciphertext, token_iv, expires_at FROM sessions WHERE id = ?")
    .bind(id).first();
  if (!row || row.expires_at < new Date().toISOString()) return null;
  return row;
}
async function getShared(env) {
  const row = await env.DB.prepare(
    "SELECT username, token_ciphertext, token_iv FROM shared_connection WHERE id = 1")
    .first().catch(() => null);
  return row || null;
}
// Credencial efetiva: a compartilhada do site manda; sessão própria é reserva.
async function getCredential(env, req) {
  const shared = await getShared(env);
  if (shared) return { ...shared, shared: true, session: await getSession(env, req) };
  const session = await getSession(env, req);
  return session ? { ...session, shared: false, session } : null;
}
function dailyLimit(env) {
  const n = parseInt(env.SHARED_DAILY_LIMIT);
  return Number.isFinite(n) && n > 0 ? n : DEFAULT_DAILY_LIMIT;
}
function dayStartManausISO() {
  // America/Manaus = UTC-4: o dia vira às 04:00 UTC.
  const now = new Date();
  const start = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(),
                                  now.getUTCDate(), 4, 0, 0));
  if (start > now) start.setUTCDate(start.getUTCDate() - 1);
  return start.toISOString();
}
async function jobsToday(env) {
  const row = await env.DB.prepare(
    "SELECT COUNT(*) AS n FROM jobs WHERE created_at >= ?")
    .bind(dayStartManausISO()).first();
  return row ? row.n : 0;
}
async function kaggle(env, session, method, path, payload) {
  const token = await decryptToken(env, session.token_ciphertext, session.token_iv);
  const r = await fetch(KAGGLE + path, {
    method,
    headers: { "authorization": "Bearer " + token, "accept": "application/json",
               ...(payload ? { "content-type": "application/json" } : {}) },
    body: payload ? JSON.stringify(payload) : undefined,
  });
  const text = await r.text();
  let data; try { data = JSON.parse(text || "{}"); } catch { data = { error: text.slice(0, 400) }; }
  return { status: r.status, data };
}
async function presence(env) {
  const row = await env.DB.prepare(
    "SELECT agent, since FROM presence WHERE id = 1").first();
  return row ? { connected: true, agent: row.agent, since: row.since }
             : { connected: false, agent: null, since: null };
}
function models(cred) {
  const session = cred;
  const connected = !!cred;
  const kaggleMissing = connected ? [] :
    ["Kaggle do site ainda não conectado pelo dono"];
  const mk = (label, ready, missing, modes, extra = {}) =>
    ({ label, ready, missing, modes, ...extra });
  return {
    ltx_kaggle: mk("LTX-Video 2B (Kaggle GPU grátis)", connected, kaggleMissing,
      ["text", "image"], { backend: "kaggle", kaggle_username: session?.username || null,
        detail: "roda na GPU grátis do Kaggle (Tesla T4 15GB, cota ~30h/semana); demora minutos" }),
    wan_kaggle: mk("Wan 2.2 TI2V-5B (Kaggle GPU grátis)", connected, kaggleMissing,
      ["text", "image"], { backend: "kaggle", kaggle_username: session?.username || null,
        detail: "fp16 + CPU offload na T4 15GB, 480x832; demora minutos" }),
    wan22: mk("Wan 2.2 TI2V-5B (local)", false,
      ["modelo local exige GPU >= 24GB + pesos no seu PC (use o Wan Kaggle aqui no site)"],
      ["text", "image"]),
    ltx: mk("LTX-Video 2B (local)", false,
      ["modelo local exige GPU >= 8GB + pesos no seu PC (use o LTX Kaggle aqui no site)"],
      ["text", "image"]),
    hunyuan: mk("HunyuanVideo", false,
      ["não roda na GPU grátis do Kaggle (15GB): precisa de GPU >= 45GB de VRAM"],
      ["text"]),
    kling: mk("Kling (modelo fechado)", false,
      ["modelo fechado — só via conta/API oficial do Kling (paga); não roda aqui nem vem no ZIP"],
      ["text", "image"], { backend: "closed" }),
  };
}
async function fullStatus(env, req) {
  const cred = await getCredential(env, req);
  const limit = dailyLimit(env);
  const used = await jobsToday(env);
  const busy = await env.DB.prepare(
    "SELECT COUNT(*) AS n FROM jobs WHERE state = 'running'").first();
  return {
    engine: "VEXORA AI STUDIO 5.0 (nuvem)",
    gpu: { present: false, name: null, vram_gb: null,
           detail: "GPU é a do Kaggle do site (Tesla T4 15GB)" },
    kaggle: { connected: !!cred, username: cred?.username || null,
              shared: !!cred?.shared,
              source: cred ? (cred.shared ? "dono do site (compartilhado)"
                                           : "site VEXORA") : null,
              missing: cred ? [] : ["Kaggle do site ainda não conectado pelo dono"] },
    limits: { daily_limit: limit, used_today: used,
              remaining_today: Math.max(0, limit - used),
              max_duration_s: MAX_SHARED_DURATION,
              one_at_a_time: true, busy: !!(busy && busy.n) },
    agent: await presence(env),
    models: models(cred),
  };
}

function ltxKernelScript(p) {
  const [width, height] = LTX_SIZES[p.format] || LTX_SIZES["9:16"];
  let frames = Math.max(25, Math.min(257, p.duration * 24 + 1));
  frames = Math.floor((frames - 1) / 8) * 8 + 1;
  const params = { prompt: p.prompt || "a cinematic scene", mode: p.mode,
                   width, height, frames, image_b64: p.image_b64 || "" };
  return `
import json, subprocess, sys
P = json.loads(${JSON.stringify(JSON.stringify(params))})
print("VEXORA LTX-Video no Kaggle: instalando diffusers...", flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q",
                "diffusers>=0.32", "transformers", "accelerate",
                "sentencepiece", "protobuf", "imageio[ffmpeg]"], check=True)
import torch
print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "SEM GPU", flush=True)
assert torch.cuda.is_available(), "kernel sem GPU (ative GPU no Kaggle)"
from diffusers import LTXImageToVideoPipeline, LTXPipeline
from diffusers.utils import export_to_video, load_image
print("Baixando pesos Lightricks/LTX-Video (fp16+offload)...", flush=True)
cls = LTXImageToVideoPipeline if P["mode"] == "image" else LTXPipeline
pipe = cls.from_pretrained("Lightricks/LTX-Video", torch_dtype=torch.float16)
pipe.enable_model_cpu_offload()
try:
    pipe.vae.enable_tiling()
except Exception:
    pass
common = dict(prompt=P["prompt"],
    negative_prompt="worst quality, inconsistent motion, blurry, jittery, distorted",
    width=P["width"], height=P["height"], num_frames=P["frames"],
    num_inference_steps=30, guidance_scale=3.0)
print("Gerando", P["frames"], "frames", P["width"], "x", P["height"], flush=True)
if P["mode"] == "image":
    import base64
    with open("/kaggle/working/vexora-input.png", "wb") as f:
        f.write(base64.b64decode(P["image_b64"]))
    result = pipe(image=load_image("/kaggle/working/vexora-input.png"), **common)
else:
    result = pipe(**common)
export_to_video(result.frames[0], "/kaggle/working/vexora-output.mp4", fps=24)
print("VEXORA_OK video salvo", flush=True)
`;
}
function wanKernelScript(p) {
  const [width, height] = WAN_SIZES[p.format] || WAN_SIZES["9:16"];
  const frames = Math.max(25, Math.min(81, p.duration * 16 + 1));
  const params = { prompt: p.prompt || "a cinematic scene", mode: p.mode,
                   width, height, frames, image_b64: p.image_b64 || "" };
  return `
import json, subprocess, sys
P = json.loads(${JSON.stringify(JSON.stringify(params))})
print("VEXORA Wan2.2 no Kaggle: instalando diffusers...", flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q",
                "diffusers>=0.35", "transformers", "accelerate", "ftfy",
                "imageio[ffmpeg]"], check=True)
import torch
print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "SEM GPU", flush=True)
assert torch.cuda.is_available(), "kernel sem GPU"
from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanPipeline
from diffusers.utils import export_to_video, load_image
print("Baixando Wan-AI/Wan2.2-TI2V-5B-Diffusers...", flush=True)
vae = AutoencoderKLWan.from_pretrained("Wan-AI/Wan2.2-TI2V-5B-Diffusers",
    subfolder="vae", torch_dtype=torch.float16)
cls = WanImageToVideoPipeline if P["mode"] == "image" else WanPipeline
pipe = cls.from_pretrained("Wan-AI/Wan2.2-TI2V-5B-Diffusers", vae=vae,
                           torch_dtype=torch.float16)
pipe.enable_model_cpu_offload()
common = dict(prompt=P["prompt"], height=P["height"], width=P["width"],
              num_frames=P["frames"], num_inference_steps=30, guidance_scale=5.0)
if P["mode"] == "image":
    import base64
    with open("/kaggle/working/vexora-input.png", "wb") as f:
        f.write(base64.b64decode(P["image_b64"]))
    result = pipe(image=load_image("/kaggle/working/vexora-input.png"), **common)
else:
    result = pipe(**common)
export_to_video(result.frames[0], "/kaggle/working/vexora-output.mp4", fps=16)
print("VEXORA_OK video salvo", flush=True)
`;
}

// Consulta o kernel e atualiza o job no D1. Retorna a visão pública do job.
async function refreshJob(env, cred, job) {
  const view = (state, progress, error, output, log_tail) =>
    ({ id: job.id, model: job.model, state, progress, error, output, log_tail });
  if (job.state === "done")
    return view("done", 100, null, job.id + "/" + job.output_file,
                ["Kernel concluído no Kaggle. Vídeo pronto."]);
  if (job.state === "error")
    return view("error", 0, job.error || "erro na geração", null, []);
  const elapsed = Math.floor((Date.now() - Date.parse(job.created_at)) / 1000);
  if (Date.now() - Date.parse(job.created_at) > JOB_TIMEOUT_MS) {
    const err = "geração demorou demais e foi encerrada (timeout de 45 min)";
    await env.DB.prepare("UPDATE jobs SET state = 'error', error = ? WHERE id = ?")
      .bind(err, job.id).run();
    return view("error", 0, err, null, []);
  }
  if (!cred)
    return view("running", 10, null, null, ["(sem credencial pra consultar o Kaggle)"]);
  const q = "/kernels/status?userName=" + encodeURIComponent(job.username) +
            "&kernelSlug=" + encodeURIComponent(job.slug);
  const st = await kaggle(env, cred, "GET", q);
  if (st.status !== 200)
    return view("running", 10, null, null,
                ["(status temporariamente indisponível: HTTP " + st.status + ")"]);
  const status = String(st.data.status || "").toLowerCase();
  if (["complete", "completed", "succeeded"].includes(status)) {
    const oq = "/kernels/output?userName=" + encodeURIComponent(job.username) +
               "&kernelSlug=" + encodeURIComponent(job.slug);
    const out = await kaggle(env, cred, "GET", oq);
    const files = out.data.files || [];
    const fname = f => String(f.fileName || f.name || "");
    const mp4 = files.find(f => fname(f).toLowerCase().endsWith(".mp4") && f.url);
    if (!mp4) {
      const err = "kernel concluiu sem MP4 no output. Arquivos: " +
        files.map(fname).join(", ") + " Log: " + String(out.data.log || "").slice(-1500);
      await env.DB.prepare("UPDATE jobs SET state = 'error', error = ? WHERE id = ?")
        .bind(err, job.id).run();
      return view("error", 0, err, null, []);
    }
    await env.DB.prepare("UPDATE jobs SET state = 'done', output_file = ? WHERE id = ?")
      .bind(fname(mp4), job.id).run();
    return view("done", 100, null, job.id + "/" + fname(mp4),
                ["Kernel concluído no Kaggle. Vídeo pronto."]);
  }
  if (["error", "failed", "cancelacknowledged", "cancelled"].includes(status)) {
    let logTail = "";
    try {
      const oq = "/kernels/output?userName=" + encodeURIComponent(job.username) +
                 "&kernelSlug=" + encodeURIComponent(job.slug);
      const out = await kaggle(env, cred, "GET", oq);
      logTail = String(out.data.log || "").slice(-2000);
    } catch {}
    const err = "kernel do Kaggle terminou com erro (" + status + "). " +
      (st.data.failureMessage || "") + " Log final: " + logTail;
    await env.DB.prepare("UPDATE jobs SET state = 'error', error = ? WHERE id = ?")
      .bind(err, job.id).run();
    return view("error", 0, err, null, []);
  }
  const progress = Math.min(90, 10 + Math.floor(80 * elapsed / 900));
  return view("running", progress, null, null,
              ["Kaggle: kernel " + (status || "rodando") + " (" + elapsed + "s)"]);
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const path = url.pathname;
    try {
      if (req.method === "GET" && path === "/") {
        return new Response(HTML, { headers: {
          "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
      }
      if (req.method === "GET" && (path === "/status" || path === "/connector")) {
        const st = await fullStatus(env, req);
        if (path === "/status") return json(200, st);
        return json(200, {
          name: "VEXORA AI STUDIO Connector", version: "5.0",
          base_url: url.origin,
          description: "Conector do site VEXORA: presença via POST /connector/connect, status em /status, geração em POST /generate (Kaggle compartilhado do dono do site; 1 por vez, limite diário, máx. 10s), job em /jobs/<id>, MP4 em /outputs/<job>/<arquivo>.",
          endpoints: [
            { method: "POST", path: "/connector/connect", body: { agent: "Mus" } },
            { method: "GET", path: "/status" }, { method: "GET", path: "/models" },
            { method: "POST", path: "/connect/kaggle", body: { username: "seu_usuario", token: "KGAT_..." } },
            { method: "POST", path: "/disconnect/kaggle" },
            { method: "POST", path: "/generate", body: { model: "ltx_kaggle|wan_kaggle", mode: "text|image", prompt: "...", format: "9:16|16:9|1:1", duration: "3-10 (compartilhado)" } },
            { method: "GET", path: "/jobs/<id>" },
            { method: "GET", path: "/outputs/<job>/<arquivo>" },
          ],
          models: Object.keys(models(null)),
          status: st,
        });
      }
      if (req.method === "GET" && path === "/models") {
        return json(200, { models: models(await getCredential(env, req)) });
      }
      if (req.method === "POST" && path === "/connector/connect") {
        const data = await req.json().catch(() => ({}));
        const agent = String(data.agent || "agente").slice(0, 40);
        const since = new Date().toISOString();
        await env.DB.prepare(
          "INSERT INTO presence (id, agent, since) VALUES (1, ?, ?) " +
          "ON CONFLICT(id) DO UPDATE SET agent = excluded.agent, since = excluded.since")
          .bind(agent, since).run();
        return json(200, { connected: true, agent,
          message: agent + " conectado à VEXORA ✓", status: await fullStatus(env, req) });
      }
      if (req.method === "POST" && path === "/connect/kaggle") {
        const data = await req.json().catch(() => ({}));
        const username = String(data.username || "").trim();
        const token = String(data.token || "").trim();
        if (!username || !token)
          return json(400, { error: "informe usuário e token do Kaggle" });
        const r = await fetch(
          KAGGLE + "/kernels/list?user=" + encodeURIComponent(username) + "&pageSize=1",
          { headers: { "authorization": "Bearer " + token, "accept": "application/json" } });
        if (r.status !== 200)
          return json(401, { connected: false,
            error: "Kaggle recusou o token (HTTP " + r.status + "). Confira o usuário e gere um token novo em kaggle.com/settings → API." });
        const enc = await encryptToken(env, token);
        const rawSession = randomHex(32);
        const id = await sha256hex(rawSession);
        const now = new Date();
        const expires = new Date(now.getTime() + 30 * 86400e3).toISOString();
        await env.DB.prepare(
          "INSERT INTO sessions (id, username, token_ciphertext, token_iv, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)")
          .bind(id, username, enc.ciphertext, enc.iv, now.toISOString(), expires).run();
        // Vira a conexão compartilhada do site se ainda não houver uma,
        // ou se for o próprio dono renovando o token. Visitante não troca.
        const shared = await getShared(env);
        let becameShared = false;
        if (!shared || shared.username === username) {
          await env.DB.prepare(
            "INSERT INTO shared_connection (id, username, token_ciphertext, token_iv, created_at) VALUES (1, ?, ?, ?, ?) " +
            "ON CONFLICT(id) DO UPDATE SET username = excluded.username, " +
            "token_ciphertext = excluded.token_ciphertext, token_iv = excluded.token_iv")
            .bind(username, enc.ciphertext, enc.iv, now.toISOString()).run();
          becameShared = true;
        }
        return json(200, { connected: true, username, shared: becameShared,
          message: "Kaggle conectado ✓ token guardado cifrado no backend, nunca volta pra página" +
            (becameShared ? " — agora é a conexão do site pra todo mundo" : "") },
          { "set-cookie": "vexora_session=" + rawSession +
            "; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=2592000" });
      }
      if (req.method === "POST" && path === "/disconnect/kaggle") {
        const session = await getSession(env, req);
        if (session)
          await env.DB.prepare("DELETE FROM sessions WHERE id = ?").bind(session.id).run();
        return json(200, { connected: false, message: "sessão desconectada (a conexão compartilhada do site continua)" },
          { "set-cookie": "vexora_session=; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=0" });
      }
      if (req.method === "POST" && path === "/generate") {
        const cred = await getCredential(env, req);
        if (!cred)
          return json(401, { error: "Kaggle do site ainda não conectado pelo dono",
                             missing: models(null).ltx_kaggle.missing });
        const session = cred;
        const data = await req.json().catch(() => ({}));
        const model = data.model;
        if (!["ltx_kaggle", "wan_kaggle"].includes(model))
          return json(409, { error: "modelo não gera no site: " + model,
            missing: (models(cred)[model] || {}).missing || ["use ltx_kaggle ou wan_kaggle"] });
        // Proteções da cota compartilhada: limite diário global.
        const limit = dailyLimit(env);
        if (await jobsToday(env) >= limit)
          return json(429, { error: "limite de hoje atingido (" + limit +
            " vídeos/dia no site). Tenta amanhã — a VEXORA AI continua liberada." });
        const mode = data.mode === "image" ? "image" : "text";
        const prompt = String(data.prompt || "").slice(0, 500);
        const format = ["9:16", "16:9", "1:1"].includes(data.format) ? data.format : "9:16";
        const maxDuration = cred.shared ? MAX_SHARED_DURATION : 30;
        const duration = Math.max(3, Math.min(maxDuration, parseInt(data.duration) || 5));
        let image_b64 = "";
        if (mode === "image") {
          const m = String(data.image || "").match(/^data:image\/[a-z]+;base64,(.+)$/);
          if (!m) return json(400, { error: "modo imagem precisa de uma imagem" });
          image_b64 = m[1];
          if (image_b64.length > 6_000_000)
            return json(400, { error: "imagem grande demais (reduza para menos de ~4 MB)" });
        }
        // 1 geração por vez no site inteiro (atualiza jobs parados antes).
        const running = await env.DB.prepare(
          "SELECT * FROM jobs WHERE state = 'running' ORDER BY created_at LIMIT 5")
          .all();
        for (const old of running.results || []) {
          const view = await refreshJob(env, cred, old);
          if (view.state === "running")
            return json(409, { error: "já tem vídeo gerando, tenta em alguns minutos",
                               job_id: old.id });
        }
        const slugName = "vexora-" + (model === "wan_kaggle" ? "wan-" : "ltx-") +
                         randomHex(4);
        const script = model === "wan_kaggle"
          ? wanKernelScript({ prompt, mode, format, duration, image_b64 })
          : ltxKernelScript({ prompt, mode, format, duration, image_b64 });
        const push = await kaggle(env, session, "POST", "/kernels/push", {
          slug: session.username + "/" + slugName, newTitle: slugName,
          text: script, language: "python", kernelType: "script",
          isPrivate: true, enableGpu: true, enableTpu: false,
          enableInternet: true, datasetDataSources: [], kernelDataSources: [],
          competitionDataSources: [], modelDataSources: [], categoryIds: [],
        });
        if (![200, 201].includes(push.status) || push.data.error)
          return json(502, { error: "push do kernel recusado pelo Kaggle (HTTP " +
            push.status + "): " + JSON.stringify(push.data).slice(0, 300) });
        // Slug real = último segmento do ref (URL ou usuario/slug).
        const ref = String(push.data.ref || "").trim().replace(/\/$/, "");
        const candidate = ref.split("/").pop();
        const slug = candidate && candidate !== session.username ? candidate : slugName;
        const jobId = randomHex(8);
        await env.DB.prepare(
          "INSERT INTO jobs (id, session_id, username, model, slug, state, created_at) VALUES (?, ?, ?, ?, ?, 'running', ?)")
          .bind(jobId, cred.session?.id || "shared", session.username, model, slug,
                new Date().toISOString()).run();
        return json(202, { job_id: jobId, state: "running", duration,
                           shared: !!cred.shared });
      }
      const jobMatch = path.match(/^\/jobs\/([a-f0-9]+)$/);
      if (req.method === "GET" && jobMatch) {
        const job = await env.DB.prepare("SELECT * FROM jobs WHERE id = ?")
          .bind(jobMatch[1]).first();
        if (!job) return json(404, { error: "job não encontrado" });
        return json(200, await refreshJob(env, await getCredential(env, req), job));
      }
      const outMatch = path.match(/^\/outputs\/([a-f0-9]+)\/([\w.\-]+)$/);
      if (req.method === "GET" && outMatch) {
        const cred = await getCredential(env, req);
        if (!cred) return json(401, { error: "Kaggle do site não conectado" });
        const job = await env.DB.prepare("SELECT * FROM jobs WHERE id = ?")
          .bind(outMatch[1]).first();
        if (!job || job.state !== "done" || job.output_file !== outMatch[2])
          return json(404, { error: "arquivo não encontrado" });
        const oq = "/kernels/output?userName=" + encodeURIComponent(job.username) +
                   "&kernelSlug=" + encodeURIComponent(job.slug);
        const out = await kaggle(env, cred, "GET", oq);
        const fname = f => String(f.fileName || f.name || "");
        const file = (out.data.files || []).find(f => fname(f) === job.output_file && f.url);
        if (!file) return json(404, { error: "arquivo não está mais no output do Kaggle" });
        const upstream = await fetch(file.url);
        if (!upstream.ok) return json(502, { error: "download do Kaggle falhou (HTTP " + upstream.status + ")" });
        return new Response(upstream.body, { headers: {
          "content-type": "video/mp4",
          "content-disposition": 'attachment; filename="' + job.output_file + '"',
          "cache-control": "private, no-store" } });
      }
      return json(404, { error: "rota não encontrada" });
    } catch (e) {
      return json(500, { error: "erro no backend VEXORA: " + (e.message || e) });
    }
  },
};
