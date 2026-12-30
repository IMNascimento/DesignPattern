"""Monta conversas sintéticas com verdade conhecida a partir do LibriSpeech test-clean.

Cada conversa alterna enunciados de locutores distintos, com pausas de silêncio (ruído
branco bem baixo, cerca de -80 dBFS). NÃO há fala sobreposta: isso facilita a diarização
em comparação com conversa real. O RTTM e o texto de cada trecho vêm da montagem.

Uso: python dados.py  (gera ~/.cache/mlsd/dados e manifesto.json)
"""
from __future__ import annotations

import json
import random
import subprocess
from collections import defaultdict
from pathlib import Path

import numpy as np
import soundfile as sf

from comum import DADOS, LIBRI, SR, rttm_linhas

GAP_MIN, GAP_MAX = 0.3, 1.5  # pausa entre turnos, em segundos
MAX_ENUNCIADO = 20.0  # descarta enunciados maiores que isso nas conversas curtas


def indexar() -> dict[str, list[dict]]:
    """Locutor -> lista de enunciados {id, flac, texto, dur}."""
    por_loc: dict[str, list[dict]] = defaultdict(list)
    for trans in sorted(LIBRI.glob("*/*/*.trans.txt")):
        loc = trans.parent.parent.name
        for linha in trans.read_text().splitlines():
            uid, texto = linha.split(" ", 1)
            flac = trans.parent / f"{uid}.flac"
            info = sf.info(flac)
            por_loc[loc].append({"id": uid, "flac": str(flac), "texto": texto, "dur": info.frames / info.samplerate, "loc": loc})
    return por_loc


def ler_aparado(enun: dict) -> np.ndarray:
    """Lê o flac e apara silêncio nas pontas (energia 40 dB abaixo do percentil 95)."""
    x, sr = sf.read(enun["flac"], dtype="float32")
    assert sr == SR
    f = int(0.01 * SR)
    n = len(x) // f
    rms = np.sqrt((x[: n * f].reshape(n, f) ** 2).mean(axis=1))
    lim = np.percentile(rms, 95) * 10 ** (-40 / 20)
    ativo = np.where(rms > lim)[0]
    if len(ativo) == 0:
        return x
    a = max(ativo[0] - 5, 0) * f
    b = min(ativo[-1] + 6, n) * f
    return x[a:b]


def montar(por_loc, n_spk: int, alvo_s: float, rng: random.Random, usados: set, limite=MAX_ENUNCIADO):
    """Monta uma conversa de ``n_spk`` locutores com cerca de ``alvo_s`` segundos."""
    locs = rng.sample(sorted(por_loc), n_spk)
    fila = {l: [e for e in por_loc[l] if e["id"] not in usados and e["dur"] <= limite] for l in locs}
    for l in locs:
        rng.shuffle(fila[l])
    audio: list[np.ndarray] = []
    segs, textos = [], []
    t = 0.0
    ultimo = None
    turno = 0
    while t < alvo_s:
        # garante que todos falem ao menos uma vez nos primeiros turnos
        if turno < n_spk:
            loc = locs[turno]
        else:
            loc = rng.choice([l for l in locs if l != ultimo])
        turno += 1
        if not fila[loc]:
            continue
        e = fila[loc].pop()
        usados.add(e["id"])
        x = ler_aparado(e)
        gap = rng.uniform(GAP_MIN, GAP_MAX)
        sil = (np.random.default_rng(turno).normal(0, 1e-4, int(gap * SR))).astype(np.float32)
        ini = t
        fim = t + len(x) / SR
        segs.append((round(ini, 3), round(fim, 3), loc))
        textos.append(e["texto"])
        audio += [x, sil]
        t = fim + gap
        ultimo = loc
    return np.concatenate(audio), segs, textos


def gravar(nome: str, audio, segs, textos, n_spk: int, manifesto: list):
    wav = DADOS / f"{nome}.wav"
    sf.write(wav, audio, SR, subtype="PCM_16")
    (DADOS / f"{nome}.rttm").write_text("\n".join(rttm_linhas(nome, segs)) + "\n")
    (DADOS / f"{nome}.json").write_text(json.dumps(
        {"segmentos": [{"inicio": s[0], "fim": s[1], "locutor": s[2], "texto": t} for s, t in zip(segs, textos)]},
        ensure_ascii=False, indent=1))
    manifesto.append({"nome": nome, "wav": str(wav), "rttm": str(DADOS / f"{nome}.rttm"), "json": str(DADOS / f"{nome}.json"),
                      "duracao_s": len(audio) / SR, "locutores": n_spk})


def longo(por_loc, manifesto: list, rng: random.Random):
    """Concatena TODO o test-clean (alternando locutores) num único arquivo longo."""
    nome = "longo"
    todos = [e for l in por_loc for e in por_loc[l]]
    rng.shuffle(todos)
    wav = DADOS / f"{nome}.wav"
    t = 0.0
    segs, textos = [], []
    with sf.SoundFile(wav, "w", SR, 1, subtype="PCM_16") as w:
        for i, e in enumerate(todos):
            x = ler_aparado(e)
            gap = rng.uniform(GAP_MIN, GAP_MAX)
            sil = np.random.default_rng(i).normal(0, 1e-4, int(gap * SR)).astype(np.float32)
            segs.append((round(t, 3), round(t + len(x) / SR, 3), e["loc"]))
            textos.append(e["texto"])
            w.write(x)
            w.write(sil)
            t += len(x) / SR + gap
    (DADOS / f"{nome}.rttm").write_text("\n".join(rttm_linhas(nome, segs)) + "\n")
    (DADOS / f"{nome}.json").write_text(json.dumps(
        {"segmentos": [{"inicio": s[0], "fim": s[1], "locutor": s[2], "texto": tx} for s, tx in zip(segs, textos)]}, ensure_ascii=False))
    manifesto.append({"nome": nome, "wav": str(wav), "rttm": str(DADOS / f"{nome}.rttm"), "json": str(DADOS / f"{nome}.json"),
                      "duracao_s": t, "locutores": len({s[2] for s in segs})})


def videos(origem: Path):
    """Dois MP4 de teste (áudio AAC): um leve (preto 320x180) e um 720p30 sintético mais pesado."""
    leve = DADOS / "video_leve.mp4"
    pesado = DADOS / "video_720p.mp4"
    base = ["ffmpeg", "-y", "-loglevel", "error"]
    subprocess.run(base + ["-f", "lavfi", "-i", "color=c=black:s=320x180:r=10", "-i", str(origem), "-t", "300",
                           "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-shortest", str(leve)], check=True)
    subprocess.run(base + ["-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30", "-i", str(origem), "-t", "300",
                           "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", str(pesado)], check=True)


def main():
    DADOS.mkdir(parents=True, exist_ok=True)
    por_loc = indexar()
    man: list = []
    rng = random.Random(2026)
    usados: set = set()
    for n in (2, 3, 4):  # conjunto de avaliação: 4 conversas de ~150 s por número de locutores
        for i in range(4):
            a, s, t = montar(por_loc, n, 150, rng, usados)
            gravar(f"conv{n}_{i}", a, s, t, n, man)
    usados = set()
    for i in range(12):  # lote de 12 arquivos de ~5 min (~1 h)
        n = (2, 3, 4)[i % 3]
        a, s, t = montar(por_loc, n, 300, rng, usados)
        gravar(f"lote_{i:02d}", a, s, t, n, man)
    longo(por_loc, man, random.Random(7))
    videos(DADOS / "lote_00.wav")
    for v in ("video_leve", "video_720p"):
        man.append({"nome": v, "mp4": str(DADOS / f"{v}.mp4")})
    (DADOS / "manifesto.json").write_text(json.dumps(man, indent=1))
    horas = sum(m.get("duracao_s", 0) for m in man if m["nome"].startswith("conv")) / 60
    print("conversas de avaliação (min):", round(horas, 1), "| arquivos:", len(man))


if __name__ == "__main__":
    main()
