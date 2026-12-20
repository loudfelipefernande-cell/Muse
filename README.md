# Muse

Muse é um gerador local de vídeos a partir de fotos, disponível em uma interface web simples. O motor principal é Wan I2V: um modelo generativo que cria novos frames, não apenas um zoom na imagem.

O modelo roda localmente, sem API paga. É um modelo de 14 bilhões de parâmetros; precisa de uma GPU NVIDIA compatível, espaço em disco e baixa os pesos (dezenas de GB) na primeira geração. A interface de zoom está disponível como opção, mas não usa IA.

## Executar

### Docker

O Docker inicia a interface e a API; não inclui os pesos do Wan nem configura CUDA. Para gerar com Wan, use o modo Python abaixo em um ambiente com GPU, ou conecte o app a um ComfyUI já executado.

```bash
docker compose up --build
```

Abra `http://localhost:8000`.

### Criar um curta animado com história e vozes

Este comando usa Edge TTS para as falas em português, então precisa de internet no momento da geração:

```bash
pip install -r requirements.txt
python -m muse_video
```

O MP4 sai em `outputs/muse-demo.mp4`. O primeiro curta é original: Leo sobe pela escada, recupera a bola e a chave, a vovó abre o baú de sorvetes, e o final apresenta o site do Muse. Cenário, personagens, boca dos falantes, legendas e movimentos são renderizados a 24 fps. Uma trilha instrumental original é criada automaticamente.

Para validar a animação sem acesso à rede (sem narração; o arquivo fica com trilha e legendas), use:

```bash
python -m muse_video --offline-preview
```

Uma faixa comercial como “Numbers” não é distribuída nem incorporada. Para usar música licenciada, passe o arquivo:

```bash
python -m muse_video --music /caminho/para/faixa-licenciada.mp3
```

`--offline-preview` cria o vídeo de teste sem voz porque o Edge TTS exige conexão com a internet; o modo normal não substitui a voz por um áudio falso e interrompe com erro claro se o serviço estiver indisponível.

### Python

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Instale primeiro uma versão do PyTorch com CUDA compatível com sua placa, usando o seletor oficial em `https://pytorch.org/get-started/locally/`. Depois instale as dependências do modelo:

```bash
pip install -r requirements-ai.txt
uvicorn app:app --host 0.0.0.0 --port 8000
```

Na primeira geração, o Hugging Face baixa automaticamente o modelo Wan I2V 14B. É uma transferência grande e a inferência pode demorar. Sem GPU CUDA, o app informa o requisito em vez de fingir que gerou vídeo por IA. Para uma GPU com pouca VRAM, configure um servidor ComfyUI com um workflow de vídeo e use a integração ComfyUI.

## Recursos

- JPG, PNG e WebP.
- Shorts 9:16, paisagem 16:9 e quadrado 1:1.
- Geração image-to-video real com Wan 2.1 I2V.
- Zoom de câmera local como opção sem IA.
- LivePortrait com vídeo de referência.
- ComfyUI por API local com workflow JSON.
- Download direto do MP4.

## LivePortrait

Configure o script de inferência:

```bash
export LIVEPORTRAIT_SCRIPT=/opt/LivePortrait/inference.py
export LIVEPORTRAIT_PYTHON=/opt/LivePortrait/.venv/bin/python
export LIVEPORTRAIT_ARGS="--relative"
uvicorn app:app --host 0.0.0.0 --port 8000
```

Ao escolher LivePortrait, envie um vídeo de referência. Os pesos e dependências do LivePortrait devem ser instalados separadamente em `https://github.com/KwaiVGI/LivePortrait`.

## ComfyUI

```bash
export COMFYUI_API_URL=http://127.0.0.1:8188
export COMFYUI_WORKFLOW=/caminho/workflow-api.json
```

No workflow exportado pela API do ComfyUI, substitua os valores desejados por:

- `__IMAGE__` para o nome do arquivo enviado.
- `__PROMPT__` para o texto digitado.

## Coleção de referências

Muse também reúne projetos públicos para shorts, animação e geração de vídeo:

- [Wan2.1](https://github.com/Wan-Video/Wan2.1) - geração de vídeo local a partir de texto ou imagem.
- [LTX-Video](https://github.com/Lightricks/LTX-Video) - geração rápida local de vídeo.
- [CogVideo](https://github.com/zai-org/CogVideo) - CogVideoX para texto e imagem para vídeo.
- [HunyuanVideo-I2V](https://github.com/Tencent-Hunyuan/HunyuanVideo-I2V) - modelo Tencent image-to-video.
- [LivePortrait](https://github.com/KwaiVGI/LivePortrait) - animação de retratos.
- [Stable Video Diffusion](https://github.com/Stability-AI/generative-models) - image-to-video open source.
- [ComfyUI](https://github.com/Comfy-Org/ComfyUI) - interface visual local de fluxos generativos.
- [AnimateDiff](https://github.com/guoyww/AnimateDiff) - animação de imagens por difusão.


## Projetos selecionados

- [explainer-video](https://github.com/doorlessai/explainer-video) - recria estilos visuais de canais virais 3D e animação em Three.js e Canvas.
- [viral-short-videos-ai](https://github.com/felipeinoue0/viral-short-videos-ai) - estúdio para shorts 2D, 2.5D e 3D voltados a YouTube e TikTok.
- [muse-animated-shorts](https://github.com/rezabz/muse-animated-shorts) - cartoons 2D em cenários pintados 3D, com Remotion e Three.js.
- [claude-animation-viral-short-clips](https://github.com/Dibakar49/claude-animation-viral-short-clips) - shorts 3D, motion graphics 2D e storytelling viral.
- [claude-3d-shorts](https://github.com/khoa9894/claude-3d-shorts) - criação de shorts animados em 3D por prompt.
- [claude-shorts-skills](https://github.com/fahniazz/claude-shorts-skills) - toolkit de animação 3D, Minecraft, legendas e Remotion.
- [niulai-video-generator](https://github.com/liyupi/niulai-video-generator) - gerador procedural 3D de histórias animadas com TTS.
- [video-short-animation](https://github.com/DuongVuIT/video-short-animation) - studio code-first de cartoons 2D em mundos 3D.

## Geradores de vídeo com IA

- [openshorts](https://github.com/mutonby/openshorts) - transforma vídeos longos em shorts verticais com detecção de momentos, rastreamento facial, legendas e dublagem.
- [AI-Youtube-Shorts-Generator](https://github.com/Anil-matcha/AI-Youtube-Shorts-Generator) - alternativa open-source ao Opus Clip para converter vídeos longos em shorts virais 9:16.
- [app.yumcut.com](https://github.com/IgorShadurin/app.yumcut.com) - gera vídeos verticais prontos para TikTok, Reels e Shorts a partir de prompts.
- [ai-clipping-generator](https://github.com/SamurAIGPT/ai-clipping-generator) - extrai clipes virais automaticamente de vídeos do YouTube e converte para formatos verticais.
- [purffle-shorts](https://github.com/Chamanrajragu/purffle-shorts) - gerador faceless open-source com scripts por LLM, TTS e edição automatizada.
- [TikTokAIVideoGenerator](https://github.com/GabrielLaxy/TikTokAIVideoGenerator) - cria roteiros, imagens, narrações e vídeos verticais para TikTok, Reels e Shorts.
- [moonreel](https://github.com/siri2moon/moonreel) - gera roteiros, legendas e shorts a partir de uma ideia usando automação do Muse.
- [ai-shorts-generator](https://github.com/AbdullahNaveed/ai-shorts-generator) - converte tópicos em vídeos verticais legendados para Shorts, TikTok e Reels.
- [ShortsGenerator](https://github.com/leamsigc/ShortsGenerator) - cria conteúdo para Shorts automaticamente em ambiente local.
- [agnes-video-generator](https://github.com/lcy362/agnes-video-generator) - gerador local text/image-to-video com TTS gratuito e legendas.
- [veo4-video-generator](https://github.com/SamurAIGPT/veo4-video-generator) - SaaS open-source para text-to-video e image-to-video com Google Veo.
- [AI-Faceless-Video-Generator](https://github.com/SamurAIGPT/AI-Faceless-Video-Generator) - gera roteiro, voz e face virtual completamente por IA.

## Modelos e ferramentas grátis para rodar localmente

Estes projetos são gratuitos/open-source para baixar e executar, sem pagar por geração via API. A geração local pode exigir uma GPU potente, ocupar bastante espaço e consumir eletricidade. Confira os termos de uso de cada modelo antes de usar comercialmente; licença do código e licença dos pesos podem ser diferentes.

- [Wan2.1](https://github.com/Wan-Video/Wan2.1) - modelo de geração de vídeo a partir de texto ou imagem; código sob Apache-2.0.
- [LTX-Video](https://github.com/Lightricks/LTX-Video) - modelo rápido de text-to-video e image-to-video; código sob Apache-2.0.
- [CogVideo](https://github.com/zai-org/CogVideo) - modelos CogVideoX para geração de vídeo; código sob Apache-2.0.
- [HunyuanVideo](https://github.com/Tencent-Hunyuan/HunyuanVideo) - modelo aberto de geração de vídeo da Tencent; confira a licença específica e os termos dos pesos.
- [HunyuanVideo 1.5](https://github.com/Tencent-Hunyuan/HunyuanVideo-1.5) - modelo leve da Tencent para geração de vídeo a partir de texto e imagem.
- [Wan2.2](https://github.com/Wan-Video/Wan2.2) - modelos abertos avançados para geração de vídeo em escala.
- [ComfyUI](https://github.com/Comfy-Org/ComfyUI) - interface visual local para montar fluxos de geração com diferentes modelos, incluindo vídeo.
- [AnimateDiff](https://github.com/guoyww/AnimateDiff) - anima imagens/modelos de difusão para criar vídeos curtos; código sob Apache-2.0.
- [LTX-2](https://github.com/Lightricks/LTX-2) - geração open-source de áudio e vídeo com suporte a inferência e treino de LoRA.
- [Open-Sora](https://github.com/hpcaitech/Open-Sora) - framework aberto e eficiente para produção de vídeo por IA.
- [FramePack](https://github.com/lllyasviel/FramePack) - geração de vídeo em modelos baseados em frames, otimizada para uso prático em GPUs locais.
- [SkyReels V1](https://github.com/SkyworkAI/SkyReels-V1) - modelo open-source voltado à geração de vídeo humano realista.
- [Stable Video Diffusion](https://github.com/Stability-AI/generative-models) - modelos da Stability AI para image-to-video e outros fluxos generativos.

## Exemplo pronto de vídeo cartoon 3D

- [Roblox Reels Skill](https://github.com/playlikemen/roblox-reels-skill) - cria reels verticais cartoon 3D localmente com Three.js e Remotion; não precisa de GPU. Inclui um [vídeo MP4 pronto para assistir ou baixar](https://playlikemen.github.io/roblox-reels-skill/sample/hat-town.mp4). O repositório fornece uma skill de criação/renderização, não um modelo de IA text-to-video.
