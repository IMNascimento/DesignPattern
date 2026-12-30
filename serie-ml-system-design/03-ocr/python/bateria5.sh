#!/bin/bash
cd "$(dirname "$0")"
./g.sh e_easyocr_cpu_a "for c in '1 1 2' '1 4 4' '1 8 4'; do set -- \$c; python medir_motor.py easyocr cpu --procs \$1 --threads \$2 --tarefas img:ruido:\$3 --saida e_easyocr_cpu_p\$1_t\$2; done"
./g.sh e_easyocr_cpu_b "for c in '1 16 4' '2 4 4' '4 1 4'; do set -- \$c; python medir_motor.py easyocr cpu --procs \$1 --threads \$2 --tarefas img:ruido:\$3 --saida e_easyocr_cpu_p\$1_t\$2; done"
