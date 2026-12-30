# 03. ML system design: OCR de imagens e PDFs

Código do artigo "ML system design na prática: OCR de imagens e PDFs em servidores físicos, medido do motor ao número de máquinas".
Páginas A4 sintéticas com verdade conhecida, EasyOCR, RapidOCR e docTR em CPU e GPU, CER e WER, resolução, lote, threads e processos, decisão por página (texto contra OCR), pipeline com fila, servidor HTTP com fila limitada, gerador de carga em TypeScript e a conta de servidores.

## Python (3.12)

```bash
cd python
python3 -m venv .venv && . .venv/bin/activate
pip install torch easyocr rapidocr-onnxruntime onnxruntime-gpu nvidia-curand python-doctr pymupdf pillow numpy scipy jiwer psutil
python dados.py                # gera dados/ (semente fixa)
python testes.py               # 19 testes da parte pura
python medir_basico.py         # decodificação, rasterização, extração, detecção
python medir_motor.py doctr gpu --tarefas img:ruido:24   # ver bateria*.sh
python medir_pipeline.py ocr --procs 4 --motor doctr --disp gpu --dpi 150 --arquivos 8
python medir_servico.py --procs 4 --fila 16
python medir.py                # resultados.json
python dimensionar.py resultados.json
```

As medições de tempo devem rodar sob `flock` para não competir com outros benchmarks (veja `g.sh`). Com GPU em ONNX, chame `onnxruntime.preload_dlls()` antes de criar a sessão.

## TypeScript (Node 22.6 ou mais novo)

```bash
cd typescript
node --experimental-strip-types --test testes.ts
node --experimental-strip-types carga.ts <url> <pasta> <conexoes> <total>   # gerador de carga
```

Os arquivos de `python/parcial/` e `python/resultados.json` trazem os números do artigo (o load average de cada comando está no JSON correspondente).
