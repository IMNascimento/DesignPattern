"""Paginação por offset contra cursor (keyset), no SQLite."""
from __future__ import annotations

import random
import sqlite3


def make_items_db(path: str, n: int, seed: int = 7) -> sqlite3.Connection:
    """Tabela items(id, score, body). `score` tem muitos empates (0 a 999), de propósito."""
    db = sqlite3.connect(path)
    db.execute("drop table if exists items")
    db.execute("create table items (id integer primary key, score integer, body text)")
    rnd = random.Random(seed)
    db.executemany("insert into items values (?, ?, ?)", ((i, rnd.randrange(1000), "x" * 20) for i in range(1, n + 1)))
    db.execute("create index ix_score_id on items(score, id)")
    db.commit()
    return db


# ---- ordenado por id -----------------------------------------------------------------------------------------------
def page_offset(db, offset: int, size: int) -> list[int]:
    return [r[0] for r in db.execute("select id from items order by id limit ? offset ?", (size, offset))]


def page_keyset(db, after_id: int, size: int) -> list[int]:
    return [r[0] for r in db.execute("select id from items where id > ? order by id limit ?", (after_id, size))]


# ---- ordenado por (score, id): o cursor precisa carregar o desempate ---------------------------------------------------
def page_offset_score(db, offset: int, size: int) -> list[tuple[int, int]]:
    return db.execute("select score, id from items order by score, id limit ? offset ?", (size, offset)).fetchall()


def page_keyset_score(db, after: tuple[int, int], size: int) -> list[tuple[int, int]]:
    return db.execute("select score, id from items where (score, id) > (?, ?) order by score, id limit ?", (*after, size)).fetchall()


# ---- feed do mais novo para o mais antigo, com mudanças entre as páginas -------------------------------------------------------
def feed_db(n: int) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.execute("create table feed (id integer primary key, body text)")
    db.executemany("insert into feed values (?, 'x')", ((i,) for i in range(1, n + 1)))
    return db


def read_feed(db, size: int, mutate, use_cursor: bool) -> list[int]:
    """Lê o feed inteiro (id decrescente), página a página. `mutate(db, page_no)` roda entre uma página e a próxima."""
    seen: list[int] = []
    page_no, last = 0, None
    while True:
        if use_cursor:
            q = db.execute("select id from feed where id < ? order by id desc limit ?", (last if last is not None else 1 << 62, size))
        else:
            q = db.execute("select id from feed order by id desc limit ? offset ?", (size, page_no * size))
        ids = [r[0] for r in q]
        if not ids:
            return seen
        seen += ids
        last = ids[-1]
        page_no += 1
        mutate(db, page_no)


def duplicates_and_missing(seen: list[int], expected: set[int]) -> tuple[int, int]:
    """(ids repetidos, ids do conjunto esperado que nunca apareceram)."""
    return len(seen) - len(set(seen)), len(expected - set(seen))


def insert_new(n: int):
    """Mutação para read_feed: entre uma página e a próxima, chegam `n` itens novos (mais recentes que tudo)."""
    def f(db, page_no):
        base = db.execute("select max(id) from feed").fetchone()[0]
        db.executemany("insert into feed values (?, 'x')", ((base + i + 1,) for i in range(n)))
    return f


def delete_newest(n: int):
    """Mutação para read_feed: o usuário apaga os `n` itens mais novos (que já viu na primeira página)."""
    def f(db, page_no):
        db.execute("delete from feed where id in (select id from feed order by id desc limit ?)", (n,))
    return f
