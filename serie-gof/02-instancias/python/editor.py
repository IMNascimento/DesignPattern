"""Singleton, Prototype e Flyweight no mesmo domínio: um editor de texto.

Singleton : a configuração do editor existe uma vez.
Prototype : novos documentos nascem de cópias de um modelo caro de montar.
Flyweight : milhares de caracteres compartilham poucos estilos.
"""
from __future__ import annotations

import copy
import functools
import json
import threading
import time
from dataclasses import dataclass, field


# ------------------------------------------------------------------- Singleton
class NaiveSettings:
    """Singleton ingênuo: verifica e cria em dois passos, sem trava."""

    _instance: "NaiveSettings | None" = None
    created = 0

    def __new__(cls):
        if cls._instance is None:
            inst = super().__new__(cls)
            inst._init_slow()
            cls._instance = inst
        return cls._instance

    def _init_slow(self) -> None:
        NaiveSettings.created += 1
        time.sleep(0.002)  # simula ler arquivo ou rede
        self.theme = "claro"
        self.debug = False

    def __init__(self) -> None:
        # armadilha clássica: __init__ roda a cada NaiveSettings(), mesmo com a instância já criada
        self.debug = False


class LockedSettings:
    """Singleton com trava e checagem dupla."""

    _instance: "LockedSettings | None" = None
    _lock = threading.Lock()
    created = 0

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    inst = super().__new__(cls)
                    LockedSettings.created += 1
                    time.sleep(0.002)
                    inst.theme = "claro"
                    inst.debug = False
                    cls._instance = inst
        return cls._instance


class _ModuleSettings:
    def __init__(self) -> None:
        self.theme = "claro"
        self.debug = False


# O jeito idiomático em Python: um módulo é criado uma vez pelo import.
settings = _ModuleSettings()


@functools.cache
def get_settings() -> _ModuleSettings:
    """Singleton preguiçoso: cria na primeira chamada, devolve o mesmo depois."""
    return _ModuleSettings()


def reset_for_tests() -> None:
    settings.theme, settings.debug = "claro", False
    get_settings.cache_clear()


# ------------------------------------------------------------------- Prototype
@dataclass
class Section:
    title: str
    paragraphs: list[str] = field(default_factory=list)


@dataclass
class Document:
    name: str
    sections: list[Section] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    def shallow(self) -> "Document":
        return copy.copy(self)  # compartilha listas e dicionários com o original

    def deep(self) -> "Document":
        return copy.deepcopy(self)

    def clone(self) -> "Document":
        """Clonagem manual: copia só o que é mutável, sem o protocolo genérico."""
        return Document(
            self.name,
            [Section(s.title, list(s.paragraphs)) for s in self.sections],
            dict(self.meta),
        )


def build_template_json(n_sections: int = 200, n_paragraphs: int = 5) -> str:
    data = {
        "name": "modelo",
        "meta": {"autor": "x", "versao": 1},
        "sections": [
            {"title": f"Seção {i}", "paragraphs": [f"texto {i}.{j} " * 8 for j in range(n_paragraphs)]}
            for i in range(n_sections)
        ],
    }
    return json.dumps(data)


def document_from_json(raw: str) -> Document:
    d = json.loads(raw)
    return Document(d["name"], [Section(s["title"], s["paragraphs"]) for s in d["sections"]], d["meta"])


class PrototypeRegistry:
    """Registro de protótipos: nomeia modelos e entrega cópias."""

    def __init__(self) -> None:
        self._items: dict[str, Document] = {}

    def register(self, key: str, proto: Document) -> None:
        self._items[key] = proto

    def create(self, key: str) -> Document:
        return self._items[key].clone()


# ------------------------------------------------------------------- Flyweight
@dataclass(frozen=True, slots=True)
class GlyphStyle:
    """Estado intrínseco: igual para muitos caracteres, por isso compartilhado."""

    font: str
    size: int
    color: str
    bold: bool


@dataclass(slots=True)
class Glyph:
    """Estado extrínseco (char, x, y) mais a referência ao estilo compartilhado."""

    char: str
    x: int
    y: int
    style: GlyphStyle


class StyleFactory:
    """A fábrica de flyweights: devolve sempre o mesmo objeto para os mesmos valores."""

    def __init__(self) -> None:
        self._pool: dict[tuple, GlyphStyle] = {}

    def get(self, font: str, size: int, color: str, bold: bool) -> GlyphStyle:
        key = (font, size, color, bold)
        style = self._pool.get(key)
        if style is None:
            style = self._pool[key] = GlyphStyle(font, size, color, bold)
        return style

    def __len__(self) -> int:
        return len(self._pool)


STYLE_VALUES = [("Inter", 10 + (i % 4) * 2, ("preto", "cinza", "azul")[i % 3], bool(i % 2)) for i in range(12)]


def build_text_naive(n: int) -> list[Glyph]:
    out = []
    for i in range(n):
        font, size, color, bold = STYLE_VALUES[i % len(STYLE_VALUES)]
        out.append(Glyph("a", i % 80, i // 80, GlyphStyle(font, size, color, bold)))
    return out


def build_text_flyweight(n: int, factory: StyleFactory | None = None) -> list[Glyph]:
    factory = factory if factory is not None else StyleFactory()
    out = []
    for i in range(n):
        font, size, color, bold = STYLE_VALUES[i % len(STYLE_VALUES)]
        out.append(Glyph("a", i % 80, i // 80, factory.get(font, size, color, bold)))
    return out


# Cenário em que o Flyweight se paga: o estado intrínseco é pesado (ex.: tabela de métricas da fonte).
@dataclass(frozen=True, slots=True)
class HeavyStyle:
    font: str
    size: int
    metrics: bytes  # 4 KB por estilo


def _metrics(font: str, size: int) -> bytes:
    return bytes((hash((font, size, i)) & 0xFF) for i in range(4096))


class HeavyStyleFactory:
    def __init__(self) -> None:
        self._pool: dict[tuple, HeavyStyle] = {}

    def get(self, font: str, size: int) -> HeavyStyle:
        key = (font, size)
        style = self._pool.get(key)
        if style is None:
            style = self._pool[key] = HeavyStyle(font, size, _metrics(font, size))
        return style


@dataclass(slots=True)
class HeavyGlyph:
    char: str
    x: int
    y: int
    style: HeavyStyle


def build_heavy_naive(n: int) -> list[HeavyGlyph]:
    return [HeavyGlyph("a", i % 80, i // 80, HeavyStyle("Inter", 10 + (i % 4) * 2, _metrics("Inter", 10 + (i % 4) * 2)))
            for i in range(n)]


def build_heavy_flyweight(n: int) -> list[HeavyGlyph]:
    f = HeavyStyleFactory()
    return [HeavyGlyph("a", i % 80, i // 80, f.get("Inter", 10 + (i % 4) * 2)) for i in range(n)]
