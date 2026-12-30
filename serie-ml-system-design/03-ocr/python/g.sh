#!/bin/bash
# Uso: g.sh <rotulo> <comando...>   roda o comando sob a trava global de benchmarks, com log em logs/<rotulo>.log
cd "$(dirname "$0")"
source ~/.venvs/mlsd/bin/activate
export PYTHONWARNINGS=ignore
rot=$1; shift
echo "== $rot espera trava $(date +%T)" >> logs/$rot.log
flock /tmp/claude-1000/mlsd-bench.lock bash -c "echo inicio \$(date +%T) load \$(cat /proc/loadavg) >> logs/$rot.log; $* 2>&1 | grep -v -i 'plugin EP\|UserWarning\|warn' >> logs/$rot.log; echo fim \$(date +%T) >> logs/$rot.log"
