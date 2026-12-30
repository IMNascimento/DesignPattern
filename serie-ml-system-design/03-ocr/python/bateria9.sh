#!/bin/bash
cd "$(dirname "$0")"
./g.sh g_easyocr_gpu "for p in 1 2; do python medir_motor.py easyocr gpu --lote 16 --procs \$p --repete 2 --tarefas img:ruido:12 --saida g_easyocr_gpu_p\${p}_b16; done; python medir_motor.py easyocr gpu --lote 16 --procs 3 --repete 1 --tarefas img:ruido:12 --saida g_easyocr_gpu_p3_b16 || echo FALHOU p3"
