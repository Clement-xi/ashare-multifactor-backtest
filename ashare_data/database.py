"""SQLite 连接管理；默认只读，确保连接在离开上下文后关闭。"""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
from urllib.parse import quote

from .config import DATABASE_PATH


@contextmanager
def connect_database(path: str | Path = DATABASE_PATH, *, readonly: bool = True):
    """提供受管理的 SQLite 连接。readonly=True 时用 SQLite URI 强制只读。"""
    path = Path(path).resolve()
    if readonly:
        if not path.is_file():
            raise FileNotFoundError(path)
        uri = f"file:{quote(path.as_posix(), safe='/:')}?mode=ro"
        connection = sqlite3.connect(uri, uri=True)
    else:
        connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        if readonly:
            connection.execute("PRAGMA query_only = ON")
        yield connection
    finally:
        connection.close()
