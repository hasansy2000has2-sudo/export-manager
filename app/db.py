import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .schema import ENTITIES

SQL_TYPES = {"money": "INTEGER", "ref": "INTEGER", "bool": "INTEGER"}


def path():
    return os.environ.get("EXPORT_DB", str(Path(__file__).parent.parent / "data" / "export.db"))


def connect():
    # Autocommit; writes go through tx(). check_same_thread is off because FastAPI may
    # open and close a request's connection on different pool threads.
    con = sqlite3.connect(path(), isolation_level=None, check_same_thread=False, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


@contextmanager
def tx(con):
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
    except BaseException:
        con.execute("ROLLBACK")
        raise
    con.execute("COMMIT")


def init():
    Path(path()).parent.mkdir(parents=True, exist_ok=True)
    con = connect()
    con.execute("PRAGMA journal_mode=WAL")
    for name, ent in ENTITIES.items():
        con.execute(f"""CREATE TABLE IF NOT EXISTS {name}
            (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL DEFAULT (datetime('now')))""")
        have = {r["name"] for r in con.execute(f"PRAGMA table_info({name})")}
        for col, spec in ent["fields"].items():
            if col not in have:  # a field added to schema.py later is added to existing databases
                con.execute(f"ALTER TABLE {name} ADD COLUMN {col} {SQL_TYPES.get(spec['type'], 'TEXT')}")
            if spec.get("unique"):
                con.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS ux_{name}_{col} ON {name}({col})")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, employee_id INTEGER NOT NULL
        REFERENCES employees(id) ON DELETE CASCADE, expires_at INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS proposals(
        id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL DEFAULT (datetime('now')),
        requested_by INTEGER, action TEXT NOT NULL, entity TEXT NOT NULL, record_id INTEGER,
        data TEXT NOT NULL, before TEXT NOT NULL, reason TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending', decided_by INTEGER, decided_at TEXT,
        decision_note TEXT, result_id INTEGER);
    CREATE TABLE IF NOT EXISTS audit(
        id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL DEFAULT (datetime('now')),
        employee_id INTEGER, proposal_id INTEGER, action TEXT NOT NULL, entity TEXT NOT NULL,
        record_id INTEGER, changes TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS conversations(
        id INTEGER PRIMARY KEY AUTOINCREMENT, employee_id INTEGER NOT NULL, created_at TEXT NOT NULL
        DEFAULT (datetime('now')), messages TEXT NOT NULL DEFAULT '[]', transcript TEXT NOT NULL DEFAULT '[]');
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS reports(
        id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL DEFAULT (datetime('now')),
        body TEXT NOT NULL);
    """)
    con.close()
