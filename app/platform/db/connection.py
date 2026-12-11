"""Fábrica de conexões SQLite (WAL + busy_timeout, uma transação por conexão)."""

import sqlite3


def connect(db_path: str):
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn
