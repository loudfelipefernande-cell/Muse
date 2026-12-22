# VEXORA AI STUDIO 5.0

Estúdio local de geração de vídeos: modo **Procedural** no navegador (sem GPU,
igual à 4.0), **LTX-Video de verdade na GPU grátis do seu Kaggle** (sem GPU
no PC) e modelos de **IA open-source rodando no seu PC** pelo motor local —
**Wan 2.2**, **LTX-Video** e **HunyuanVideo**. Sem API paga. Nenhuma geração
de IA é simulada: se o modelo não estiver pronto, o studio mostra exatamente
o que falta e bloqueia a geração.

## Como rodar

### Só o procedural (sem instalar nada)
Abra `index.html` no navegador. Texto→vídeo e imagem→vídeo procedurais,
6 estilos, duração 3–30s, formatos 9:16 / 16:9 / 1:1, histórico com
download — tudo local, funciona offline.

### IA de verdade SEM GPU no PC: LTX-Video no Kaggle (GPU grátis) ⭐
1. Crie uma conta grátis em https://www.kaggle.com e confirme o telefone
   (o Kaggle exige para liberar GPU + internet nos kernels).
2. Pegue seu token: https://www.kaggle.com/settings → **API** →
   **Create New Token** (começa com `KGAT_`).
3. Ligue o motor local (`start-engine.bat` ou `./start-engine.sh`), abra
   `index.html` e, no campo **🔌 CONECTAR KAGGLE**, cole usuário + token e
   toque em **CONECTAR E TESTAR**. O motor valida o token com uma leitura
   real e guarda ele **só no seu PC** (`.vexora-local.json`, fora do ZIP,
   permissão restrita; nunca aparece na página nem volta pelas rotas).
4. Escolha **☁ LTX-Video (Kaggle GPU grátis)** ou **☁ Wan 2.2 (Kaggle GPU grátis)**, escreva a cena (texto ou
   imagem) e gere. Roda num **kernel privado da sua conta** (Tesla T4 15GB),
   usando a cota grátis de GPU (~30h/semana). Demora alguns minutos; o
   progresso e o status reais do kernel aparecem na tela e o MP4 volta para
   `outputs/` e para o histórico.
5. Para desconectar: botão **DESCONECTAR** (apaga o token do motor local).
   Alternativa sem interface: variáveis de ambiente `KAGGLE_USERNAME` +
   `KAGGLE_API_TOKEN` antes de ligar o motor.

### IA de verdade no seu PC (Wan 2.2 / LTX-Video / HunyuanVideo)
1. Instale o(s) modelo(s) que sua GPU aguenta — passo a passo oficial em
   [`models/README.md`](models/README.md). Resumo de VRAM:
   - **LTX-Video 2B**: ~8GB mínimo, 12–16GB recomendado (texto e imagem)
   - **Wan 2.2 TI2V-5B**: ≥24GB (texto e imagem, 720p)
   - **HunyuanVideo**: ≥45GB, recomendado 80GB (só texto)
2. Se instalou em pastas diferentes do padrão, ajuste `models.json`
   (caminhos do repo/pesos e o `python` do ambiente de cada modelo).
3. Ligue o motor local e deixe a janela aberta:
   - Windows: `start-engine.bat`
   - Linux/Termux: `./start-engine.sh`
   - Manual: `python engine/vexora_engine.py` (só biblioteca padrão)
4. Abra `index.html`, escolha o modelo em **01 / MODELO DE GERAÇÃO** e toque
   em **VERIFICAR MOTOR**. O status é detectado de verdade (GPU via
   `nvidia-smi`, repositório, pesos e pacotes no disco).
5. Gere: o studio envia para o motor (`127.0.0.1:8765`), mostra progresso e
   log reais do modelo, e o MP4 final entra no histórico para baixar.
   Uma geração por vez. Os vídeos ficam em `outputs/`.

## Status honesto dos modelos

| Modelo | Adaptador | Roda sem instalar? | Precisa |
|---|---|---|---|
| Procedural local | ✅ no navegador | ✅ sim | nada |
| LTX-Video (Kaggle) | ✅ kernel privado GPU+internet na sua conta | ✅ após conectar | conta Kaggle grátis + token (cota ~30h/semana) |
| Wan 2.2 (Kaggle) | ✅ kernel privado GPU+internet (fp16+offload+ftfy, 480x832) | ✅ após conectar | conta Kaggle grátis + token (cota ~30h/semana) |
| Wan 2.2 TI2V-5B | ✅ chama o `generate.py` oficial | ❌ | GPU ≥24GB + repo + pesos |
| LTX-Video 2B | ✅ diffusers `LTXPipeline`/`LTXImageToVideoPipeline` | ❌ | GPU ≥8GB + pesos |
| Kling | ❌ modelo fechado/proprietário | ❌ | só conta/API oficial do Kling (paga); não roda local nem vem no ZIP |
| HunyuanVideo | ✅ chama o `sample_video.py` oficial | ❌ | não roda na GPU grátis (15GB); GPU ≥45GB + repo + pesos (só texto) |

Os pesos **não** vêm no ZIP (são gigabytes) e nada é baixado durante a
geração. Links oficiais:

- Wan 2.2: https://github.com/Wan-Video/Wan2.2 · pesos
  https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B
- LTX-Video: https://github.com/Lightricks/LTX-Video · pesos
  https://huggingface.co/Lightricks/LTX-Video
- HunyuanVideo: https://github.com/Tencent-Hunyuan/HunyuanVideo · pesos
  https://huggingface.co/tencent/HunyuanVideo

## Estrutura

```
index.html                  studio 5.0 (procedural + IA + conectar Kaggle)
vexora-connector.json       manifesto do conector (como um agente opera)
models.json                 configuração dos modelos (edite os caminhos)
engine/vexora_engine.py     motor local (stdlib) em 127.0.0.1:8765:
                            /connector, /status, /models, /connect/kaggle,
                            /disconnect/kaggle, /generate, /jobs/<id>,
                            /outputs/<arquivo>
engine/adapters/kaggle_backend.py  API do Kaggle: push/poll/download
engine/adapters/kaggle_ltx.py      LTX-Video no Kaggle (texto e imagem)
engine/adapters/kaggle_wan.py      Wan 2.2 no Kaggle (texto e imagem)
engine/adapters/wan22.py    adaptador Wan 2.2 (generate.py oficial)
engine/adapters/ltx_video.py adaptador LTX-Video (diffusers)
engine/adapters/hunyuan.py  adaptador HunyuanVideo (sample_video.py oficial)
models/README.md            instalação oficial de cada modelo + VRAM
outputs/                    MP4s gerados pela IA
tests/test_engine.py        testes (unittest, stdlib)
start-engine.sh / .bat      liga o motor
requirements-engine.txt     vazio de propósito: motor é só stdlib
```

## Conector VEXORA (para agentes, ex.: Mus)

O estúdio tem um **conector** para um agente se ligar e operar sozinho:
manifesto em [`vexora-connector.json`](vexora-connector.json) e rota viva
`GET http://127.0.0.1:8765/connector` (manifesto + status). Como o Mus se
conecta:

1. Ligue o motor (`start-engine.bat` / `./start-engine.sh`).
2. `GET /connector` — leia endpoints, modelos e status.
3. `GET /status` — confira `kaggle.connected` e `models.*.ready/missing`.
   Se o Kaggle não estiver conectado, o usuário conecta no campo
   **Conectar Kaggle** da interface (ou `POST /connect/kaggle`).
4. `POST /generate` com
   `{"model":"ltx_kaggle","mode":"text","prompt":"...","format":"9:16","duration":3}`
   → `202 {"job_id": "..."}` (ou `409` com `missing[]` se faltar algo).
5. Poll `GET /jobs/<job_id>` a cada ~10–20s até `state="done"`
   (Kaggle demora minutos) ou `"error"` (mostre o erro real).
6. Baixe `GET /outputs/<output>` e entregue o MP4.

## Testes

```bash
python -m unittest discover -s tests -v
```

Cobrem: detecção de modelo não instalado (lista o que falta), validação de
pedidos, comandos oficiais montados por cada adaptador, rotas `/status` e
`/generate` recusando sem simular geração quando falta modelo/GPU.

## Limites reais (sem fingir)

- Sem GPU NVIDIA e sem Kaggle conectado, nenhum modelo de IA roda — só o
  procedural. Com Kaggle conectado, o LTX-Video roda na GPU grátis dele.
- Kaggle: cota grátis de GPU ~30h/semana por conta; kernel privado; a
  primeira geração demora mais (instala diffusers e baixa os pesos no
  kernel). Duração no LTX/Kaggle é limitada a ~10s (257 frames).
- HunyuanVideo público é só texto→vídeo e gera ~2,7s ou ~5,4s por vídeo.
- Geração de IA pode levar minutos e usa muita VRAM; uma por vez.
- O estilo visual, nos modelos de IA, entra como palavra no prompt.
- Histórico do procedural é da sessão do navegador; MP4s de IA ficam em
  `outputs/` no disco.

## Site na nuvem (gera vídeo de verdade pelo celular) ⭐

**https://vexora-api.loudfelipefernande.workers.dev**

Mesmo estúdio, publicado com backend na Cloudflare (Worker `vexora-api` +
D1 `vexora-db`, plano grátis). No celular: abra o link, conecte seu Kaggle
(usuário + token de kaggle.com/settings → API → Create New Token), escolha
LTX-Video ou Wan 2.2 (Kaggle GPU grátis), escreva a cena e gere — o MP4
volta pra página pra baixar. O token é validado de verdade e guardado
**cifrado (AES-GCM)** no backend; nunca volta pra página. O selo
**MUS CONECTADO** aparece quando o Mus se conecta pelo conector
(`POST /connector/connect`). Código em `cloud/`; redeploy com
`python3 cloud/deploy_vexora.py` (token Cloudflare pelo cofre do Muse).
