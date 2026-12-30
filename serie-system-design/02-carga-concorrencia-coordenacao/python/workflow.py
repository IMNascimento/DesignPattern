"""Processos de vários passos com estado durável (a ideia por trás de motores de workflow).

Cada passo é gravado depois de concluído; depois de uma queda, o fluxo continua do próximo passo, sem repetir os anteriores.
"""
from __future__ import annotations

import json
import sqlite3


class Crash(Exception):
    pass


class DurableWorkflow:
    def __init__(self, db: sqlite3.Connection, steps: list) -> None:
        self._db, self._steps = db, steps
        db.execute("create table if not exists wf (id text primary key, next_step integer not null, state text not null, status text not null)")

    def start(self, wf_id: str, state: dict) -> None:
        self._db.execute("insert or ignore into wf values (?, 0, ?, 'running')", (wf_id, json.dumps(state)))
        self._db.commit()

    def run(self, wf_id: str, crash_after_step: int | None = None, crash_before_record: int | None = None) -> dict:
        nxt, state, status = self._db.execute("select next_step, state, status from wf where id = ?", (wf_id,)).fetchone()
        state = json.loads(state)
        if status == "done":
            return state
        for i in range(nxt, len(self._steps)):
            name, fn = self._steps[i]
            state = fn(state) or state
            if crash_before_record == i:
                raise Crash(f"caiu depois do efeito do passo {name} e antes de gravá-lo")
            self._db.execute("update wf set next_step = ?, state = ? where id = ?", (i + 1, json.dumps(state), wf_id))
            self._db.commit()                                  # o passo só conta depois de gravado
            if crash_after_step == i:
                raise Crash(f"caiu depois do passo {name}")
        self._db.execute("update wf set status = 'done' where id = ?", (wf_id,))
        self._db.commit()
        return state
