"""Medições do artigo 6 (overengineering). Rode: python3 medir.py  (gera resultados.json)"""
import ast, difflib, json, platform, subprocess, sys, timeit
from pathlib import Path

from carregar import ROOT, carregar

NIVEIS = {"n0": "funcao", "n1": "dados_e_tabela", "n2": "camadas_de_livro"}


def codigo(pasta: Path):
    return sorted(pasta.glob("*.py"))


def loc(path: Path) -> int:
    return len([l for l in path.read_text().split("\n") if l.strip() and not l.strip().startswith("#")])


def estrutura(versao: str):
    arqs = codigo(ROOT / versao)
    classes = funcoes = 0
    for a in arqs:
        tree = ast.parse(a.read_text())
        classes += sum(isinstance(n, ast.ClassDef) for n in ast.walk(tree))
        funcoes += sum(isinstance(n, (ast.FunctionDef, ast.Lambda)) for n in ast.walk(tree))
    return {"arquivos": len(arqs), "linhas": sum(loc(a) for a in arqs), "classes": classes, "funcoes_e_lambdas": funcoes}


def caminho_da_chamada(versao: str):
    f = carregar(versao)
    raiz = str(ROOT / versao)
    depth, max_depth, files, calls = 0, 0, set(), 0

    def prof(frame, event, arg):
        nonlocal depth, max_depth, calls
        if event == "call" and frame.f_code.co_filename.startswith(raiz):
            depth += 1
            calls += 1
            max_depth = max(max_depth, depth)
            files.add(Path(frame.f_code.co_filename).name)
        elif event == "return" and frame.f_code.co_filename.startswith(raiz):
            depth -= 1

    sys.setprofile(prof)
    f(10000, "MENOS5")
    sys.setprofile(None)
    return {"arquivos_percorridos": len(files), "chamadas_de_funcao": calls, "profundidade_maxima": max_depth}


def tempo_ns(versao: str) -> float:
    f = carregar(versao)
    return min(timeit.timeit(lambda: f(10000, "MENOS5"), number=200_000) / 200_000 * 1e9 for _ in range(7))


def import_ms(versao: str) -> float:
    pasta = ROOT / versao
    mod = "cupom" if (pasta / "cupom.py").exists() else "container"
    code = f"import sys,time; sys.path.insert(0, r'{pasta}'); t=time.perf_counter(); import {mod}; print((time.perf_counter()-t)*1000)"
    return min(float(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout) for _ in range(7))


def mudanca(antes: str, depois: str):
    a, d = {p.name: p.read_text().split("\n") for p in codigo(ROOT / antes)}, {p.name: p.read_text().split("\n") for p in codigo(ROOT / depois)}
    tocados = adicionadas = removidas = 0
    for nome in sorted(set(a) | set(d)):
        diff = list(difflib.unified_diff(a.get(nome, []), d.get(nome, []), lineterm="", n=0))
        add = sum(1 for l in diff if l.startswith("+") and not l.startswith("+++"))
        rem = sum(1 for l in diff if l.startswith("-") and not l.startswith("---"))
        if add or rem:
            tocados += 1
            adicionadas += add
            removidas += rem
    return {"arquivos_tocados": tocados, "linhas_adicionadas": adicionadas, "linhas_removidas": removidas}


R = {"ambiente": {"python": platform.python_version(), "so": platform.platform()}, "niveis": {}}
for n, nome in NIVEIS.items():
    R["niveis"][n] = {"nome": nome, "estrutura": estrutura(f"{n}_v1"), "caminho": caminho_da_chamada(f"{n}_v1"),
                      "ns_por_chamada": tempo_ns(f"{n}_v1"), "import_ms": import_ms(f"{n}_v1"),
                      "mudanca_1_novo_tipo": mudanca(f"{n}_v1", f"{n}_v2"), "mudanca_2_uso_unico": mudanca(f"{n}_v2", f"{n}_v3"), "mudanca_3_persistir_usos": mudanca(f"{n}_v3", f"{n}_v4"),
                      "linhas_apos_as_duas_mudancas": estrutura(f"{n}_v3")["linhas"], "arquivos_apos": estrutura(f"{n}_v3")["arquivos"],
                      "linhas_apos_as_tres_mudancas": estrutura(f"{n}_v4")["linhas"], "arquivos_apos_as_tres_mudancas": estrutura(f"{n}_v4")["arquivos"]}
_c = "import time; t=time.perf_counter(); import dataclasses; print((time.perf_counter()-t)*1000)"
R["import_dataclasses_ms"] = min(float(subprocess.run([sys.executable, "-c", _c], capture_output=True, text=True).stdout) for _ in range(7))
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
