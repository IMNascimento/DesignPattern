# 02. ML system design: transcrição e diarização de áudio e vídeo

Código do artigo "Transcrição e diarização de milhares de áudios por hora: como projetar, medir e dimensionar em servidores próprios".
Whisper (faster-whisper) e diarização (sherpa-onnx) medidos numa RTX 3070 e num i7-11800H: WER, DER, lote, workers, fila HTTP, pipeline fim a fim e dimensionamento em servidores, em Python e TypeScript.

## Python (3.12)

```bash
cd python
python3 testes.py     # testes de comportamento
python3 medir.py      # medições; gera resultados.json
```

## TypeScript (Node 22.6 ou mais novo)

```bash
cd typescript
node --experimental-strip-types testes.ts
npx -p typescript@5 tsc -p .     # checagem de tipos (strict)
```

`resultados.json` traz os números citados no artigo (Python 3.12.3, Linux x86_64, máquina ociosa).
