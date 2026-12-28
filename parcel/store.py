"""Transactions hold a short write lock only while committing local business state."""

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path


class Records:
    def __init__(self, conn, postgres):
        self.conn = conn
        self.postgres = postgres

    def query(self, sql, args=()):
        if self.postgres:
            sql = sql.replace("?", "%s")
        return self.conn.execute(sql, args)

    def get(self, kind, key):
        row = self.query(
            "SELECT body FROM pp_records WHERE kind=? AND id=?", (kind, key)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, kind, key, value):
        self.query(
            """INSERT INTO pp_records(kind,id,body) VALUES(?,?,?)
                    ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body""",
            (kind, key, json.dumps(value, ensure_ascii=False)),
        )

    def all(self, kind):
        rows = self.query(
            "SELECT body FROM pp_records WHERE kind=? ORDER BY id", (kind,)
        )
        return [json.loads(row[0]) for row in rows]


class Store:
    def __init__(self, path=None):
        self.url = os.getenv("DATABASE_URL") if path is None else None
        name = "parcel.db" if os.getenv("MEKO_DATAPACK_ID") else "local.db"
        self.path = Path(path) if path else Path("state") / name
        if not self.url:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction(init=True) as data:
            data.query("""CREATE TABLE IF NOT EXISTS pp_records (
                       kind TEXT NOT NULL, id TEXT NOT NULL, body TEXT NOT NULL,
                       PRIMARY KEY (kind,id))""")
            data.query("""INSERT INTO pp_records VALUES ('control','lock','{}')
                       ON CONFLICT(kind,id) DO NOTHING""")

    @contextmanager
    def transaction(self, write=False, init=False):
        if self.url:
            import psycopg

            conn = psycopg.connect(self.url, connect_timeout=10)
        else:
            conn = sqlite3.connect(self.path, timeout=15)
        try:
            if not self.url:
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            elif write and not init:
                conn.execute(
                    "SELECT id FROM pp_records WHERE kind='control' AND id='lock' FOR UPDATE"
                )
            yield Records(conn, bool(self.url))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
