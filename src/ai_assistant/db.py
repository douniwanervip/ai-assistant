"""SQLite 数据库封装"""
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from typing import Any

from .logger import get_logger

logger = get_logger(__name__)

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


class Database:
    """SQLite 数据库封装"""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(exist_ok=True, parents=True)
        self._conn: sqlite3.Connection | None = None

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON")
        return self._conn

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

    def init_schema(self):
        """执行建表语句"""
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        with self.transaction() as conn:
            conn.executescript(schema_sql)
        logger.info(f"数据库初始化完成: {self.db_path}")

    @contextmanager
    def transaction(self):
        try:
            yield self.conn
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            logger.exception("事务回滚")
            raise

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        logger.debug(f"SQL: {sql} | params: {params}")
        return self.conn.execute(sql, params)

    def query_one(self, sql: str, params: tuple = ()) -> dict | None:
        cursor = self.execute(sql, params)
        row = cursor.fetchone()
        return dict(row) if row else None

    def query_all(self, sql: str, params: tuple = ()) -> list[dict]:
        cursor = self.execute(sql, params)
        return [dict(row) for row in cursor.fetchall()]
