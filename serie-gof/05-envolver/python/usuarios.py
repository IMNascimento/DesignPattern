"""Decorator e Proxy no mesmo domínio: um repositório de usuários.

Decorator: acrescenta comportamento (log, cache, retry) embrulhando um objeto com a mesma interface.
Proxy    : controla o acesso ao objeto (criação preguiçosa, permissão) com a mesma interface.
"""
from __future__ import annotations

import functools
from typing import Callable, Protocol


def work(n: int = 3000) -> int:
    """Trabalho de CPU determinístico, para simular uma consulta lenta."""
    return sum(range(n))


class UserRepo(Protocol):
    def get(self, user_id: int) -> dict: ...


class SlowRepo:
    """O objeto real: cada consulta custa trabalho e conta quantas vezes foi chamado."""

    def __init__(self, work_n: int = 3000) -> None:
        self.calls = 0
        self.work_n = work_n

    def get(self, user_id: int) -> dict:
        self.calls += 1
        work(self.work_n)
        return {"id": user_id, "name": f"user{user_id}"}


class FlakyRepo:
    """Falha nas primeiras `fail_times` chamadas, depois funciona."""

    def __init__(self, fail_times: int) -> None:
        self.fail_times, self.calls = fail_times, 0

    def get(self, user_id: int) -> dict:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise ConnectionError("falha transitória")
        return {"id": user_id, "name": f"user{user_id}"}


# -------------------------------------------------------------------- Decorator
class LoggingRepo:
    def __init__(self, inner: UserRepo, log: list[str]) -> None:
        self.inner, self.log = inner, log

    def get(self, user_id: int) -> dict:
        self.log.append(f"get({user_id})")
        return self.inner.get(user_id)


class CachingRepo:
    def __init__(self, inner: UserRepo) -> None:
        self.inner, self._cache = inner, {}

    def get(self, user_id: int) -> dict:
        if user_id not in self._cache:
            self._cache[user_id] = self.inner.get(user_id)
        return self._cache[user_id]


class RetryRepo:
    def __init__(self, inner: UserRepo, attempts: int = 3) -> None:
        self.inner, self.attempts = inner, attempts

    def get(self, user_id: int) -> dict:
        for i in range(self.attempts):
            try:
                return self.inner.get(user_id)
            except ConnectionError:
                if i == self.attempts - 1:
                    raise
        raise AssertionError("inalcançável")


# Em Python, o decorator de função é a forma idiomática do mesmo padrão.
def cached(fn: Callable) -> Callable:
    store: dict = {}

    @functools.wraps(fn)
    def wrapper(*args):
        if args not in store:
            store[args] = fn(*args)
        return store[args]

    return wrapper


def cached_without_wraps(fn: Callable) -> Callable:
    store: dict = {}

    def wrapper(*args):
        if args not in store:
            store[args] = fn(*args)
        return store[args]

    return wrapper


def passthrough(fn: Callable) -> Callable:
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        return fn(*args, **kwargs)

    return wrapper


def passthrough_explicit(fn: Callable) -> Callable:
    """Mesmo repasse, mas com o parâmetro explícito em vez de *args/**kwargs."""

    @functools.wraps(fn)
    def wrapper(x):
        return fn(x)

    return wrapper


# ------------------------------------------------------------------------ Proxy
class BigIndex:
    """Um objeto caro de criar: monta um índice grande na inicialização."""

    built = 0

    def __init__(self, size: int = 200_000) -> None:
        BigIndex.built += 1
        self.data = {i: i * 2 for i in range(size)}

    def lookup(self, key: int) -> int:
        return self.data[key]


class LazyProxy:
    """Proxy virtual: só cria o objeto real no primeiro uso."""

    def __init__(self, factory: Callable[[], object]) -> None:
        object.__setattr__(self, "_factory", factory)
        object.__setattr__(self, "_real", None)

    def _get(self):
        real = object.__getattribute__(self, "_real")
        if real is None:
            real = object.__getattribute__(self, "_factory")()
            object.__setattr__(self, "_real", real)
        return real

    def __getattr__(self, name: str):
        return getattr(self._get(), name)


class LazyProxyWithClass(LazyProxy):
    """Como o LazyObject do Django: `__class__` devolve a classe real, e isinstance funciona."""

    @property
    def __class__(self):  # type: ignore[override]
        return self._get().__class__


class ProtectedRepo:
    """Proxy de proteção: checa o papel antes de repassar."""

    def __init__(self, inner: UserRepo, role: str) -> None:
        self.inner, self.role = inner, role

    def get(self, user_id: int) -> dict:
        if self.role not in ("admin", "support"):
            raise PermissionError(f"o papel {self.role!r} não pode consultar usuários")
        return self.inner.get(user_id)
