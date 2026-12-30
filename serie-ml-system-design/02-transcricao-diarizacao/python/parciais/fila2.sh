cd /home/windows/Documentos/code/python/DesignPattern/serie-ml-system-design/02-transcricao-diarizacao/python
source ambiente.sh
flock /tmp/claude-1000/mlsd-bench.lock python extracao_bench.py
flock /tmp/claude-1000/mlsd-bench.lock python robustez_bench.py
python matriz_asr.py C
