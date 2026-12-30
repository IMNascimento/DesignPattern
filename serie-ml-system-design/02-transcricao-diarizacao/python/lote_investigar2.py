"""WER por arquivo, sequencial contra lote, para achar onde o lote apaga palavras (modelo small)."""
import json

import jiwer
import soundfile as sf
from faster_whisper import BatchedInferencePipeline, WhisperModel

from asr_bench import CONJUNTOS, carregar_ref
from comum import DADOS, HF_CACHE, SR, normalizar

m = WhisperModel("small", device="cuda", compute_type="float16", download_root=str(HF_CACHE))
b = BatchedInferencePipeline(m)
out = []
for n in CONJUNTOS["eval"]:
    x = sf.read(str(DADOS / f"{n}.wav"), dtype="float32")[0]
    ref = normalizar(carregar_ref(n))
    seq = normalizar(" ".join(s.text for s in m.transcribe(x, beam_size=1, language="en")[0]))
    segs, _ = b.transcribe(x, beam_size=1, batch_size=8, language="en")
    segs = list(segs)
    lot = normalizar(" ".join(s.text for s in segs))
    os_, ol = jiwer.process_words(ref, seq), jiwer.process_words(ref, lot)
    r = {"arquivo": n, "wer_seq": os_.wer, "wer_lote": ol.wer, "D_seq": os_.deletions, "D_lote": ol.deletions,
         "segmentos_lote": len(segs), "dur_max_segmento_lote_s": max(s.end - s.start for s in segs)}
    # trechos apagados no lote (palavras de referência com operação 'delete')
    rw = ref.split()
    dels = []
    for al in ol.alignments[0]:
        if al.type == "delete":
            dels.append(" ".join(rw[al.ref_start_idx:al.ref_end_idx]))
    r["apagados_lote"] = dels[:8]
    out.append(r)
    print(r, flush=True)
json.dump(out, open("parciais/lote_investigar2.json", "w"), indent=1, ensure_ascii=False)
