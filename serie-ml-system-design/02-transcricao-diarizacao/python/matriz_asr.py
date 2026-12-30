"""Executa a matriz de configurações de ASR, uma por processo, cada uma sob a trava global.

Uso: python matriz_asr.py A|B|C   (retoma: pula o que já está em parciais/asr.jsonl)
"""
import json
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SAIDA = AQUI / "parciais" / "asr.jsonl"
LOCK = "/tmp/claude-1000/mlsd-bench.lock"
MODELOS = ["tiny", "base", "small", "medium", "large-v3"]


def configs(fase: str):
    if fase == "A":  # sequencial na GPU: precisão numérica x beam
        for beam in (1, 5):
            for m in MODELOS:
                yield dict(modelo=m, device="cuda", compute="float16", beam=beam, batch=0, vad=0, conjunto="eval")
        for m in ("small", "medium", "large-v3"):
            yield dict(modelo=m, device="cuda", compute="int8_float16", beam=1, batch=0, vad=0, conjunto="eval")
        for m in ("small", "large-v3"):
            yield dict(modelo=m, device="cuda", compute="float16", beam=5, batch=0, vad=1, conjunto="eval")
    elif fase == "B":  # em lote (BatchedInferencePipeline), VAD sempre ligado
        for m in ("small", "medium", "large-v3"):
            for bs in (1, 8, 16):
                yield dict(modelo=m, device="cuda", compute="float16", beam=1, batch=bs, vad=1, conjunto="eval")
        for m in ("tiny", "base"):
            yield dict(modelo=m, device="cuda", compute="float16", beam=1, batch=8, vad=1, conjunto="eval")
        for m in ("small", "medium", "large-v3"):
            yield dict(modelo=m, device="cuda", compute="int8_float16", beam=1, batch=8, vad=1, conjunto="eval")
        for m in ("small", "large-v3"):
            yield dict(modelo=m, device="cuda", compute="float16", beam=5, batch=8, vad=1, conjunto="eval")
    elif fase == "C":  # CPU, int8, beam 1
        for m in ("tiny", "base", "small"):
            for th in (8, 16):
                yield dict(modelo=m, device="cpu", compute="int8", beam=1, batch=0, vad=1, threads=th, conjunto="cpu")
        for m in ("medium", "large-v3"):
            yield dict(modelo=m, device="cpu", compute="int8", beam=1, batch=0, vad=1, threads=16, conjunto="cpu_pesado")


def chave(c: dict) -> tuple:
    return tuple(sorted((k, str(v)) for k, v in c.items() if k not in ("conjunto",)))


EST = {"tiny": 40, "base": 40, "small": 70, "medium": 150, "large-v3": 240}  # segundos, estimativa grosseira (carga incluída)


def custo(c: dict) -> float:
    base = EST[c["modelo"]] * (4 if c["device"] == "cpu" else 1)
    return base * (0.3 if c["conjunto"] == "cpu" else 0.15 if c["conjunto"] == "cpu_pesado" else 1)


def main():
    fase = sys.argv[1]
    feitos = set()
    if SAIDA.exists():
        for l in SAIDA.read_text().splitlines():
            r = json.loads(l)
            feitos.add(chave({k: r[k] for k in ("modelo", "device", "compute", "beam", "batch", "vad", "threads") if k in r and not (k == "threads" and r[k] == 0)}))
    pend = [c for c in configs(fase) if chave(c) not in feitos]
    grupos, atual, soma = [], [], 0.0
    for c in pend:  # agrupa para segurar a trava ~7 min por vez (menos disputa, mesma exclusão)
        atual.append(c)
        soma += custo(c)
        if soma >= 420:
            grupos.append(atual)
            atual, soma = [], 0.0
    if atual:
        grupos.append(atual)
    for g in grupos:
        cmds = []
        for c in g:
            cmd = [sys.executable, "asr_bench.py", "--saida", str(SAIDA)]
            for k, v in c.items():
                cmd += [f"--{k}", str(v)]
            cmds.append(" ".join(cmd))
        print(">> grupo:", [(c["modelo"], c["compute"], c["batch"], c["beam"]) for c in g], flush=True)
        subprocess.run(["flock", LOCK, "bash", "-c", "; ".join(cmds)], cwd=AQUI)


if __name__ == "__main__":
    main()
