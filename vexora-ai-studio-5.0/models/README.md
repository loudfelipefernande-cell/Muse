# Modelos de IA locais — onde instalar

Nenhum peso de modelo vem dentro deste ZIP (são gigabytes) e nenhum modelo é
simulado. Para cada modelo que você quiser usar de verdade:

1. Clone o repositório **oficial** na pasta indicada.
2. Instale as dependências seguindo o README oficial (no ambiente conda/venv
   do modelo).
3. Baixe os pesos oficiais para a pasta indicada.
4. Se usar pastas diferentes, ajuste os caminhos em `../models.json`
   (inclusive o `python` do ambiente de cada modelo).
5. Ligue o motor (`start-engine`) e toque em **VERIFICAR MOTOR** no studio:
   ele detecta GPU, repositório, pesos e pacotes e mostra o que falta.

Requisitos gerais: GPU NVIDIA com CUDA. Sem GPU, use o **LTX-Video via
Kaggle** (seção 0 abaixo, GPU grátis) ou o modo **Procedural local**.

---

## 0. LTX-Video via Kaggle — GPU grátis, sem instalar nada no PC ⭐

Não precisa clonar repo nem baixar pesos: o motor envia um **kernel privado**
(GPU Tesla T4 15GB + internet) para a **sua conta Kaggle**, que instala
`diffusers` e roda o LTX-Video 2B oficial
(https://huggingface.co/Lightricks/LTX-Video, texto→vídeo e imagem→vídeo,
fp16 + offload + VAE tiling), e o MP4 volta para `outputs/`.

1. Conta grátis em https://www.kaggle.com + telefone confirmado (exigência
   do Kaggle para GPU/internet em kernels).
2. Token em https://www.kaggle.com/settings → **API** → **Create New Token**.
3. Ligue o motor, abra `index.html`, cole usuário + token no campo
   **🔌 CONECTAR KAGGLE** e toque em **CONECTAR E TESTAR**.
   - O token é validado com uma leitura real e guardado **só** em
     `.vexora-local.json` na pasta do projeto (fora do ZIP, permissão 600).
     Nunca coloque token em código, ZIP ou print.
   - Alternativa: `KAGGLE_USERNAME` + `KAGGLE_API_TOKEN` no ambiente.
4. Limites reais: cota grátis de GPU **~30h/semana** por conta; cada vídeo
   demora **minutos** (a primeira vez instala/baixa pesos no kernel);
   duração limitada a ~10s; uma geração por vez. Se a cota acabar ou o
   kernel der erro, o studio mostra o erro real do Kaggle.
5. **Wan 2.2 no Kaggle** (`wan_kaggle`) também está ativo: kernel privado
   com a receita fp16 + model CPU offload + ftfy em 480x832, que cabe na
   T4 15GB (o comando oficial em 720p pede ≥24GB; aqui a resolução é
   reduzida). **HunyuanVideo não roda na GPU grátis** (15GB < 45GB
   mínimos) e fica só como modelo local para GPU ≥45GB.

---

## 1. Wan 2.2 TI2V-5B — texto→vídeo e imagem→vídeo, 720p, 24fps

- Repositório oficial: https://github.com/Wan-Video/Wan2.2 (Apache 2.0)
- Pesos oficiais: https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B
- VRAM: **≥ 24GB** (ex.: RTX 4090) com offload; os modelos A14B pedem ≥ 80GB
  e **não** são o alvo deste adaptador.
- Requer `torch>=2.4` (ver `requirements.txt` do repo oficial).

```bash
mkdir -p models/wan22 && cd models/wan22
git clone https://github.com/Wan-Video/Wan2.2.git
cd Wan2.2 && pip install -r requirements.txt && cd ..
pip install "huggingface_hub[cli]"
huggingface-cli download Wan-AI/Wan2.2-TI2V-5B --local-dir ./Wan2.2-TI2V-5B
```

Estrutura esperada (padrão do `models.json`):

```
models/wan22/Wan2.2/generate.py
models/wan22/Wan2.2-TI2V-5B/   (pesos)
```

Comando que o adaptador executa (o oficial, single GPU):

```bash
python generate.py --task ti2v-5B --size 704*1280 \
  --ckpt_dir models/wan22/Wan2.2-TI2V-5B --frame_num 121 \
  --prompt "..." [--image foto.png] --save_file saida.mp4 \
  --offload_model True --convert_model_dtype --t5_cpu
```

## 2. LTX-Video 2B — texto→vídeo e imagem→vídeo

- Repositório oficial: https://github.com/Lightricks/LTX-Video
- Pesos oficiais: https://huggingface.co/Lightricks/LTX-Video
- VRAM: ~**8GB no mínimo** com offload; **12–16GB recomendado**.
- (LTX-2 é outro modelo/repositório de 22B; este adaptador é do LTX-Video.)

```bash
mkdir -p models/ltx && cd models/ltx
git clone https://github.com/Lightricks/LTX-Video.git repo
cd repo && pip install -e ".[inference-script]" && cd ..
pip install "huggingface_hub[cli]"
huggingface-cli download Lightricks/LTX-Video --local-dir ./LTX-Video
```

Estrutura esperada:

```
models/ltx/LTX-Video/   (pesos; o adaptador usa diffusers
                         LTXPipeline / LTXImageToVideoPipeline,
                         local_files_only — nada baixa na geração)
```

## 3. HunyuanVideo — só texto→vídeo

- Repositório oficial: https://github.com/Tencent-Hunyuan/HunyuanVideo
- Pesos oficiais: https://huggingface.co/tencent/HunyuanVideo
- VRAM: **mínimo 45GB** (544×960, 129 frames) / **60GB** (720×1280);
  recomendado **80GB**. Linux + NVIDIA CUDA.
- Ambiente oficial: conda com Python 3.10.9, CUDA 12.6 (ou 11.8),
  `torch==2.7.1` — siga o README oficial à risca, incluindo flash-attention.
- O image-to-video do HunyuanVideo **não foi lançado** nesse repositório;
  por isso o studio recusa o modo imagem para este modelo.
- Licença: Tencent Hunyuan Community License (não é Apache/MIT; leia os
  termos no repositório oficial antes de usar comercialmente).
- Alternativa mais leve da mesma família: **HunyuanVideo-1.5** é um
  repositório separado (roda com ~14GB com offload), mas **não** é o modelo
  deste adaptador.

```bash
mkdir -p models/hunyuan && cd models/hunyuan
git clone https://github.com/Tencent-Hunyuan/HunyuanVideo.git
cd HunyuanVideo
conda create -n HunyuanVideo python==3.10.9 && conda activate HunyuanVideo
pip install torch==2.7.1 torchvision==0.22.1 torchaudio==2.7.1 \
  --index-url https://download.pytorch.org/whl/cu126
python -m pip install -r requirements.txt
# pesos conforme ckpts/README.md do repo oficial, em ./ckpts
```

Estrutura esperada:

```
models/hunyuan/HunyuanVideo/sample_video.py
models/hunyuan/HunyuanVideo/ckpts/   (pesos)
```

Comando que o adaptador executa (o oficial, single GPU):

```bash
python3 sample_video.py --video-size 720 1280 --video-length 129 \
  --infer-steps 50 --prompt "..." --flow-reverse --use-cpu-offload \
  --save-path ./results
```

Comprimento suportado: 65 ou 129 frames (~2,7s ou ~5,4s). A duração pedida
no studio é aproximada para o valor suportado mais próximo.
