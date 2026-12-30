#!/bin/bash
cd "$(dirname "$0")"
./g.sh s_servico python medir_servico.py --procs 4 --fila 16 --saida servico_doctr_gpu_p4
