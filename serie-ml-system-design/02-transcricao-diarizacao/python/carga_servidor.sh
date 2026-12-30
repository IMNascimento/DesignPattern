#!/bin/bash
# Sobe o servidor de fila, dispara a carga em TypeScript (carga.ts) e grava o resumo. Rodar sob a trava global:
#   flock /tmp/claude-1000/mlsd-bench.lock bash carga_servidor.sh <rotulo> <jobs> <concorrencia> <dur_job_s> -- <args do servidor.py>
cd "$(dirname "$0")"
source ambiente.sh
ROT=$1; JOBS=$2; CONC=$3; DUR=$4; shift 5
PORTA=18777
setsid python servidor.py --porta $PORTA "$@" > parciais/servidor_$ROT.log 2>&1 &
SP=$!
for i in $(seq 1 120); do grep -q pronto parciais/servidor_$ROT.log && break; sleep 2; done
LOAD=$(cut -d' ' -f1-3 /proc/loadavg)
RES=$(cd ../typescript && node --experimental-strip-types carga.ts http://127.0.0.1:$PORTA /home/windows/.cache/mlsd/dados/lote_00.wav $JOBS $CONC $DUR)
echo "{\"rotulo\": \"$ROT\", \"jobs\": $JOBS, \"concorrencia\": $CONC, \"duracao_job_s\": $DUR, \"servidor\": \"$*\", \"load_average\": \"$LOAD\", \"resumo\": $RES}" >> parciais/carga_ts.jsonl
curl -s localhost:$PORTA/saude >> parciais/servidor_$ROT.log
kill -TERM -- -$SP 2>/dev/null; sleep 3; pkill -f "servidor.py --porta $PORTA" 2>/dev/null; sleep 1
