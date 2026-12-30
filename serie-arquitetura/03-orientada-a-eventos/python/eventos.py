"""Artigo 3 da série de arquitetura: eventos, entrega ao menos uma vez, outbox e idempotência.

Banco: SQLite em memória (uma transação por pedido). Broker: fila em memória com confirmação (ack),
reentrega e fila de mensagens mortas (DLQ), para mostrar as janelas de falha sem depender de infraestrutura.
"""
from __future__ import annotations

import json
import sqlite3
from collections import deque


class Crash(Exception):
    """Simula o processo caindo naquele ponto."""


# ---- Broker: ao menos uma vez ---------------------------------------------------------------------------
class Broker:
    def __init__(self, max_attempts: int = 3) -> None:
        self.queue: deque[dict] = deque()
        self.in_flight: dict[int, dict] = {}
        self.dlq: list[dict] = []
        self.max_attempts = max_attempts
        self._next = 1
        self.published = 0

    def publish(self, body: dict) -> int:
        mid = self._next
        self._next += 1
        self.queue.append({"id": mid, "body": body, "attempts": 0})
        self.published += 1
        return mid

    def receive(self) -> dict | None:
        if not self.queue:
            return None
        m = self.queue.popleft()
        m["attempts"] += 1
        self.in_flight[m["id"]] = m
        return m

    def ack(self, m: dict) -> None:
        self.in_flight.pop(m["id"], None)

    def nack(self, m: dict) -> None:
        """Falha no processamento: reentrega, ou DLQ depois de max_attempts."""
        self.in_flight.pop(m["id"], None)
        if m["attempts"] >= self.max_attempts:
            self.dlq.append(m)
        else:
            self.queue.append(m)

    def redeliver_unacked(self) -> int:
        """O consumidor morreu antes do ack: tudo que estava em voo volta para a fila."""
        n = len(self.in_flight)
        for m in list(self.in_flight.values()):
            self.queue.append(m)
        self.in_flight.clear()
        return n


# ---- Banco da loja -----------------------------------------------------------------------------------------
def new_db(check_same_thread: bool = True) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", isolation_level=None, check_same_thread=check_same_thread)
    db.executescript("""
        create table orders (id integer primary key, status text, version integer default 1);
        create table outbox (seq integer primary key autoincrement, order_id integer, type text, payload text, sent integer default 0);
        create table emails (order_id integer, n integer);
        create table processed (consumer text, event_id text, primary key (consumer, event_id));
        create table stock_moves (order_id integer, qty integer);
    """)
    return db


# ---- 1. Escrita dupla: gravar e publicar são duas operações ---------------------------------------------------
def place_dual_write(db, broker, order_id: int, crash_between: bool = False) -> None:
    """Grava no banco e DEPOIS publica. Se cair no meio, o evento se perde."""
    db.execute("insert into orders (id, status) values (?, 'placed')", (order_id,))
    if crash_between:
        raise Crash("caiu depois do commit e antes de publicar")
    broker.publish({"type": "OrderPlaced", "order_id": order_id})


def place_publish_first(db, broker, order_id: int, crash_between: bool = False) -> None:
    """Publica e DEPOIS grava. Se cair no meio, existe evento para um pedido que não existe."""
    broker.publish({"type": "OrderPlaced", "order_id": order_id})
    if crash_between:
        raise Crash("caiu depois de publicar e antes de gravar")
    db.execute("insert into orders (id, status) values (?, 'placed')", (order_id,))


# ---- 2. Outbox: o evento entra na MESMA transação do pedido -------------------------------------------------------
def place_outbox(db, order_id: int) -> None:
    db.execute("begin")
    try:
        db.execute("insert into orders (id, status) values (?, 'placed')", (order_id,))
        db.execute("insert into outbox (order_id, type, payload) values (?, 'OrderPlaced', ?)",
                   (order_id, json.dumps({"order_id": order_id})))
        db.execute("commit")
    except Exception:
        db.execute("rollback")
        raise


def relay(db, broker, batch: int = 100, crash_after_publish: bool = False) -> int:
    """Lê o outbox, publica e marca como enviado. Se cair entre publicar e marcar, publica de novo depois."""
    rows = db.execute("select seq, order_id, type from outbox where sent = 0 order by seq limit ?", (batch,)).fetchall()
    for seq, order_id, typ in rows:
        broker.publish({"type": typ, "order_id": order_id, "event_id": f"outbox-{seq}"})
        if crash_after_publish:
            raise Crash("caiu depois de publicar e antes de marcar como enviado")
        db.execute("update outbox set sent = 1 where seq = ?", (seq,))
    return len(rows)


# ---- 3. Consumidores: com e sem idempotência ---------------------------------------------------------------------------
def handle_email(db, event: dict, dedup: bool) -> None:
    """Envia o e-mail de confirmação (o efeito é contar quantos foram 'enviados' por pedido)."""
    db.execute("begin")
    try:
        if dedup:
            cur = db.execute("insert or ignore into processed values ('email', ?)", (event["event_id"],))
            if cur.rowcount == 0:                      # já processado: não repete o efeito
                db.execute("commit")
                return
        row = db.execute("select n from emails where order_id = ?", (event["order_id"],)).fetchone()
        if row:
            db.execute("update emails set n = n + 1 where order_id = ?", (event["order_id"],))
        else:
            db.execute("insert into emails values (?, 1)", (event["order_id"],))
        db.execute("commit")
    except Exception:
        db.execute("rollback")
        raise


def consume(db, broker, handler, crash_before_ack: bool = False) -> bool:
    m = broker.receive()
    if m is None:
        return False
    try:
        handler(db, m["body"])
    except Crash:
        raise
    except Exception:
        broker.nack(m)
        return True
    if crash_before_ack:
        raise Crash("caiu depois de processar e antes do ack")
    broker.ack(m)
    return True


def emails_for(db, order_id: int) -> int:
    row = db.execute("select n from emails where order_id = ?", (order_id,)).fetchone()
    return row[0] if row else 0


# ---- 4. Ordem: eventos fora de ordem e versão -----------------------------------------------------------------------------
class StatusProjection:
    """Mantém o último status de cada pedido a partir de eventos que podem chegar fora de ordem."""

    def __init__(self, use_version: bool) -> None:
        self.status: dict[int, str] = {}
        self.version: dict[int, int] = {}
        self._use = use_version

    def apply(self, event: dict) -> None:
        oid = event["order_id"]
        if self._use and event["version"] <= self.version.get(oid, 0):
            return                                   # evento velho: descarta
        self.status[oid] = event["status"]
        self.version[oid] = event["version"]
