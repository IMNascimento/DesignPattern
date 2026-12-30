"""Utilitarios de medicao: metadados da maquina, mediana, gravacao de resultados parciais."""
import json
import os
import platform
import statistics
import subprocess
import time
from importlib import metadata
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DADOS = AQUI / "dados"
PARCIAL = AQUI / "parcial"
PACOTES = ["torch", "easyocr", "rapidocr-onnxruntime", "onnxruntime-gpu", "onnxruntime", "python-doctr", "pymupdf", "pillow", "numpy",
           "jiwer", "psutil", "opencv-python", "opencv-python-headless"]


def versoes():
    out = {"python": platform.python_version()}
    for p in PACOTES:
        try:
            out[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            pass
    return out


def cpu_modelo():
    for l in open("/proc/cpuinfo"):
        if l.startswith("model name"):
            return l.split(":", 1)[1].strip()
    return platform.processor()


def gpu_info():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"], capture_output=True, text=True).stdout
        return o.strip()
    except OSError:
        return ""


def maquina():
    import psutil
    return {"cpu": cpu_modelo(), "nucleos_fisicos": psutil.cpu_count(logical=False), "threads": psutil.cpu_count(),
            "ram_gb": round(psutil.virtual_memory().total / 2**30, 1), "gpu": gpu_info(), "so": platform.platform(),
            "load_average": os.getloadavg()}


def salvar(nome: str, obj):
    PARCIAL.mkdir(exist_ok=True)
    obj = {"_quando": time.strftime("%Y-%m-%d %H:%M:%S"), "_load_inicio": os.getloadavg(), **obj}
    (PARCIAL / f"{nome}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1))
    print("salvo", nome)


def mediana(f, repeticoes=5):
    ts = []
    for _ in range(repeticoes):
        t = time.perf_counter()
        f()
        ts.append(time.perf_counter() - t)
    return statistics.median(ts)


def manifesto():
    return json.loads((DADOS / "manifesto.json").read_text())
