"""Adaptadores dos motores de OCR. Interface: Motor(dispositivo, threads, lote).ler(array_rgb) -> lista de (x0, y0, x1, y1, texto)."""
import os
from pathlib import Path

import numpy as np

MODELOS = Path.home() / ".cache" / "mlsd" / "modelos"
os.environ.setdefault("DOCTR_CACHE_DIR", str(MODELOS / "doctr"))


class Motor:
    nome = ""

    def __init__(self, dispositivo="cpu", threads=1, lote=None):
        self.dispositivo, self.threads, self.lote = dispositivo, threads, lote
        self.conf = None  # confianca media da ultima pagina (0 a 1), sinal de monitoramento

    def ler(self, img: np.ndarray):
        raise NotImplementedError


def _caixa(pontos):
    xs = [p[0] for p in pontos]
    ys = [p[1] for p in pontos]
    return float(min(xs)), float(min(ys)), float(max(xs)), float(max(ys))


class EasyOCR(Motor):
    nome = "easyocr"

    def __init__(self, dispositivo="cpu", threads=1, lote=None):
        super().__init__(dispositivo, threads, lote)
        import easyocr
        import torch
        torch.set_num_threads(threads)
        self.reader = easyocr.Reader(["pt", "en"], gpu=dispositivo == "gpu", verbose=False, model_storage_directory=str(MODELOS / "easyocr"))

    def ler(self, img):
        kw = {"batch_size": self.lote} if self.lote else {}
        r = self.reader.readtext(img, **kw)
        self.conf = float(np.mean([c for _, _, c in r])) if r else 0.0
        return [(*_caixa(b), t) for b, t, _ in r]


class RapidOCR(Motor):
    nome = "rapidocr"
    usar_cls = True  # classificador de orientacao (0 ou 180 graus) por linha

    def __init__(self, dispositivo="cpu", threads=1, lote=None):
        super().__init__(dispositivo, threads, lote)
        from rapidocr_onnxruntime import RapidOCR as R
        # os parametros globais sobrescrevem os de cada modulo (utils/parse_parameters.py, update_global_to_module)
        kw = {"intra_op_num_threads": threads, "inter_op_num_threads": 1}
        if not self.usar_cls:
            kw["use_cls"] = False
        if dispositivo == "gpu":
            import onnxruntime
            onnxruntime.preload_dlls()  # sem isso o ONNX cai em silencio para CPU
            kw.update(det_use_cuda=True, cls_use_cuda=True, rec_use_cuda=True)
        if lote:
            kw["rec_batch_num"] = lote
        self.r = R(**kw)
        if dispositivo == "gpu":
            provs = [self.r.text_det.infer.session.get_providers(), self.r.text_rec.session.session.get_providers()]
            assert all(p[0] == "CUDAExecutionProvider" for p in provs), f"RapidOCR sem CUDA: {provs}"

    def ler(self, img):
        res, _ = self.r(img[:, :, ::-1])  # RapidOCR espera BGR (padrao OpenCV)
        res = res or []
        self.conf = float(np.mean([float(c) for _, _, c in res])) if res else 0.0
        return [(*_caixa(b), t) for b, t, _ in res]


class RapidOCRSemCls(RapidOCR):
    """Mesma coisa sem o classificador de orientacao de linha: em texto denso e pequeno ele virou linhas de cabeca para baixo."""
    nome = "rapidocr_semcls"
    usar_cls = False


class DocTR(Motor):
    nome = "doctr"

    def __init__(self, dispositivo="cpu", threads=1, lote=None):
        super().__init__(dispositivo, threads, lote)
        import torch
        torch.set_num_threads(threads)
        from doctr.models import ocr_predictor
        self.p = ocr_predictor(pretrained=True)
        if dispositivo == "gpu":
            self.p = self.p.cuda()

    def ler(self, img):
        h, w = img.shape[:2]
        out = self.p([img]).pages[0]
        caixas, cs = [], []
        for bl in out.blocks:
            for ln in bl.lines:
                (x0, y0), (x1, y1) = ln.geometry
                caixas.append((x0 * w, y0 * h, x1 * w, y1 * h, " ".join(wd.value for wd in ln.words)))
                cs += [wd.confidence for wd in ln.words]
        self.conf = float(np.mean(cs)) if cs else 0.0
        return caixas


MOTORES = {"easyocr": EasyOCR, "rapidocr": RapidOCR, "rapidocr_semcls": RapidOCRSemCls, "doctr": DocTR}
