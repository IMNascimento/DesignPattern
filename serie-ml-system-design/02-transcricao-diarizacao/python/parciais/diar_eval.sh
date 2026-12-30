cd /home/windows/Documentos/code/python/DesignPattern/serie-ml-system-design/02-transcricao-diarizacao/python
source ambiente.sh
L="flock /tmp/claude-1000/mlsd-bench.lock python diar_bench.py --conjunto eval --saida parciais/diar_eval.jsonl"
$L --threads 8 --limiar 0.8
$L --threads 8 --oraculo 1
$L --threads 8 --limiar 0.8 --int8 1
$L --threads 1 --limiar 0.8
$L --threads 4 --limiar 0.8
$L --threads 16 --limiar 0.8
