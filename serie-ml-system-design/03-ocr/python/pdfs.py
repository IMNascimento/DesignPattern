"""Operacoes de PDF com PyMuPDF: camada de texto, deteccao de pagina digital e rasterizacao."""
import numpy as np
import pymupdf

LIMIAR_CHARS = 20  # pagina com menos caracteres que isso na camada de texto e tratada como escaneada (suposicao declarada)


def texto_camada(pagina) -> str:
    return pagina.get_text("text")


def tem_texto(pagina, limiar: int = LIMIAR_CHARS) -> bool:
    """Decide 'digital' (extrair) ou 'escaneada' (OCR): a camada de texto tem pelo menos `limiar` caracteres nao brancos."""
    return len("".join(pagina.get_text("text").split())) >= limiar


def tem_texto_barato(pagina, limiar: int = LIMIAR_CHARS) -> bool:
    """Variante: so olha os blocos de texto sem montar a string (get_text('blocks'))."""
    n = 0
    for b in pagina.get_text("blocks"):
        if b[6] == 0:  # bloco de texto (1 = imagem)
            n += len("".join(b[4].split()))
            if n >= limiar:
                return True
    return False


def rasterizar(pagina, dpi: int) -> np.ndarray:
    """Pagina -> array RGB uint8 (altura, largura, 3)."""
    pix = pagina.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
