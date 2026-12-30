# Uso: source ambiente.sh
# faster-whisper (CTranslate2 4.9.5) precisa de libcublas.so.12; o torch trouxe só CUDA 13.
# Instalado à parte, sem tocar no venv: pip install --no-deps --target ~/.cache/mlsd/cuda12 nvidia-cublas-cu12
source ~/.venvs/mlsd/bin/activate
export LD_LIBRARY_PATH=$HOME/.cache/mlsd/cuda12/nvidia/cublas/lib:$HOME/.venvs/mlsd/lib/python3.12/site-packages/nvidia/cudnn/lib:$LD_LIBRARY_PATH
