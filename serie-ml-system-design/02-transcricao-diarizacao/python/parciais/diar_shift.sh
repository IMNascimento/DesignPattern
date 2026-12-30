cd /home/windows/Documentos/code/python/DesignPattern/serie-ml-system-design/02-transcricao-diarizacao/python
source ambiente.sh
flock /tmp/claude-1000/mlsd-bench.lock bash -c "for s in 0.25 0.5 1.0; do python diar_bench.py --conjunto eval --threads 8 --limiar 0.8 --shift \$s --saida parciais/diar_shift.jsonl; done"
