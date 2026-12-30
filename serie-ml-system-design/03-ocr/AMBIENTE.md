# Ambiente de OCR (executado e validado em 2026-12-30)

Máquina: i7-11800H (8c/16t), 31 GB RAM, RTX 3070 Laptop 8 GB, driver 595.99.02, Ubuntu sem sudo, Python 3.12. Venv: `~/.venvs/mlsd`.
Nenhum benchmark de desempenho foi rodado, só testes de fumaça.

## Versões (pip freeze dos pacotes relevantes)

    torch==2.16.0 (+cu132, não foi alterado)   torchvision==0.29.2
    easyocr==1.7.2
    rapidocr-onnxruntime==1.4.4
    onnxruntime-gpu==1.32.0   (substituiu onnxruntime==1.32.0 CPU)
    nvidia-curand==10.4.5.76  (instalado a mais, necessário ao CUDA EP)
    nvidia-cudnn-cu13==9.28.1.4  nvidia-cublas==13.4.3.11  nvidia-cuda-runtime==13.2.86
    python-doctr==1.2.0  (puxou: onnx==1.24.0, h5py==3.16.0, pypdfium2==5.16.1, anyascii, langdetect, validators)
    RapidFuzz 4.0.1 -> 3.14.7 (rebaixado pelo doctr; jiwer 4.0.0 continua importando)
    pymupdf==2.3  pillow==13.0.0  numpy==2.6.0  opencv-python(-headless)==5.1.0.95
    sherpa_onnx==2.0.4 (importa normalmente)

## Modelos e tamanhos

EasyOCR, em `~/.cache/mlsd/modelos/easyocr` (95 MB):
- `craft_mlt_25k.pth` 80 MB (detecção CRAFT)
- `latin_g2.pth` 15 MB (reconhecimento; um único modelo latino cobre `en` e `pt`)

RapidOCR, dentro do pacote (`site-packages/rapidocr_onnxruntime/models/`), nada a baixar:
- `ch_PP-OCRv4_det_infer.onnx` 4,7 MB
- `ch_ppocr_mobile_v2.0_cls_infer.onnx` 0,6 MB
- `ch_PP-OCRv4_rec_infer.onnx` 10,9 MB
- Atenção: o reconhecedor é o chinês/inglês (PP-OCRv4). Nos testes ele leu "óptico" como "optico", "português" como "portugues" e "ç/ã" sem acento; acentos do português são perdidos ou trocados.

docTR, em `~/.cache/mlsd/modelos/doctr/models` (124 MB; usar `DOCTR_CACHE_DIR=~/.cache/mlsd/modelos/doctr` antes de importar):
- `fast_base-688a8b34.pt` 63 MB (detecção; é o padrão atual do `ocr_predictor` na 1.2.0, não db_resnet50)
- `crnn_vgg16_bn-0417f351.pt` 61 MB (reconhecimento)
- O download do doctr-static.mindee.com foi lento (cerca de 10 min), mas sem falhas.

## GPU para ONNX: o que funcionou

Combinação: `onnxruntime-gpu==1.32.0` (build CUDA 13, requer cuDNN 9 e CUDA 13) + libs `nvidia-*` cu13 já presentes pelo torch + `nvidia-curand` (faltava `libcurand.so.10`).
- `onnxruntime` e `onnxruntime-gpu` ocupam o mesmo módulo `onnxruntime`; foi feito `pip uninstall onnxruntime` e instalado só o `onnxruntime-gpu`. Ele inclui o CPUExecutionProvider, então CPU e GPU funcionam com um único pacote.
- `get_available_providers()` = `['TensorrtExecutionProvider', 'CUDAExecutionProvider', 'CPUExecutionProvider']`.
- É OBRIGATÓRIO chamar `onnxruntime.preload_dlls()` antes de criar a sessão (ou ter as libs no LD_LIBRARY_PATH). Sem isso, a sessão com CUDA cai silenciosamente em `['CPUExecutionProvider']` com o aviso "Failed to create CUDAExecutionProvider".
- Com preload: `InferenceSession(...).get_providers()` = `['CUDAExecutionProvider', 'CPUExecutionProvider']`.
- Provider sem preload e antes de instalar nvidia-curand: só CPU (confirmado).
- RapidOCR em GPU: `RapidOCR(det_use_cuda=True, cls_use_cuda=True, rec_use_cuda=True)` (lido de `utils/infer_engine.py`, chave `use_cuda` de cada módulo). Providers confirmados em det, cls e rec (`obj.session.session.get_providers()`; para det/cls é `text_det.infer.session`). Em CPU, o padrão (sem argumentos) usa só CPUExecutionProvider.
- `import sherpa_onnx` e `import rapidocr_onnxruntime` continuam funcionando.

## Testes de fumaça (imagem 1000x220 com 3 linhas, DejaVuSans 36 px)

Linhas: "The quick brown fox jumps over the lazy dog" / "Reconhecimento óptico de caracteres em português" / "Ação, coração, informação eação: 2026".

| Motor | Dispositivo | Resultado | Memória GPU |
|---|---|---|---|
| EasyOCR | CPU e GPU | texto correto com acentos; quebrou a linha 1 em pedaços ("...over the" / "dog" / "lazy"); vírgulas viraram `;` em alguns casos | torch max alocado 513 MiB (GPU) |
| RapidOCR | CPU e GPU | mesmo texto nos dois; sem acentos ("optico", "portugues", "Acao, coracao"), linha 1 fragmentada e com erro ("Kjumpsovert") | nvidia-smi total 322 MiB no processo de teste (GPU compartilhada, sem torch) |
| docTR | CPU e GPU | inglês correto; acentos parcialmente perdidos ("optico", "Açao"), "ó" perdido, "ã" por vezes "â" | torch max alocado 434 MiB (GPU) |

Memória medida com `torch.cuda.max_memory_allocated` (EasyOCR, docTR) e nvidia-smi (RapidOCR). A GPU está compartilhada com outros processos, então os valores do nvidia-smi incluem outros usos (linha de base observada: cerca de 450 MiB).

PDF com PyMuPDF: página gerada com `insert_text` e extraída com `get_text()` devolveu as 3 linhas exatas, com acentos. Rasterizada a 150 dpi (`get_pixmap(dpi=150)`) e passada pelos três motores: EasyOCR leu as 3 linhas inteiras (com `;` no lugar de vírgula), RapidOCR leu as 3 linhas sem acentos, docTR leu as 3 linhas com acentos parciais.

## Tesseract

`which tesseract` não encontra nada. Ausente, não instalado (sem sudo).

## Reproduzir

    source ~/.venvs/mlsd/bin/activate
    # EasyOCR (baixa CRAFT e latin_g2)
    python -c "import easyocr; easyocr.Reader(['en','pt'], gpu=False, model_storage_directory='$HOME/.cache/mlsd/modelos/easyocr')"
    # ONNX com GPU
    pip uninstall -y onnxruntime
    pip install onnxruntime-gpu==1.32.0 nvidia-curand
    python -c "import onnxruntime as o; o.preload_dlls(); print(o.get_available_providers())"
    # docTR
    pip install "python-doctr[torch]"
    DOCTR_CACHE_DIR=$HOME/.cache/mlsd/modelos/doctr python -c "from doctr.models import ocr_predictor; ocr_predictor(pretrained=True)"

## O que NÃO funcionou ou exige cuidado

- `onnxruntime-gpu` sozinho não ativa o CUDA EP: faltava `nvidia-curand` e é preciso `preload_dlls()`; sem isso há queda silenciosa para CPU (o RapidOCR apenas registra aviso).
- `nvcc` e CUDA toolkit de sistema não existem; as libs vêm dos pacotes pip nvidia-*.
- Tesseract ausente.
- A instalação do doctr rebaixou RapidFuzz 4.0.1 para 3.14.7. O torch não mudou.
- Não existe modelo RapidOCR latino com acentos no pacote 1.4.4, por isso a comparação de qualidade em português desfavorece o RapidOCR.
- Os scripts de fumaça ficaram no scratchpad da sessão, não no repositório.
