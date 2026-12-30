"""Carrega uma versão (n0_v1, n2_v3 ...) como módulo isolado e devolve a função apply_coupon."""
import importlib, sys
from pathlib import Path

ROOT = Path(__file__).parent / "versoes"


def carregar(nome: str):
    pasta = str(ROOT / nome)
    for m in ("cupom", "container", "factory", "interfaces", "repository", "service", "strategies"):
        sys.modules.pop(m, None)
    sys.path.insert(0, pasta)
    try:
        mod = importlib.import_module("cupom" if (ROOT / nome / "cupom.py").exists() else "container")
    finally:
        sys.path.remove(pasta)
    return mod.apply_coupon
