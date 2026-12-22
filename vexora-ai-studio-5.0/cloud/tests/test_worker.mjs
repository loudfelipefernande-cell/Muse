// Testes locais do worker VEXORA (sem rede): rotas, seguranca, kernels.
import assert from "node:assert";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const cloud = join(dirname(fileURLToPath(import.meta.url)), "..");
const worker = readFileSync(join(cloud, "src/worker.js"), "utf8");
const schema = readFileSync(join(cloud, "schema.sql"), "utf8");

for (const route of ["/connect/kaggle", "/disconnect/kaggle", "/connector/connect",
                     "/status", "/models", "/generate", "/jobs/", "/outputs/"])
  assert(worker.includes(route), "rota ausente: " + route);
assert(worker.includes("AES-GCM"), "token precisa ser cifrado AES-GCM");
assert(worker.includes("HttpOnly"), "sessao precisa ser httpOnly");
assert(worker.includes("fileName"), "output do Kaggle usa fileName");
assert(worker.includes('ref.split("/").pop()'), "slug = ultimo segmento do ref");
assert(worker.includes("kernels/status?userName="), "status real do kernel");
assert(worker.includes("Lightricks/LTX-Video"), "kernel LTX oficial");
assert(worker.includes("Wan-AI/Wan2.2-TI2V-5B-Diffusers"), "kernel Wan oficial");
assert(worker.includes("enableGpu: true") && worker.includes("isPrivate: true"),
       "kernel privado com GPU");
assert(!worker.includes("console.log"), "sem log (token nao vaza)");
for (const table of ["sessions", "jobs", "presence", "app_secrets"])
  assert(schema.includes("CREATE TABLE IF NOT EXISTS " + table), "tabela " + table);
assert(schema.includes("token_ciphertext"), "so ciphertext no D1");
console.log("test_worker: OK");

// Conexao compartilhada + protecoes de cota
assert(worker.includes("shared_connection"), "conexao compartilhada do site");
assert(worker.includes("getCredential"), "credencial compartilhada");
assert(worker.includes("já tem vídeo gerando, tenta em alguns minutos"),
       "1 geracao por vez no site inteiro");
assert(worker.includes("MAX_SHARED_DURATION = 10"), "max 10s compartilhado");
assert(worker.includes("SHARED_DAILY_LIMIT"), "limite diario configuravel");
assert(worker.includes("DEFAULT_DAILY_LIMIT = 20"), "padrao 20/dia");
assert(schema.includes("CREATE TABLE IF NOT EXISTS shared_connection"),
       "tabela shared_connection");
console.log("test_worker shared: OK");
