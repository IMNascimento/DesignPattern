"""Consolida as medições em resultados.json e calcula as capacidades usadas no dimensionamento.

Ordem de execução (cada passo sob a trava global; ver o README do artigo):
  python dados.py                      # conversas, lote, áudio longo, vídeos
  python matriz_asr.py A|B|C           # ASR: modelos x precisão x beam x lote x CPU
  bash parciais/diar_eval.sh           # diarização
  python extracao_bench.py             # ffmpeg e VAD
  python pipeline_bench.py ...         # fim a fim
  python vazao.py ...                  # workers, filas, escala
  python medir.py                      # este arquivo: junta tudo
"""
import json
from pathlib import Path

from comum import AQUI, DADOS, RESULTADOS, maquina, nvidia, salvar

P = AQUI / "parciais"


def jsonl(nome: str) -> list[dict]:
    f = P / nome
    return [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []


def main():
    salvar("maquina", maquina())
    man = json.loads((DADOS / "manifesto.json").read_text())
    arqs = [m for m in man if "duracao_s" in m]
    salvar("dados", {
        "arquivos": [{"nome": m["nome"], "duracao_s": m["duracao_s"], "locutores": m["locutores"]} for m in arqs],
        "avaliacao_min": sum(m["duracao_s"] for m in arqs if m["nome"].startswith("conv")) / 60,
        "lote_min": sum(m["duracao_s"] for m in arqs if m["nome"].startswith("lote")) / 60,
        "longo_h": sum(m["duracao_s"] for m in arqs if m["nome"] == "longo") / 3600,
    })
    salvar("asr", jsonl("asr.jsonl"))
    salvar("diarizacao_dev", jsonl("diar_dev.jsonl"))
    salvar("diarizacao", jsonl("diar_eval.jsonl"))
    salvar("diarizacao_threads", jsonl("diar_threads.jsonl"))
    salvar("diarizacao_threads_s25", jsonl("diar_threads_s25.jsonl"))
    salvar("diarizacao_shift", jsonl("diar_shift.jsonl"))
    salvar("pipeline", jsonl("pipeline.jsonl"))
    for chave, arq in (("lote_investigacao", "lote_investigar.json"), ("lote_por_arquivo", "lote_investigar2.json"), ("robustez", "robustez.json")):
        if (P / arq).exists():
            salvar(chave, json.loads((P / arq).read_text()))
    salvar("carga_ts", jsonl("carga_ts.jsonl"))
    salvar("idle", {"gpu_memoria_ociosa_mib": nvidia("memory.used")[0]})
    if (P / "extracao.json").exists():
        salvar("extracao", json.loads((P / "extracao.json").read_text()))
    vz = jsonl("vazao.jsonl")
    salvar("vazao", vz)
    salvar("longo", jsonl("longo.jsonl"))
    # capacidade por servidor (a máquina de referência) = melhor vazão MEDIDA por papel
    cap = {}
    sh = lambda r: r["config"].get("diar_shift", 0.1)  # execuções antigas não gravavam o campo: eram 0,1
    for chave, filtro in {
        "so_asr_gpu": lambda r: r["modo"] == "asr" and r["config"]["device"] == "cuda",
        "pipeline_completo": lambda r: r["modo"] in ("completo", "separado") and r["config"]["device"] == "cuda" and sh(r) == 0.25,
        "pipeline_completo_shift01": lambda r: r["modo"] in ("completo", "separado") and r["config"]["device"] == "cuda" and sh(r) == 0.1,
        "so_diar_cpu": lambda r: r["modo"] == "diar" and sh(r) == 0.25,
        "so_diar_cpu_shift01": lambda r: r["modo"] == "diar" and sh(r) == 0.1,
        "so_cpu_asr_small": lambda r: r["config"]["device"] == "cpu" and r["modo"] == "asr",
    }.items():
        cand = [r for r in vz if filtro(r) and "erro" not in r and r.get("falhas", 1) == 0]
        if cand:
            m = max(cand, key=lambda r: r["horas_audio_por_hora"])
            cap[chave] = {"horas_audio_por_hora": m["horas_audio_por_hora"], "rotulo": m["rotulo"], "modo": m["modo"], "n_asr": m["n_asr"],
                          "n_diar": m["n_diar"], "config": m["config"], "rss_total_pico_mb": m["rss_total_pico_mb"],
                          "gpu": m.get("gpu")}
    salvar("capacidade", cap)
    import dimensionar

    salvar("dimensionamento", dimensionar.calcular({"capacidade": cap}))
    print(RESULTADOS, "atualizado;", {k: round(v["horas_audio_por_hora"], 1) for k, v in cap.items()})


if __name__ == "__main__":
    main()
