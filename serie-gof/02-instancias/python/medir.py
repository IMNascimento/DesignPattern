"""Medições do artigo 2. Rode: python3 medir.py  (gera resultados.json)"""
import copy, gc, json, platform, threading, timeit, tracemalloc

import editor as e


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def singleton_access():
    e.NaiveSettings._instance = None
    e.NaiveSettings()
    e.LockedSettings._instance = None
    e.LockedSettings()
    e.get_settings()
    s = e.settings
    out = {
        "modulo_atributo": ns(lambda: e.settings, 500_000),
        "functools_cache": ns(e.get_settings, 500_000),
        "new_ingenuo": ns(e.NaiveSettings, 200_000),
        "new_com_trava": ns(e.LockedSettings, 200_000),
        "criar_objeto_comum": ns(e._ModuleSettings, 500_000),
    }
    return out


def singleton_race(trials=20, n_threads=16):
    res = {}
    for name, cls in (("ingenuo", e.NaiveSettings), ("com_trava", e.LockedSettings)):
        counts = []
        for _ in range(trials):
            cls._instance = None
            cls.created = 0
            barrier = threading.Barrier(n_threads)

            def work():
                barrier.wait()
                cls()

            ts = [threading.Thread(target=work) for _ in range(n_threads)]
            [t.start() for t in ts]
            [t.join() for t in ts]
            counts.append(cls.created)
        res[name] = {"inicializacoes_por_tentativa": counts, "media": sum(counts) / len(counts), "max": max(counts)}
    res["threads"], res["tentativas"] = n_threads, trials
    return res


def prototype():
    raw = e.build_template_json(200, 5)
    proto = e.document_from_json(raw)
    out = {"tamanho_json_bytes": len(raw)}
    out["parse_json_us"] = ns(lambda: e.document_from_json(raw), 200, 7) / 1000
    out["shallow_us"] = ns(proto.shallow, 20000, 7) / 1000
    out["deepcopy_us"] = ns(proto.deep, 200, 7) / 1000
    out["clone_manual_us"] = ns(proto.clone, 2000, 7) / 1000
    return out


def flyweight(n_values=(10_000, 100_000, 400_000)):
    out = []
    for n in n_values:
        row = {"n": n}
        for name, fn in (("ingenuo", e.build_text_naive), ("flyweight", e.build_text_flyweight)):
            gc.collect()
            tracemalloc.start()
            data = fn(n)
            cur, _ = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            row[f"{name}_MB"] = cur / 1e6
            del data
            gc.collect()
            row[f"{name}_ms"] = min(timeit.timeit(lambda: fn(n), number=1) for _ in range(5)) * 1000
        out.append(row)
    f = e.StyleFactory()
    f.get("Inter", 10, "preto", False)
    out_lookup = {
        "get_existente_ns": ns(lambda: f.get("Inter", 10, "preto", False), 500_000),
        "criar_estilo_ns": ns(lambda: e.GlyphStyle("Inter", 10, "preto", False), 500_000),
    }
    heavy = []
    for n in (1_000, 5_000):
        row = {"n": n}
        for name, fn in (("ingenuo", e.build_heavy_naive), ("flyweight", e.build_heavy_flyweight)):
            gc.collect()
            tracemalloc.start()
            data = fn(n)
            cur, _ = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            row[f"{name}_MB"] = cur / 1e6
            del data
            gc.collect()
            row[f"{name}_ms"] = min(timeit.timeit(lambda: fn(n), number=1) for _ in range(3)) * 1000
        heavy.append(row)
    return {"escala": out, "pesado": heavy, **out_lookup}


if __name__ == "__main__":
    r = {"python": platform.python_version(), "so": platform.platform(),
         "singleton_acesso_ns": singleton_access(), "singleton_corrida": singleton_race(),
         "prototype": prototype(), "flyweight": flyweight()}
    json.dump(r, open("resultados.json", "w"), indent=2, ensure_ascii=False)
    print(json.dumps(r, indent=2, ensure_ascii=False))
