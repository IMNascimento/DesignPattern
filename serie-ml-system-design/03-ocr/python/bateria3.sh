#!/bin/bash
cd "$(dirname "$0")"
M=rapidocr_semcls
./g.sh e_rapidocr_cpu_a "for c in '1 1 1' '1 2 1' '1 4 1' '1 8 1' '1 16 1'; do set -- \$c; python medir_motor.py $M cpu --procs \$1 --threads \$2 --repete \$3 --tarefas img:ruido:8 --saida e_${M}_cpu_p\$1_t\$2; done"
./g.sh e_rapidocr_cpu_b "for c in '2 1 1' '4 1 2' '8 1 4' '16 1 4' '4 4 2' '8 2 4'; do set -- \$c; python medir_motor.py $M cpu --procs \$1 --threads \$2 --repete \$3 --tarefas img:ruido:8 --saida e_${M}_cpu_p\$1_t\$2; done"
./g.sh q_rapidocr_semcls_cpu python medir_motor.py $M cpu --procs 4 --threads 2 --tarefas img:limpo:12,img:ruido:12,img:baixa:12 --saida q_rapidocr_semcls_cpu
