#!/bin/bash
cd "$(dirname "$0")"
./g.sh q_rapidocr_gpu python medir_motor.py rapidocr gpu --tarefas img:limpo:24,img:ruido:24,img:baixa:24 --saida q_rapidocr_gpu
./g.sh q_easyocr_gpu python medir_motor.py easyocr gpu --tarefas img:limpo:24,img:ruido:24,img:baixa:24 --saida q_easyocr_gpu
./g.sh q_doctr_gpu python medir_motor.py doctr gpu --tarefas img:limpo:24,img:ruido:24,img:baixa:24 --saida q_doctr_gpu
./g.sh q_rapidocr_cpu python medir_motor.py rapidocr cpu --procs 4 --threads 2 --tarefas img:limpo:24,img:ruido:24,img:baixa:24 --saida q_rapidocr_cpu
./g.sh q_easyocr_cpu python medir_motor.py easyocr cpu --procs 4 --threads 2 --tarefas img:limpo:12,img:ruido:12,img:baixa:12 --saida q_easyocr_cpu
./g.sh q_doctr_cpu python medir_motor.py doctr cpu --procs 4 --threads 2 --tarefas img:limpo:12,img:ruido:12,img:baixa:12 --saida q_doctr_cpu
