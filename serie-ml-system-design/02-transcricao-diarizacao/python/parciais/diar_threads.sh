cd /home/windows/Documentos/code/python/DesignPattern/serie-ml-system-design/02-transcricao-diarizacao/python
source ambiente.sh
L="flock /tmp/claude-1000/mlsd-bench.lock python diar_bench.py --conjunto dev --limiar 0.8 --saida parciais/diar_threads.jsonl"
for t in 1 2 4 8 16; do $L --threads $t; done
