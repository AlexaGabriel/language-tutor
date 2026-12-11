"""Infraestrutura de banco: conexão e Unit of Work (transação atômica)."""

from contextlib import contextmanager
from typing import Callable, Iterator

from app.platform.db.connection import connect

__all__ = ["connect", "unit_of_work"]


@contextmanager
def unit_of_work(db_path_provider: Callable[[], str]) -> Iterator:
    """Abre conexão, commita ao sair sem erro e faz rollback em exceção."""
    conn = connect(db_path_provider())
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
