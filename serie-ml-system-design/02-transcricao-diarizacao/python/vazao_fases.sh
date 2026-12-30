#!/bin/bash
# Cada grupo roda sob UMA aquisição da trava global (~7 min), para não monopolizar a máquina.
# Uso: bash vazao_fases.sh A|C|D|E
cd "$(dirname "$0")"
source ambiente.sh
LOCK=/tmp/claude-1000/mlsd-bench.lock
V="python vazao.py --saida parciais/vazao.jsonl"
case "$1" in
A) # ASR em GPU, large-v3 em lote 8: 1, 2 e 3 workers; int8_float16 (cabem mais workers) e float16
  flock $LOCK bash -c "$V --rotulo gpu_int8_w1 --modo asr --n-asr 1 --modelo large-v3 --compute int8_float16 --batch 8; \
    $V --rotulo gpu_int8_w2 --modo asr --n-asr 2 --modelo large-v3 --compute int8_float16 --batch 8; \
    $V --rotulo gpu_int8_w3 --modo asr --n-asr 3 --modelo large-v3 --compute int8_float16 --batch 8; \
    $V --rotulo gpu_fp16_w1 --modo asr --n-asr 1 --modelo large-v3 --compute float16 --batch 8; \
    $V --rotulo gpu_fp16_w2 --modo asr --n-asr 2 --modelo large-v3 --compute float16 --batch 8" ;;
A2) # onde a 2ª e a 3ª worker quebram na VRAM, e se um lote menor deixa duas caberem
  flock $LOCK bash -c "$V --rotulo gpu_int8_w2_rep --modo asr --n-asr 2 --modelo large-v3 --compute int8_float16 --batch 8; \
    $V --rotulo gpu_int8_w3_rep --modo asr --n-asr 3 --modelo large-v3 --compute int8_float16 --batch 8; \
    $V --rotulo gpu_int8_w2_bs2 --modo asr --n-asr 2 --modelo large-v3 --compute int8_float16 --batch 2; \
    $V --rotulo gpu_int8_w1_bs2 --modo asr --n-asr 1 --modelo large-v3 --compute int8_float16 --batch 2; \
    $V --rotulo gpu_fp16_w2_rep --modo asr --n-asr 2 --modelo large-v3 --compute float16 --batch 8" ;;
C) # pipeline completo: tudo no mesmo worker, ou ASR (GPU) e diarização (CPU) em processos separados
  flock $LOCK bash -c "$V --rotulo completo_w1_d8 --modo completo --n-asr 1 --modelo large-v3 --compute int8_float16 --batch 8 --diar-threads 8; \
    $V --rotulo separado_a1_d1x8 --modo separado --n-asr 1 --n-diar 1 --modelo large-v3 --compute int8_float16 --batch 8 --diar-threads 8; \
    $V --rotulo separado_a1_d2x4 --modo separado --n-asr 1 --n-diar 2 --modelo large-v3 --compute int8_float16 --batch 8 --diar-threads 4; \
    $V --rotulo separado_a1_d4x2 --modo separado --n-asr 1 --n-diar 4 --modelo large-v3 --compute int8_float16 --batch 8 --diar-threads 2; \
    $V --rotulo separado_a2_d4x2 --modo separado --n-asr 2 --n-diar 4 --modelo large-v3 --compute int8_float16 --batch 8 --diar-threads 2" ;;
D) # diarização só em CPU, processos com 1 thread cada
  flock $LOCK bash -c "for p in 1 2; do $V --rotulo diar_cpu_p\$p --modo diar --device cpu --n-asr \$p --diar-threads 1 --jobs clips16_60; done" ;;
D2)
  flock $LOCK bash -c "for p in 4 8; do $V --rotulo diar_cpu_p\$p --modo diar --device cpu --n-asr \$p --diar-threads 1 --jobs clips16_60; done; $V --rotulo diar_cpu_p16 --modo diar --device cpu --n-asr 16 --diar-threads 1 --jobs clips16_60" ;;
E) # ASR em CPU (small, int8, 1 thread por processo)
  flock $LOCK bash -c "for p in 1 2 4 8 16; do $V --rotulo asr_cpu_small_p\$p --modo asr --device cpu --compute int8 --batch 0 --modelo small --cpu-threads 1 --n-asr \$p --jobs clips16_30; done" ;;
esac
