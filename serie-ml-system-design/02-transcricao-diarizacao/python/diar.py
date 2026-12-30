"""Diarização com sherpa-onnx (pyannote-segmentation-3.0 + embedding 3D-Speaker ERes2Net)."""
from __future__ import annotations

import sherpa_onnx as so

from comum import EMB_ONNX, SEG_DIR, SR, Segmento

SEG_MODEL = SEG_DIR / "sherpa-onnx-pyannote-segmentation-3-0" / "model.onnx"
SEG_INT8 = SEG_DIR / "sherpa-onnx-pyannote-segmentation-3-0" / "model.int8.onnx"


def criar(threads: int = 4, num_clusters: int = -1, limiar: float = 0.5, provider: str = "cpu",
          int8: bool = False, min_on: float = 0.3, min_off: float = 0.5, shift: float = 0.1):
    """Cria o diarizador. ``num_clusters=-1`` estima o número de locutores pelo ``limiar``."""
    cfg = so.OfflineSpeakerDiarizationConfig(
        segmentation=so.OfflineSpeakerSegmentationModelConfig(
            pyannote=so.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(SEG_INT8 if int8 else SEG_MODEL), window_shift_ratio=shift),
            num_threads=threads, provider=provider),
        embedding=so.SpeakerEmbeddingExtractorConfig(model=str(EMB_ONNX), num_threads=threads, provider=provider),
        clustering=so.FastClusteringConfig(num_clusters=num_clusters, threshold=limiar),
        min_duration_on=min_on, min_duration_off=min_off)
    if not cfg.validate():
        raise RuntimeError("configuração de diarização inválida")
    return so.OfflineSpeakerDiarization(cfg)


def diarizar(sd, audio) -> list[Segmento]:
    """``audio``: float32 mono a 16 kHz. Devolve (início, fim, 'S<k>')."""
    assert sd.sample_rate == SR
    r = sd.process(audio).sort_by_start_time()
    return [(s.start, s.end, f"S{s.speaker}") for s in r]
