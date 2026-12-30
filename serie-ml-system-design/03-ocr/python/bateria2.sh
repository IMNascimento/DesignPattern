#!/bin/bash
cd "$(dirname "$0")"
./g.sh d_rapidocr_gpu python medir_motor.py rapidocr gpu --tarefas pdf:digital:100:12,pdf:digital:150:12,pdf:digital:200:12,pdf:digital:300:12,pdf:escaneado:100:12,pdf:escaneado:150:12,pdf:escaneado:200:12,pdf:escaneado:300:12 --saida d_rapidocr_gpu
./g.sh d_doctr_gpu python medir_motor.py doctr gpu --tarefas pdf:digital:100:12,pdf:digital:150:12,pdf:digital:200:12,pdf:digital:300:12,pdf:escaneado:100:12,pdf:escaneado:150:12,pdf:escaneado:200:12,pdf:escaneado:300:12 --saida d_doctr_gpu
./g.sh d_easyocr_gpu_dig python medir_motor.py easyocr gpu --tarefas pdf:digital:100:12,pdf:digital:150:12,pdf:digital:200:12,pdf:digital:300:12 --saida d_easyocr_gpu_dig
./g.sh d_easyocr_gpu_esc python medir_motor.py easyocr gpu --tarefas pdf:escaneado:100:12,pdf:escaneado:150:12,pdf:escaneado:200:12,pdf:escaneado:300:12 --saida d_easyocr_gpu_esc
./g.sh l_easyocr_gpu "for b in 1 4 16 32; do python medir_motor.py easyocr gpu --lote \$b --tarefas img:ruido:12 --saida l_easyocr_gpu_b\$b; done"
./g.sh l_rapidocr_gpu "for b in 1 6 16 32; do python medir_motor.py rapidocr gpu --lote \$b --tarefas img:ruido:12 --saida l_rapidocr_gpu_b\$b; done"
