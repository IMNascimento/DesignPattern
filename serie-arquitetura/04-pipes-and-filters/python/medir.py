"""Medições do artigo 4 (arquitetura). Rode: python3 medir.py  (gera resultados.json)"""
import json, multiprocessing as mp, os, platform, subprocess, tempfile, time, tracemalloc

import pipeline as p


def best(fn, rounds=3):
    out = []
    for _ in range(rounds):
        t0 = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t0)
    return min(out)


def tempo(n=300_000):
    return {
        "n": n,
        "listas_ms": best(lambda: p.run_lists(p.gen_lines(n))) * 1000,
        "geradores_ms": best(lambda: p.run_generators(p.gen_lines(n))) * 1000,
        "fundido_ms": best(lambda: p.run_fused(p.gen_lines(n))) * 1000,
        "so_gerar_as_linhas_ms": best(lambda: sum(1 for _ in p.gen_lines(n))) * 1000,
    }


def memoria(n=200_000):
    out = {"n": n}
    for name, fn in (("listas", p.run_lists), ("geradores", p.run_generators), ("fundido", p.run_fused)):
        tracemalloc.start()
        fn(p.gen_lines(n))
        out[f"{name}_pico_mb"] = tracemalloc.get_traced_memory()[1] / 1e6
        tracemalloc.stop()
    return out


def fronteiras(n=300_000):
    base = list(range(n))
    out = {}
    for k in (0, 1, 5, 10, 20):
        out[f"geradores_{k}"] = best(lambda: sum(1 for _ in p.chain_generators(base, k))) / n * 1e9
        out[f"map_{k}"] = best(lambda: sum(1 for _ in p.chain_map(base, k))) / n * 1e9
    return out


def paralelo():
    out = {}
    with mp.Pool(8) as pool:
        pool.map(p.heavy, range(64))                                 # aquece os processos
        for label, rounds, n, chunk in (("pesada_300_sha256", 300, 20_000, 500), ("leve_identidade", 0, 200_000, 5000)):
            f = (lambda x, r=rounds: p.heavy(x, r)) if False else None
            if rounds:
                serial = best(lambda: [p.heavy(i, rounds) for i in range(n)], 1)
                par = best(lambda: list(pool.imap(p.heavy, range(n), chunksize=chunk)), 1)
            else:
                serial = best(lambda: [abs(i) for i in range(n)], 3)
                par = best(lambda: list(pool.imap(abs, range(n), chunksize=chunk)), 3)
            out[label] = {"serial_ms": serial * 1000, "8_processos_ms": par * 1000, "aceleracao": serial / par}
    return out


def pipe_unix(n=1_000_000):
    with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as f:
        for i in range(n):
            f.write(f"u{i % 50};sku{i % 10};{1 + i % 5};{100 + i % 7}\n")
        path = f.name
    t_py = best(lambda: sum(1 for ln in open(path) if ln.startswith("u7;")), 3)
    t_grep = best(lambda: subprocess.run(["grep", "-c", "^u7;", path], capture_output=True), 3)
    t_pipe = best(lambda: subprocess.run(f"cat {path} | grep '^u7;' | wc -l", shell=True, capture_output=True), 3)
    os.unlink(path)
    return {"n": n, "python_filtro_ms": t_py * 1000, "grep_ms": t_grep * 1000, "cat_grep_wc_ms": t_pipe * 1000}


if __name__ == "__main__":
    R = {"ambiente": {"python": platform.python_version(), "so": platform.platform(), "cpus": os.cpu_count()},
         "tempo": tempo(), "memoria": memoria(), "fronteiras_ns_por_elemento": fronteiras(),
         "paralelo": paralelo(), "unix": pipe_unix()}
    json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps(R, indent=1, ensure_ascii=False))
