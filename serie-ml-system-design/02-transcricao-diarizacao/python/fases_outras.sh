#!/bin/bash
# Pipeline fim a fim, arquivo longo e robustez, cada grupo sob uma aquisição da trava global.
cd "$(dirname "$0")"
source ambiente.sh
LOCK=/tmp/claude-1000/mlsd-bench.lock
P="python pipeline_bench.py --saida parciais/pipeline.jsonl"
L="python longo_bench.py"
case "$1" in
P1) flock $LOCK bash -c "$P --modelo large-v3 --compute int8_float16 --alvo eval; $P --modelo large-v3 --compute int8_float16 --alvo video_720p" ;;
P2) flock $LOCK bash -c "$P --modelo large-v3 --compute float16 --alvo eval; $P --modelo large-v3 --compute float16 --alvo video_leve" ;;
L1) flock $LOCK bash -c "$L asr --modelo large-v3 --compute int8_float16 --batch 8 --saida parciais/longo.jsonl" ;;
L2) flock $LOCK bash -c "$L diar --min 5 --saida parciais/longo.jsonl; $L diar --min 30 --saida parciais/longo.jsonl" ;;
L3) flock $LOCK bash -c "$L diar --min 60 --saida parciais/longo.jsonl" ;;
R) flock $LOCK python robustez_bench.py ;;
esac
