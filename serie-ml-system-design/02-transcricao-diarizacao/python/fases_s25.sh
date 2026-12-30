#!/bin/bash
# Repetição das medições de diarização e do pipeline com window_shift_ratio = 0,25 (o padrão do sherpa é 0,1).
cd "$(dirname "$0")"
source ambiente.sh
LOCK=/tmp/claude-1000/mlsd-bench.lock
V="python vazao.py --saida parciais/vazao.jsonl"
case "$1" in
G1) flock $LOCK bash -c "python pipeline_bench.py --saida parciais/pipeline.jsonl --modelo large-v3 --compute int8_float16 --alvo eval; python pipeline_bench.py --saida parciais/pipeline.jsonl --modelo large-v3 --compute int8_float16 --alvo video_720p" ;;
G2) flock $LOCK bash -c "for p in 1 2 4 8; do $V --rotulo diar_cpu_s25_p\$p --modo diar --device cpu --n-asr \$p --diar-threads 1 --jobs clips16_60; done" ;;
G2b) flock $LOCK bash -c "$V --rotulo diar_cpu_s25_p16 --modo diar --device cpu --n-asr 16 --diar-threads 1 --jobs clips16_60" ;;
G3) flock $LOCK bash -c "$V --rotulo completo_s25_w1_d8 --modo completo --n-asr 1 --modelo large-v3 --compute int8_float16 --batch 8 --diar-threads 8; \
    $V --rotulo separado_s25_a1_d1x8 --modo separado --n-asr 1 --n-diar 1 --modelo large-v3 --compute int8_float16 --batch 8 --diar-threads 8; \
    $V --rotulo separado_s25_a1_d2x4 --modo separado --n-asr 1 --n-diar 2 --modelo large-v3 --compute int8_float16 --batch 8 --diar-threads 4; \
    $V --rotulo separado_s25_a1_d1x4 --modo separado --n-asr 1 --n-diar 1 --modelo large-v3 --compute int8_float16 --batch 8 --diar-threads 4" ;;
G4) flock $LOCK bash -c "python robustez_bench.py; python longo_bench.py diar --min 30 --shift 0.25 --saida parciais/longo.jsonl; python longo_bench.py diar --min 60 --shift 0.25 --saida parciais/longo.jsonl" ;;
G5) flock $LOCK bash -c "for t in 1 2 4 8 16; do python diar_bench.py --conjunto dev --limiar 0.8 --shift 0.25 --threads \$t --saida parciais/diar_threads_s25.jsonl; done; python diar_bench.py --conjunto eval --oraculo 1 --shift 0.25 --threads 8 --saida parciais/diar_shift.jsonl" ;;
G6) flock $LOCK bash -c "bash carga_servidor.sh ts_s25_separado 24 8 60 -- --modelo large-v3 --compute int8_float16 --batch 8 --modo separado --workers 1 --diar-workers 1 --diar-threads 4; bash carga_servidor.sh ts_s25_fila_curta 24 16 60 -- --modelo large-v3 --compute int8_float16 --batch 8 --modo separado --workers 1 --diar-workers 1 --diar-threads 4 --max-fila 4" ;;
esac
