#!/bin/bash
cd "$(dirname "$0")"
./g.sh g_doctr_gpu "for p in 1 2 3 4; do python medir_motor.py doctr gpu --procs \$p --repete 2 --tarefas img:ruido:12 --saida g_doctr_gpu_p\$p; done"
./g.sh g_rapidocr_gpu "for p in 1 2 3 4; do python medir_motor.py rapidocr_semcls gpu --procs \$p --repete 2 --tarefas img:ruido:12 --saida g_rapidocr_semcls_gpu_p\$p; done"
./g.sh e_doctr_cpu_a "for c in '1 1 2' '1 8 4' '1 16 4'; do set -- \$c; python medir_motor.py doctr cpu --procs \$1 --threads \$2 --tarefas img:ruido:\$3 --saida e_doctr_cpu_p\$1_t\$2; done"
./g.sh e_doctr_cpu_b "for c in '2 4 4' '4 2 8' '8 1 8'; do set -- \$c; python medir_motor.py doctr cpu --procs \$1 --threads \$2 --tarefas img:ruido:\$3 --saida e_doctr_cpu_p\$1_t\$2; done"
