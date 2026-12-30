"""Padrão 6 de system design: contenção (várias requisições disputando o mesmo item).

O item é o último lote de ingressos. Cinco estratégias, com threads de verdade e SQLite em arquivo.
"""
from __future__ import annotations

import sqlite3
import threading
import time

LATENCIA_DO_BANCO_S = 0.0005     # emula a ida e volta entre ler e escrever (num banco remoto seria maior)


def open_db(path: str, stock: int) -> None:
    db = sqlite3.connect(path)
    db.execute("drop table if exists tickets")
    db.execute("create table tickets (id integer primary key, stock integer not null, version integer not null default 0)")
    db.execute("insert into tickets values (1, ?, 0)", (stock,))
    db.execute("drop table if exists reservations")
    db.execute("create table reservations (user text, expires_at real, confirmed integer default 0)")
    db.commit()
    db.close()


def conn(path: str) -> sqlite3.Connection:
    return sqlite3.connect(path, timeout=60, isolation_level=None)


def stock_of(path: str) -> int:
    c = conn(path)
    n = c.execute("select stock from tickets where id = 1").fetchone()[0]
    c.close()
    return n


# ---- 1. Ingênua: lê, decide, escreve em comandos separados ----------------------------------------------------------------------
def buy_naive(c: sqlite3.Connection) -> bool:
    stock = c.execute("select stock from tickets where id = 1").fetchone()[0]
    if stock <= 0:
        return False
    time.sleep(LATENCIA_DO_BANCO_S)
    c.execute("update tickets set stock = ? where id = 1", (stock - 1,))
    return True


# ---- 2. Pessimista: toma o bloqueio de escrita antes de ler ---------------------------------------------------------------------------
def buy_pessimistic(c: sqlite3.Connection) -> bool:
    c.execute("begin immediate")                    # SQLite: bloqueio de escrita; em Postgres seria SELECT ... FOR UPDATE
    try:
        stock = c.execute("select stock from tickets where id = 1").fetchone()[0]
        if stock <= 0:
            c.execute("rollback")
            return False
        time.sleep(LATENCIA_DO_BANCO_S)
        c.execute("update tickets set stock = stock - 1 where id = 1")
        c.execute("commit")
        return True
    except Exception:
        c.execute("rollback")
        raise


# ---- 3. Atualização atômica: a condição vai dentro do UPDATE ------------------------------------------------------------------------
def buy_atomic(c: sqlite3.Connection) -> bool:
    cur = c.execute("update tickets set stock = stock - 1 where id = 1 and stock > 0")
    return cur.rowcount == 1


# ---- 4. Otimista: versão + nova tentativa ----------------------------------------------------------------------------------------------------
def buy_optimistic(c: sqlite3.Connection, retries: list) -> bool:
    while True:
        stock, version = c.execute("select stock, version from tickets where id = 1").fetchone()
        if stock <= 0:
            return False
        time.sleep(LATENCIA_DO_BANCO_S)
        cur = c.execute("update tickets set stock = stock - 1, version = version + 1 where id = 1 and version = ?", (version,))
        if cur.rowcount == 1:
            return True
        retries.append(1)                            # alguém mudou entre a leitura e a escrita: tenta de novo


# ---- 5. Reserva com prazo -----------------------------------------------------------------------------------------------------------------------
def reserve(c: sqlite3.Connection, user: str, now: float, ttl_s: float) -> bool:
    c.execute("begin immediate")
    cur = c.execute("update tickets set stock = stock - 1 where id = 1 and stock > 0")
    if cur.rowcount == 1:
        c.execute("insert into reservations values (?, ?, 0)", (user, now + ttl_s))
    c.execute("commit")
    return cur.rowcount == 1


def confirm(c: sqlite3.Connection, user: str, now: float) -> bool:
    cur = c.execute("update reservations set confirmed = 1 where user = ? and confirmed = 0 and expires_at > ?", (user, now))
    return cur.rowcount == 1


def release_expired(c: sqlite3.Connection, now: float) -> int:
    c.execute("begin immediate")
    n = c.execute("select count(*) from reservations where confirmed = 0 and expires_at <= ?", (now,)).fetchone()[0]
    c.execute("delete from reservations where confirmed = 0 and expires_at <= ?", (now,))
    c.execute("update tickets set stock = stock + ? where id = 1", (n,))
    c.execute("commit")
    return n


# ---- campo de provas --------------------------------------------------------------------------------------------------------------------------------
def run_buyers(path: str, strategy: str, n_threads: int, attempts_each: int) -> dict:
    sold, retries = [0], []
    lock = threading.Lock()

    def buyer():
        c = conn(path)
        for _ in range(attempts_each):
            if strategy == "naive":
                ok = buy_naive(c)
            elif strategy == "pessimistic":
                ok = buy_pessimistic(c)
            elif strategy == "atomic":
                ok = buy_atomic(c)
            else:
                ok = buy_optimistic(c, retries)
            if ok:
                with lock:
                    sold[0] += 1
        c.close()

    ts = [threading.Thread(target=buyer) for _ in range(n_threads)]
    t0 = time.perf_counter()
    [t.start() for t in ts]
    [t.join() for t in ts]
    return {"sold": sold[0], "seconds": time.perf_counter() - t0, "retries": len(retries), "stock_left": stock_of(path)}
