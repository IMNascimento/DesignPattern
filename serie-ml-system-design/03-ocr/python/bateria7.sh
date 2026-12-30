#!/bin/bash
cd "$(dirname "$0")"
./g.sh p_digital "for p in 1 2 4 8 16; do python medir_pipeline.py digital --procs \$p --arquivos 96 --saida digital_p\$p; done"
./g.sh p_ocr_gpu "for p in 1 2 3 4 6; do python medir_pipeline.py ocr --procs \$p --motor doctr --disp gpu --dpi 150 --arquivos \$((p<3?4:8)) --saida ocr_doctr_gpu_p\$p; done"
./g.sh p_imagens_misto "python medir_pipeline.py imagens --procs 4 --motor doctr --disp gpu --arquivos 4 --saida imagens_doctr_gpu_p4; python medir_pipeline.py misto --procs 4 --motor doctr --disp gpu --dpi 150 --arquivos 10 --saida misto70_doctr_gpu_p4"
./g.sh p_ocr_cpu "python medir_pipeline.py ocr --procs 4 --threads 2 --motor doctr --disp cpu --dpi 150 --arquivos 2 --saida ocr_doctr_cpu_p4_t2"
