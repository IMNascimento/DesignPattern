"""Por que o WER em lote (BatchedInferencePipeline) ficou pior que o sequencial? Variações sobre 3 conversas."""
import json
import time

import jiwer
import soundfile as sf
from faster_whisper import BatchedInferencePipeline, WhisperModel
from faster_whisper.vad import VadOptions

from asr_bench import carregar_ref
from comum import DADOS, HF_CACHE, SR, normalizar

NOMES = ["conv2_0", "conv3_0", "conv4_0"]
audios = [sf.read(str(DADOS / f"{n}.wav"), dtype="float32")[0] for n in NOMES]
refs = [normalizar(carregar_ref(n)) for n in NOMES]
m = WhisperModel("small", device="cuda", compute_type="float16", download_root=str(HF_CACHE))
b = BatchedInferencePipeline(m)


def medir(rotulo, f):
    t0 = time.perf_counter()
    hips = [normalizar(" ".join(s.text for s in f(x))) or "<vazio>" for x in audios]
    dt = time.perf_counter() - t0
    o = jiwer.process_words(refs, hips)
    r = {"variante": rotulo, "wer": o.wer, "S": o.substitutions, "D": o.deletions, "I": o.insertions, "x_tempo_real": sum(len(a) for a in audios) / SR / dt}
    print(r, flush=True)
    return r


out = []
out.append(medir("sequencial, sem VAD", lambda x: m.transcribe(x, beam_size=1, language="en")[0]))
out.append(medir("lote 8, VAD padrão do lote", lambda x: b.transcribe(x, beam_size=1, batch_size=8, language="en")[0]))
out.append(medir("lote 8, sem timestamps=False", lambda x: b.transcribe(x, beam_size=1, batch_size=8, language="en", without_timestamps=False)[0]))
out.append(medir("lote 8, palavras (word_timestamps)", lambda x: b.transcribe(x, beam_size=1, batch_size=8, language="en", word_timestamps=True)[0]))
for ms in (160, 500, 1000):
    out.append(medir(f"lote 8, VAD com silêncio mínimo {ms} ms", lambda x, ms=ms: b.transcribe(x, beam_size=1, batch_size=8, language="en", vad_parameters=dict(min_silence_duration_ms=ms))[0]))
out.append(medir("lote 8, VAD threshold 0,3", lambda x: b.transcribe(x, beam_size=1, batch_size=8, language="en", vad_parameters=dict(threshold=0.3, min_silence_duration_ms=160))[0]))
out.append(medir("lote 8, sem condicionar no anterior", lambda x: b.transcribe(x, beam_size=1, batch_size=8, language="en", condition_on_previous_text=False)[0]))
json.dump(out, open("parciais/lote_investigar.json", "w"), indent=1, ensure_ascii=False)
