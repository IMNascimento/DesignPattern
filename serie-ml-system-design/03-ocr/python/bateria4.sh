#!/bin/bash
cd "$(dirname "$0")"
./g.sh q_rapidocr_semcls_gpu python medir_motor.py rapidocr_semcls gpu --tarefas img:limpo:24,img:ruido:24,img:baixa:24 --saida q_rapidocr_semcls_gpu
./g.sh d_rapidocr_semcls_gpu python medir_motor.py rapidocr_semcls gpu --tarefas pdf:digital:100:12,pdf:digital:150:12,pdf:digital:200:12,pdf:digital:300:12,pdf:escaneado:100:12,pdf:escaneado:150:12,pdf:escaneado:200:12,pdf:escaneado:300:12 --saida d_rapidocr_semcls_gpu
